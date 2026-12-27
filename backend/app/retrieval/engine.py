import hashlib
import logging
import math
import re
import threading
import uuid
from datetime import date
from sqlalchemy import select
from sqlalchemy.orm import Session
from rank_bm25 import BM25Okapi

from app.core.config import settings
from app.models.document import Chunk, Document, DocumentPage, Section
from app.models.retrieval import ChunkEmbedding

logger = logging.getLogger(__name__)

_model = None
_reranker = None
_reranker_failed = False
_lock = threading.Lock()
HASHING_MODEL_NAME = "hashing-fallback-v1"


class HashingEmbedder:
    """Deterministic offline fallback used when the transformer models cannot be loaded.

    Hashes word unigrams/bigrams into a fixed-size, L2-normalised vector so the
    semantic/hybrid pipeline keeps working (with lexical-quality similarity).
    """
    name = HASHING_MODEL_NAME

    def __init__(self, dim: int):
        self.dim = dim

    def get_sentence_embedding_dimension(self):
        return self.dim

    def encode(self, texts, normalize_embeddings=True, show_progress_bar=False):
        import numpy as np
        out = np.zeros((len(texts), self.dim), dtype="float32")
        for i, text in enumerate(texts):
            toks = _tokens(text)
            feats = toks + [a + "_" + b for a, b in zip(toks, toks[1:])]
            for f in feats:
                h = int.from_bytes(hashlib.blake2b(f.encode(), digest_size=8).digest(), "big")
                out[i, h % self.dim] += 1.0 if (h >> 63) & 1 else -1.0
            norm = float(np.linalg.norm(out[i]))
            if norm > 0:
                out[i] /= norm
        return out


def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def _load_sentence_model(name: str):
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(name)


def get_embedding_model():
    global _model
    if not settings.ENABLE_EMBEDDINGS:
        return HashingEmbedder(settings.EMBEDDING_DIMENSION)
    if _model is None:
        with _lock:
            if _model is None:
                model = None
                for name in dict.fromkeys([settings.EMBEDDING_MODEL, getattr(settings, "EMBEDDING_FALLBACK_MODEL", "")]):
                    if not name:
                        continue
                    try:
                        model = _load_sentence_model(name)
                        dim = model.get_sentence_embedding_dimension()
                        if dim != settings.EMBEDDING_DIMENSION:
                            logger.warning("Embedding model %s has dimension %s != configured %s; skipping.", name, dim, settings.EMBEDDING_DIMENSION)
                            model = None
                            continue
                        break
                    except Exception as exc:
                        logger.warning("Embedding model %s unavailable: %s", name, exc)
                        model = None
                if model is None:
                    logger.warning("No transformer embedding model available; using deterministic hashing embedder (lower semantic quality).")
                    model = HashingEmbedder(settings.EMBEDDING_DIMENSION)
                _model = model
    return _model


def get_reranker():
    global _reranker, _reranker_failed
    if not settings.ENABLE_RERANKER:
        return None
    if _reranker is None and not _reranker_failed:
        with _lock:
            if _reranker is None and not _reranker_failed:
                try:
                    from sentence_transformers import CrossEncoder
                    _reranker = CrossEncoder(settings.RERANKER_MODEL)
                except Exception as exc:
                    logger.warning("Cross-encoder reranker unavailable (%s); using fusion-score fallback.", exc)
                    _reranker_failed = True
    return _reranker


def embed_texts(texts: list[str]) -> list[list[float]]:
    model = get_embedding_model()
    vectors = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
    return [v.tolist() for v in vectors]


def _model_label() -> str:
    m = get_embedding_model()
    return HASHING_MODEL_NAME if isinstance(m, HashingEmbedder) else settings.EMBEDDING_MODEL


def index_chunks(db: Session, chunks: list[Chunk] | None = None, commit: bool = True):
    if chunks is None:
        chunks = db.scalars(select(Chunk).order_by(Chunk.chunk_index)).all()
    if not chunks:
        return 0
    texts = [c.text for c in chunks]
    vectors = embed_texts(texts)
    count = 0
    for chunk, vector in zip(chunks, vectors):
        existing = db.scalar(select(ChunkEmbedding).where(ChunkEmbedding.chunk_id == chunk.id))
        if existing:
            existing.embedding = vector
            existing.model_name = _model_label()
            existing.dimension = len(vector)
        else:
            db.add(ChunkEmbedding(
                id=str(uuid.uuid4()),
                chunk_id=chunk.id,
                embedding=vector,
                model_name=_model_label(),
                dimension=len(vector),
            ))
        count += 1
    if commit:
        db.commit()
    return count


def _filtered_chunks(db: Session, filters: dict):
    stmt = select(Chunk, Document, DocumentPage, Section).join(Document, Chunk.document_id == Document.id).join(DocumentPage, Chunk.page_id == DocumentPage.id).outerjoin(Section, Chunk.section_id == Section.id)
    if filters.get("court"):
        stmt = stmt.where(Document.court == filters["court"])
    if filters.get("category"):
        stmt = stmt.where(Document.category == filters["category"])
    if filters.get("date_from"):
        stmt = stmt.where(Document.judgment_date >= date.fromisoformat(filters["date_from"]))
    if filters.get("date_to"):
        stmt = stmt.where(Document.judgment_date <= date.fromisoformat(filters["date_to"]))
    return db.execute(stmt).all()


def keyword_search(db: Session, query: str, filters: dict, limit: int):
    # PostgreSQL GIN/tsvector is the primary persisted keyword index. BM25 remains a local fallback for tests/non-Postgres DBs.
    try:
        from sqlalchemy import func
        tsq=func.plainto_tsquery('english', query)
        rank=func.ts_rank_cd(Chunk.search_vector, tsq).label('rank')
        stmt=select(Chunk,Document,DocumentPage,Section,rank).join(Document,Chunk.document_id==Document.id).join(DocumentPage,Chunk.page_id==DocumentPage.id).outerjoin(Section,Chunk.section_id==Section.id).where(Chunk.search_vector.op('@@')(tsq))
        if filters.get('court'): stmt=stmt.where(Document.court==filters['court'])
        if filters.get('category'): stmt=stmt.where(Document.category==filters['category'])
        if filters.get('date_from'): stmt=stmt.where(Document.judgment_date>=date.fromisoformat(filters['date_from']))
        if filters.get('date_to'): stmt=stmt.where(Document.judgment_date<=date.fromisoformat(filters['date_to']))
        ranked=db.execute(stmt.order_by(rank.desc()).limit(limit*3)).all()
        if ranked:
            max_score=max(float(r[4]) for r in ranked) or 1.0; q=query.lower().strip(); out=[]
            for c,d,p,s,score in ranked:
                exact=1.0 if q and q in c.text.lower() else 0.0; raw=float(score)+(max_score+1)*1.5*exact
                out.append({'chunk':c,'document':d,'page':p,'section':s,'keyword_score':raw})
            top=max(x['keyword_score'] for x in out) or 1.0
            for x in out: x['keyword_score']=x['keyword_score']/top
            return out[:limit]
    except Exception:
        db.rollback()
    rows = _filtered_chunks(db, filters)
    if not rows: return []
    corpus=[_tokens(r[0].text) for r in rows]; scores=BM25Okapi(corpus); scores=scores.get_scores(_tokens(query)); ranked=[]; q=query.lower().strip(); max_score=max(scores) if len(scores) else 0.0
    for idx,score in enumerate(scores):
        chunk,doc,page,section=rows[idx]; exact=1.0 if q and q in chunk.text.lower() else 0.0; raw=float(score)+(max_score+1)*1.5*exact; ranked.append((raw,exact,chunk,doc,page,section))
    ranked.sort(key=lambda x:(x[0],x[1]),reverse=True); top_raw=max((x[0] for x in ranked),default=1.0) or 1.0
    return [{'chunk':x[2],'document':x[3],'page':x[4],'section':x[5],'keyword_score':float(x[0]/top_raw)} for x in ranked[:limit]]


def semantic_search(db: Session, query: str, filters: dict, limit: int):
    try:
        query_vec = embed_texts([query])[0]
    except Exception:
        logger.exception("Query embedding failed; semantic search skipped")
        return []
    distance = ChunkEmbedding.embedding.cosine_distance(query_vec).label("distance")
    stmt = select(ChunkEmbedding, Chunk, Document, DocumentPage, Section, distance).join(Chunk, ChunkEmbedding.chunk_id == Chunk.id).join(Document, Chunk.document_id == Document.id).join(DocumentPage, Chunk.page_id == DocumentPage.id).outerjoin(Section, Chunk.section_id == Section.id)
    if filters.get("court"):
        stmt = stmt.where(Document.court == filters["court"])
    if filters.get("category"):
        stmt = stmt.where(Document.category == filters["category"])
    if filters.get("date_from"):
        stmt = stmt.where(Document.judgment_date >= date.fromisoformat(filters["date_from"]))
    if filters.get("date_to"):
        stmt = stmt.where(Document.judgment_date <= date.fromisoformat(filters["date_to"]))
    rows = db.execute(stmt.order_by(distance).limit(limit)).all()
    return [{"chunk": r[1], "document": r[2], "page": r[3], "section": r[4], "semantic_score": float(max(0.0, 1.0 - r[5]))} for r in rows]


def rrf_fuse(keyword: list[dict], semantic: list[dict], limit: int):
    by_id = {}
    for rank, item in enumerate(keyword, start=1):
        cid = item["chunk"].id
        by_id.setdefault(cid, {**item, "keyword_score": item.get("keyword_score", 0.0), "semantic_score": 0.0, "rrf_score": 0.0})
        by_id[cid]["rrf_score"] += 1.0 / (settings.RRF_K + rank)
    for rank, item in enumerate(semantic, start=1):
        cid = item["chunk"].id
        if cid not in by_id:
            by_id[cid] = {**item, "keyword_score": 0.0, "semantic_score": item.get("semantic_score", 0.0), "rrf_score": 0.0}
        else:
            by_id[cid]["semantic_score"] = item.get("semantic_score", 0.0)
        by_id[cid]["rrf_score"] += 1.0 / (settings.RRF_K + rank)
    return sorted(by_id.values(), key=lambda x: x["rrf_score"], reverse=True)[:limit]


def rerank(query: str, candidates: list[dict], limit: int):
    if not candidates:
        return []
    model = get_reranker()
    if model is None:
        q = set(_tokens(query))
        for c in candidates:
            toks = set(_tokens(c["chunk"].text))
            overlap = len(q & toks) / max(1, len(q))
            c["rerank_score"] = float(5.0 * overlap + 3.0 * c.get("keyword_score", 0.0) + 2.0 * c.get("semantic_score", 0.0))
    else:
        pairs = [(query, c["chunk"].text) for c in candidates]
        scores = model.predict(pairs, show_progress_bar=False)
        for c, score in zip(candidates, scores):
            c["rerank_score"] = float(score)
    candidates.sort(key=lambda x: x.get("rerank_score", float("-inf")), reverse=True)
    return candidates[:limit]
