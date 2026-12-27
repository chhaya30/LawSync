# Fixes applied

**Blocking**
- Alembic: revision id `0005_evaluation_analytics_security` (33 chars) overflowed `alembic_version.version_num` (32) so `alembic upgrade head` crashed; renamed to `0005_eval_analytics_sec` (file + 0006 down_revision).
- `Chunk.search_vector` was missing from the ORM model, so the PostgreSQL full-text path always raised and silently fell back to slow BM25. Added (deferred column).
- Docker frontend was built pointing at port 8001 while the API runs on 8000; Dockerfile/compose now pass `VITE_API_URL`. Added `.dockerignore` files.
- Local CORS only allowed `localhost:5173` while scripts serve on `127.0.0.1:5173`; both are now allowed. `run_backend.bat` port aligned (8001).

**Robustness**
- App no longer fails when Hugging Face models can't be downloaded: hashing-embedder fallback, lexical reranker fallback, cached NER-unavailable flag; embedding failure no longer marks a document `failed`.
- Placeholder/invalid LLM key no longer breaks `/ask`; remote LLM errors fall back to the extractive provider.
- Mock provider now handles multi-line evidence; summary (map-reduce) answers keep citations instead of returning "insufficient evidence".
- Evaluation LLM-judge referenced an undefined `re`; fixed. Confidence clamped to 0..1. Timestamps use timezone-aware UTC. Rate limiter skips `/health` and CORS preflight. Keyword search no longer preloads all chunks. Footer API-docs link follows `VITE_API_URL`.
- Added `backend/tests/test_fixes.py`.

Verified: migrations on PostgreSQL+pgvector, 51 backend tests + 6 DB integration tests, and a browser walkthrough of every page (upload, search, ask, viewer, similar/issues/timeline, compare, analytics/evaluation login).
