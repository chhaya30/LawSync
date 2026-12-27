import builtins
import subprocess
import sys
from unittest.mock import patch

from app.core.config import settings
from app.nlp.legal_transformer import extract_legal_entities
from app.retrieval.engine import HashingEmbedder, embed_texts, get_embedding_model, get_reranker, rerank


def test_disabled_ml_flags_use_lightweight_fallbacks(monkeypatch):
    monkeypatch.setattr(settings, "ENABLE_EMBEDDINGS", False)
    monkeypatch.setattr(settings, "ENABLE_RERANKER", False)
    monkeypatch.setattr(settings, "ENABLE_LEGAL_TRANSFORMER_NLP", False)

    real_import = builtins.__import__

    def guarded_import(name, *args, **kwargs):
        root = name.split(".", 1)[0]
        if root in {"torch", "sentence_transformers", "transformers"}:
            raise AssertionError(f"Heavy ML import should be blocked in lightweight mode: {name}")
        return real_import(name, *args, **kwargs)

    with patch("builtins.__import__", side_effect=guarded_import):
        model = get_embedding_model()
        assert isinstance(model, HashingEmbedder)
        vecs = embed_texts(["Article 21 fundamental rights"])
        assert len(vecs) == 1
        assert len(vecs[0]) == settings.EMBEDDING_DIMENSION

        assert get_reranker() is None
        candidates = [
            {"chunk": type("C", (), {"id": "1", "text": "Article 21 right to life"})(), "rrf_score": 0.5},
            {"chunk": type("C", (), {"id": "2", "text": "Unrelated property dispute"})(), "rrf_score": 0.4},
        ]
        ranked = rerank("Article 21", candidates, 2)
        assert len(ranked) == 2

        entities, version = extract_legal_entities("Supreme Court of India under Article 21 in Appeal 12/2024.")
        assert version == "baseline-regex-v1"
        assert isinstance(entities, list) and len(entities) > 0


def test_clean_process_does_not_import_heavy_ml():
    code = """
import os, sys
os.environ["ENABLE_EMBEDDINGS"] = "false"
os.environ["ENABLE_RERANKER"] = "false"
os.environ["ENABLE_LEGAL_TRANSFORMER_NLP"] = "false"
from app.retrieval.engine import get_embedding_model, get_reranker, embed_texts, HashingEmbedder
from app.nlp.legal_transformer import extract_legal_entities
assert isinstance(get_embedding_model(), HashingEmbedder)
assert len(embed_texts(["Supreme Court Article 21"])[0]) == 768
assert get_reranker() is None
_, version = extract_legal_entities("Supreme Court of India under Article 21.")
assert version == "baseline-regex-v1"
for mod in ("torch", "sentence_transformers", "transformers"):
    assert mod not in sys.modules, f"{mod} was unexpectedly imported"
print("CLEAN_PROCESS_OK")
"""
    res = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=False)
    assert res.returncode == 0, f"stderr={res.stderr}\nstdout={res.stdout}"
    assert "CLEAN_PROCESS_OK" in res.stdout
