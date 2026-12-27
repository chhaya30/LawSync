# LawSync — Pre-Deployment Audit

**Repository:** https://github.com/chhaya30/LawSync  
**Target Architecture:** Vercel (React + Vite frontend) + Render / Railway (FastAPI + Worker + PostgreSQL/pgvector + Redis + Cloudflare R2)  
**Audit Date:** 2026-12-27

---

## Executive Summary

The LawSync platform is functionally solid locally (PostgreSQL + pgvector, Alembic migrations, hybrid retrieval, RAG with relevance gating, user auth, live demo mode, and Three.js UI all verified), **but it is not yet safe or configured for cloud deployment**. The most critical blockers are cross-origin cookie settings (`SameSite=Lax; Secure=False`), missing Vercel SPA routing, silent table creation on import instead of Alembic migration `0007_users_table`, hardcoded Docker port `8000`, ephemeral local PDF storage, and lack of `DATABASE_URL` normalization and production secret validation.

---

## Identified Issues

| ID | Severity | Area | Affected Files | Issue | Fix |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **AUD-01** | **Critical** | Auth / Cookies | `backend/app/api/routes.py`, `backend/app/core/config.py` | Session cookie is hardcoded to `secure=False, samesite="lax"`. Cross-origin requests from Vercel (`*.vercel.app`) to Render/Railway (`*.onrender.com` / `*.up.railway.app`) will drop the cookie and break auth/demo login. | Add `ENVIRONMENT`, `COOKIE_SECURE`, and `COOKIE_SAMESITE` settings. Default to `secure=True, samesite="none"` in production while keeping `secure=False, samesite="lax"` locally. |
| **AUD-02** | **Critical** | Database / Migrations | `backend/app/main.py`, `backend/alembic/env.py`, `backend/alembic/versions/` | `main.py` silently runs `User.__table__.create(...)` inside `try/except: pass`. `users` is missing from `alembic/env.py` and has no Alembic migration, so fresh deployments won't have the table created reproducibly. | Remove silent DDL on import. Import `user` in `alembic/env.py` and add migration `0007_users_table.py`. |
| **AUD-03** | **Critical** | Frontend / Vercel | `frontend/vercel.json` (missing), `frontend/src/services/api.js`, `frontend/build.mjs` | No `vercel.json` exists — refreshing `/login`, `/documents`, `/ask`, etc. on Vercel returns 404. `api.js` silently falls back to `http://127.0.0.1:8001/api/v1` if `VITE_API_URL` is missing. | Create `frontend/vercel.json` with SPA rewrite rule and security headers. Keep custom `build.mjs` and document required `VITE_API_URL` clearly (no secrets in `VITE_*`). |
| **AUD-04** | **High** | File Storage | `backend/app/api/routes.py`, `backend/app/services/processor.py`, `backend/app/retention.py` | Uploaded PDFs are stored on ephemeral container disk (`UPLOAD_DIR`). Redeploys/restarts lose uploaded PDFs. | Create storage abstraction (`backend/app/services/storage.py`) supporting `local` (dev) and `r2` (Cloudflare R2 / S3-compatible). |
| **AUD-05** | **High** | Backend Deployment | `backend/Dockerfile`, `render.yaml` / `railway.json` (missing) | `Dockerfile` hardcodes `--port 8000` instead of `${PORT:-8000}`. Render/Railway require dynamic `$PORT` binding. No host blueprint exists. | Update `Dockerfile` to honor `${PORT:-8000}`, add `render.yaml` and `backend/railway.json`. |
| **AUD-06** | **High** | Database Pooling & URL | `backend/app/core/config.py`, `backend/app/db/session.py` | Hosts like Render/Railway often provide `postgres://` or `postgresql://` URLs instead of `postgresql+psycopg://`. No explicit connection pool settings are configured. | Add `normalized_database_url` property converting `postgres://` / `postgresql://` to `postgresql+psycopg://` and configure `pool_size`, `max_overflow`, `pool_recycle`, `pool_pre_ping=True`. |
| **AUD-07** | **High** | Security / Secrets | `backend/app/core/config.py`, `backend/app/main.py` | `AUTH_SECRET` defaults to `"change-me-auth-secret"`. Production startup does not validate against placeholder secrets or empty admin/evaluator keys. | Validate secrets when `ENVIRONMENT=production` and fail fast if placeholder or missing values are detected. |
| **AUD-08** | **High** | Security / Auth Scope | `backend/app/api/routes.py` | Rate limiter reads `request.client.host` (behind reverse proxies this is the proxy IP, not client IP). Document/search/ask endpoints are public for local dev/demo; production APIs may want enforcement. | Extract client IP cleanly from `X-Forwarded-For` when present; document `AUTH_REQUIRED_FOR_DATA` and preserve demo/local access while noting single-process rate-limit limitation. |
| **AUD-09** | **Medium** | Resource Handling | `backend/app/services/pdf_service.py` | `fitz.open(path)` is not closed via a context manager, risking file handle leaks under load. | Use `with fitz.open(path) as doc:`. |
| **AUD-10** | **Medium** | Config & Branding | `backend/app/core/config.py`, `backend/requirements.txt` | `APP_NAME` still defaults to `"LegalMind API"`. `boto3` is not listed for Cloudflare R2 storage. | Update `APP_NAME` default to `"LAWSYNC API"`; add `boto3` to `requirements.txt`. |
| **AUD-11** | **Medium** | Logging / Observability | `backend/app/core/config.py`, `backend/app/core/logging.py` | `LOG_LEVEL` setting is ignored (`configure_logging` hardcodes `logging.INFO`). | Apply `settings.LOG_LEVEL` in `configure_logging()`. |
| **AUD-12** | **Medium** | Frontend Auth Sync | `frontend/src/pages/Analytics.jsx`, `Evaluation.jsx`, `Exports.jsx`, `Settings.jsx` | Pages independently call `api.me()` on mount rather than consuming `AuthContext`, causing redundant network calls. | Use `useAuth()` consistently where practical so auth state stays in sync with logout/login. |
| **AUD-13** | **Low** | Documentation | `README.md`, `.env.example`, `backend/.env.example`, `frontend/.env.example` | Missing Cloudflare R2, cookie, environment, and deployment variables. Root README still references LegalMind Phase 5. | Add `DEPLOYMENT_GUIDE.md` and update `.env.example` templates with placeholders only. |

---

## Deployment Dependencies

1. **Frontend (Vercel):** Node.js 20+, root directory `frontend`, framework Vite, `VITE_API_URL` pointing to deployed backend `/api/v1`.
2. **Backend (Render or Railway):** Python 3.11+, Dockerfile deployment (`backend/Dockerfile`), dynamic `$PORT`, `>= 2 GB` RAM recommended if PyTorch / Sentence Transformers / Legal NER models are enabled (or `ENABLE_LEGAL_TRANSFORMER_NLP=false` / `ENABLE_EMBEDDINGS=true` on smaller instances).
3. **Database:** PostgreSQL 16+ with **`pgvector`** extension installed (e.g., Neon, Supabase, Render Postgres, or Railway pgvector template).
4. **Object Storage (Recommended for Production):** Cloudflare R2 (or any S3-compatible bucket) for persistent PDF storage.
5. **Queue Worker (Optional):** Redis + RQ worker (`backend/Dockerfile.worker`) when `USE_WORKER=true`. Set `USE_WORKER=false` for single-service deployments using FastAPI background tasks.
6. **LLM Provider (Optional):** OpenAI-compatible API key (`LLM_PROVIDER=openai-compatible`) for live generative RAG answers, or `LLM_PROVIDER=mock` for deterministic extractive citation-grounded mode.

---

## Known Limitations (Documented Honestly)

- **OCR:** Disabled (`OCR_SUPPORTED=false`). Scanned/image-only PDFs are detected and flagged (`is_probably_scanned=true`), but text is **not** OCR'd.
- **Rate Limiting:** In-memory per-process (`RateLimitMiddleware`). Resets on restart and is not shared across multiple horizontal replicas; use Redis/edge rate limiting (e.g. Cloudflare) for multi-replica scale.
- **Document Ownership:** The current schema stores workspace-level judgments rather than per-user isolated document tenants.
- **Evaluation Benchmark:** `backend/tests/evaluation/heldout.json` is a starter schema and requires human-labeled relevance IDs for production-grade retrieval quality gates.
