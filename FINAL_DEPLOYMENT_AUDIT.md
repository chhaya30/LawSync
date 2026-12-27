# LawSync — Final Deployment Audit (Vercel + Render, No Cloudflare)

**Repository:** https://github.com/chhaya30/LawSync
**Target Stack:** Vercel (Frontend) + Render Web Service with Persistent Disk (FastAPI Backend) + PostgreSQL with `pgvector`
**Audit Date:** 2026-12-27

---

## 1. Cloudflare / R2 Removal Verification

All Cloudflare and R2 dependencies have been removed cleanly:
- Removed `R2_ENDPOINT_URL`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET_NAME`, `R2_REGION` from `backend/app/core/config.py`, `render.yaml`, and `.env.example`.
- Removed `boto3` from `backend/requirements.txt`.
- Removed R2 client / URI handling from `backend/app/services/storage.py`.
- Replaced mandatory R2 production checks with explicit `STORAGE_BACKEND=local` and `STORAGE_LOCAL_PATH=/var/data/lawsync/uploads` validation.

---

## 2. Architecture Decision: Single Render Web Service + Persistent Disk

| Decision | Choice | Reason |
| :--- | :--- | :--- |
| Frontend Hosting | **Vercel** (`frontend/`, Vite, `dist/`) | Free/low-cost global CDN with SPA rewrites via `frontend/vercel.json`. |
| Backend Hosting | **Render Web Service** (Docker, `backend/Dockerfile`) | Supports PyTorch, Sentence Transformers, cross-encoder reranker, and legal NER within container RAM. |
| PDF Storage | **Render Persistent Disk** (`/var/data/lawsync`, `5 GB`) | Persistent across redeploys/restarts without needing Cloudflare R2 or S3. |
| Background Jobs | **FastAPI in-process background tasks** (`USE_WORKER=false`) | **Critical constraint:** Render Persistent Disks attach to only **one** service. A separate Render RQ Worker cannot mount the API's disk. Processing jobs in-process keeps uploads and parsing sharing the exact same persistent disk and avoids paying for Redis + a second worker service. |
| Database | **PostgreSQL 16+ with `pgvector`** | Stores users, metadata, pages, entities, sections, chunks, embeddings, evaluations, and analytics. |

`backend/app/core/config.py` explicitly rejects `USE_WORKER=true` when `ENVIRONMENT=production` with `STORAGE_BACKEND=local` to prevent accidental deployment of a broken split-disk worker setup.

---

## 3. Preserved Fixes

- Cross-origin session cookies (`COOKIE_SECURE=true`, `COOKIE_SAMESITE=none` in production; `false`/`lax` locally).
- Exact credentialed CORS (`FRONTEND_ORIGIN`, never wildcard `*` with credentials).
- Alembic migration `0007_users_table.py` (no silent `CREATE TABLE` on app import).
- Automatic `postgres://` / `postgresql://` → `postgresql+psycopg://` URL normalization and explicit SQLAlchemy connection pooling.
- Production startup guard rejecting placeholder `AUTH_SECRET`, `ADMIN_API_KEY`, and `EVALUATOR_API_KEY`.
- Reverse-proxy client IP extraction (`X-Forwarded-For`) in `RateLimitMiddleware`.
- PyMuPDF context-manager resource cleanup (`with fitz.open(path) as doc:`).
- RAG absent-topic relevance gating and improved case number extraction.
- LAWSYNC branding, Three.js constellation visual, Sign In / Sign Up, and Live Demo mode.

---

## 4. Cost Overview

| Service | Cost Tier | Notes |
| :--- | :--- | :--- |
| Vercel Frontend | **Free (Hobby)** | Sufficient for frontend SPA hosting. |
| Render Web Service (`standard`, 2 GB RAM) | **Paid** | Required for PyTorch / Sentence Transformers / Legal NER + Persistent Disk support (Render Free tier does **not** support Persistent Disks). |
| Render Persistent Disk (`5 GB`) | **Paid (small monthly add-on)** | Attached to `lawsync-api` at `/var/data/lawsync`. |
| PostgreSQL + `pgvector` (e.g., Neon Free / Supabase Free / Render Postgres) | **Free tier available** | Neon or Supabase free tiers include `pgvector`; Render Postgres is a paid add-on after free expiry. |
| LLM API (optional) | **Pay-per-use** | Use `LLM_PROVIDER=openai-compatible` with an API key, or `LLM_PROVIDER=mock` for zero LLM cost (extractive citation-grounded answers). |
| Redis + Separate RQ Worker | **Not needed (`\$0`)** | Disabled via `USE_WORKER=false`. |

---

## 5. Known Limitations

- **OCR:** Disabled (`OCR_SUPPORTED=false`). Scanned/image-only PDFs are detected and flagged, not OCR'd.
- **Horizontal Scaling:** Because PDFs live on a single Render Persistent Disk and rate limiting is in-memory, `lawsync-api` should run as **1 instance**. Scaling to multiple replicas later requires moving to shared object storage + Redis.
- **Evaluation Benchmark:** `backend/tests/evaluation/heldout.json` is a starter schema requiring human-labeled relevance IDs.
- **Local vs. Production Testing:** Automated verification in this environment runs locally. Live Vercel/Render cloud verification requires your actual deployed URLs and credentials.
