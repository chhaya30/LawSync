import re
from pathlib import Path
from app.rag.providers import MockProvider, get_provider, llm_enabled, MockProvider as M
from app.retrieval.engine import HashingEmbedder
from app.core.config import settings

def test_migration_revision_ids_fit_alembic_version_column():
    for f in (Path(__file__).resolve().parents[1] / "alembic" / "versions").glob("*.py"):
        text = f.read_text()
        for rid in re.findall(r"^revision\s*=\s*['\"]([^'\"]+)['\"]", text, re.M):
            assert len(rid) <= 32, f"{f.name}: {rid}"

def test_mock_provider_handles_multiline_evidence():
    prompt = "QUESTION: q\nEVIDENCE:\n[doc1, p.2, §FACTS] line one\nline two\n[doc2, p.1, §LAW] other"
    out = MockProvider().generate("", prompt)
    assert "line one line two [doc1, p.2, §FACTS]" in out and "[doc2, p.1, §LAW]" in out

def test_placeholder_llm_key_uses_mock(monkeypatch):
    monkeypatch.setattr(settings, "LLM_PROVIDER", "openai-compatible")
    monkeypatch.setattr(settings, "LLM_API_KEY", "your-provider-api-key")
    assert not llm_enabled() and isinstance(get_provider(), M)

def test_hashing_embedder_is_normalised_and_similarity_sensible():
    e = HashingEmbedder(768); v = e.encode(["breach of contract", "breach of contract damages", "murder bail"])
    assert v.shape == (3, 768)
    assert float(v[0] @ v[1]) > float(v[0] @ v[2])
