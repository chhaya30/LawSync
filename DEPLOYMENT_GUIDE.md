# LawSync — Production Deployment Guide

This guide deploys **LawSync** with:
- **Frontend:** **Vercel** (React + Vite SPA from `frontend/`)
- **Backend:** **Render** or **Railway** (FastAPI + Docker from `backend/`)
- **Database:** **PostgreSQL 16+ with `pgvector`**
- **File Storage:** **Cloudflare R2** (S3-compatible persistent PDF storage)
- **Queue Worker (Optional):** **Redis + RQ** (`backend/Dockerfile.worker`)

> **Why not Vercel Serverless Functions for the backend?**  
> LawSync loads PyTorch, Sentence Transformers (`all-mpnet-base-v2`), a cross-encoder reranker, and a legal NER transformer. These exceed serverless cold-start, memory, and bundle-size limits. Hosting the API on Render/Railway via Docker keeps it reliable and fast.

---

## 1. Prerequisites

- GitHub repo: https://github.com/chhaya30/LawSync
- Accounts on **Vercel**, **Render** (or **Railway**), a **PostgreSQL + pgvector** host (Neon, Supabase, Render Postgres, or Railway pgvector), and **Cloudflare R2**
- Optional: **OpenAI-compatible LLM API key** for generative RAG answers (`LLM_PROVIDER=mock` works without a key)
- Optional: **Redis** instance if running async RQ worker (`USE_WORKER=true`)

---

## 2. PostgreSQL + `pgvector` Setup

1. Create a PostgreSQL 16+ database (e.g., on Neon, Supabase, Render, or Railway).
2. Connect using `psql` or the host's SQL console and enable `pgvector`:
   ```sql
   CREATE EXTENSION IF NOT EXISTS vector;
   ```
3. Copy the connection string. LawSync automatically normalizes `postgres://` and `postgresql://` URLs to `postgresql+psycopg://`.

---

## 3. Redis Setup (Optional)

- **Simple deployment (recommended to start):** Set `USE_WORKER=false`. Uploads process inside FastAPI background tasks with no Redis required.
- **Scalable deployment:** Provision a Redis instance (Upstash, Render Key Value, or Railway Redis), set `USE_WORKER=true` and `REDIS_URL=redis://...`, and deploy the worker service (Section 8).

---

## 4. Cloudflare R2 Setup (Persistent PDF Storage)

1. In Cloudflare Dashboard → **R2 Object Storage**, create a private bucket (e.g., `lawsync-documents`).
2. Under **Manage R2 API Tokens**, create an API token with **Object Read & Write** scoped to that bucket.
3. Save:
   - `R2_ENDPOINT_URL`: `https://<ACCOUNT_ID>.r2.cloudflarestorage.com`
   - `R2_ACCESS_KEY_ID`
   - `R2_SECRET_ACCESS_KEY`
   - `R2_BUCKET_NAME`: `lawsync-documents`
   - `R2_REGION`: `auto`
4. Set `STORAGE_BACKEND=r2` on the backend.

> If you temporarily leave `STORAGE_BACKEND=local`, uploaded PDFs will be lost whenever the backend container restarts or redeploys.

---

## 5. Backend Deployment on Render or Railway

### Option A: Render (Blueprint — recommended)
1. Push your latest code to GitHub.
2. In Render → **New** → **Blueprint** → select `chhaya30/LawSync`.
3. Render reads [`render.yaml`](render.yaml) and provisions `lawsync-api` (root dir `backend`, Dockerfile `./Dockerfile`, health check `/api/v1/health`).
4. Fill in the `sync: false` secrets in the Render dashboard (`DATABASE_URL`, `FRONTEND_ORIGIN`, `R2_*`, `LLM_API_KEY`).
5. **Recommended instance:** `>= 2 GB` RAM if `ENABLE_EMBEDDINGS=true` and `ENABLE_LEGAL_TRANSFORMER_NLP=true`.

### Option B: Railway
1. In Railway → **New Project** → **Deploy from GitHub repo** → `chhaya30/LawSync`.
2. Set **Root Directory** to `backend`. Railway reads [`backend/railway.json`](backend/railway.json) and builds `backend/Dockerfile`.
3. Add the environment variables from Section 6.
4. Railway injects `$PORT` automatically; `backend/Dockerfile` binds to `${PORT:-8000}` and runs `alembic upgrade head` on startup.

---

## 6. Environment Variable Checklist

### Backend (Render / Railway)
| Variable | Required | Example / Notes |
| :--- | :--- | :--- |
| `ENVIRONMENT` | Yes | `production` (enables secret validation & secure cookies) |
| `DATABASE_URL` | Yes | `postgresql://USER:PASS@HOST:5432/DB` (auto-normalized) |
| `FRONTEND_ORIGIN` | Yes | `https://your-app.vercel.app` (comma-separated, no trailing slash) |
| `COOKIE_SECURE` | Yes | `true` |
| `COOKIE_SAMESITE` | Yes | `none` (required for cross-origin Vercel ↔ backend cookies) |
| `AUTH_SECRET` | Yes | Random string, **≥ 24 chars** (never use placeholder) |
| `ADMIN_API_KEY` | Yes | Strong random secret |
| `EVALUATOR_API_KEY` | Yes | Strong random secret |
| `STORAGE_BACKEND` | Yes | `r2` (or `local` for dev only) |
| `R2_ENDPOINT_URL` | If `r2` | `https://<ACCOUNT_ID>.r2.cloudflarestorage.com` |
| `R2_ACCESS_KEY_ID` | If `r2` | Cloudflare R2 access key |
| `R2_SECRET_ACCESS_KEY` | If `r2` | Cloudflare R2 secret key |
| `R2_BUCKET_NAME` | If `r2` | `lawsync-documents` |
| `R2_REGION` | If `r2` | `auto` |
| `USE_WORKER` | Yes | `false` (or `true` with Redis + worker service) |
| `REDIS_URL` | If worker | `redis://...` |
| `LLM_PROVIDER` | Yes | `openai-compatible` or `mock` |
| `LLM_API_KEY` | If OpenAI | Your provider API key |
| `LLM_MODEL` | Optional | `gpt-4o-mini` |
| `LLM_BASE_URL` | Optional | `https://api.openai.com/v1` |
| `ENABLE_EMBEDDINGS` | Optional | `true` |
| `ENABLE_LEGAL_TRANSFORMER_NLP` | Optional | `true` (set `false` on low-RAM instances) |
| `OCR_SUPPORTED` | Optional | `false` (OCR is not implemented) |
| `RATE_LIMIT_PER_MINUTE` | Optional | `60` |
| `RETENTION_DAYS` | Optional | `0` (disabled) |
| `LOG_LEVEL` | Optional | `INFO` |

### Frontend (Vercel)
| Variable | Required | Example |
| :--- | :--- | :--- |
| `VITE_API_URL` | Yes | `https://lawsync-api.onrender.com/api/v1` |

> **Security rule:** Never put `ADMIN_API_KEY`, `EVALUATOR_API_KEY`, `AUTH_SECRET`, `LLM_API_KEY`, or `R2_*` credentials into any `VITE_*` variable.

---

## 7. Database Migrations

`backend/Dockerfile` runs migrations automatically on boot:
```sh
python -m alembic upgrade head
```

To run manually against production (from `backend/`):
```sh
alembic current
alembic upgrade head
```

Migration chain: `0001_initial` → `0002_phase2_retrieval` → `0003_phase3_rag` → `0004_phase4_intelligence` → `0005_eval_analytics_sec` → `0006_search_vector` → **`0007_users_table`**.

---

## 8. Worker Deployment (Optional, if `USE_WORKER=true`)

Create a **Background Worker** service on Render or Railway:
- Root directory: `backend`
- Dockerfile: `Dockerfile.worker`
- Start command: `python -m app.worker`
- Environment variables: same `DATABASE_URL`, `REDIS_URL`, `STORAGE_BACKEND`, `R2_*`, `LLM_*`, and secrets as the web service.

---

## 9. Vercel Frontend Deployment

1. Open https://vercel.com/new and import `chhaya30/LawSync`.
2. Configure:
   - **Root Directory:** `frontend`
   - **Framework Preset:** `Vite`
   - **Install Command:** `npm ci`
   - **Build Command:** `npm run build` (runs the preserved custom `build.mjs` esbuild pipeline)
   - **Output Directory:** `dist`
3. Add Environment Variable:
   - `VITE_API_URL` = `https://<your-backend-host>/api/v1`
4. Click **Deploy**. [`frontend/vercel.json`](frontend/vercel.json) automatically handles SPA route rewrites (`/login`, `/documents`, `/ask`, etc.) and security headers.

---

## 10. Connecting Frontend to Backend

1. After Vercel finishes deploying, copy your Vercel URL (e.g., `https://law-sync.vercel.app`).
2. Update `FRONTEND_ORIGIN` on Render/Railway to **exact** origin (no trailing slash).
3. Verify:
   - `GET https://<backend>/api/v1/health` → `{"status":"ok","phase":5,"database":"ok"}`
   - Open `https://<vercel-url>/login` → API badge shows **API Online**
   - Click **Try Live Demo** → redirects to `/` with real corpus data and **LIVE DEMO** banner
   - Refresh `/documents` or `/search` → no 404 (SPA rewrite works)
   - Sign up a new user → persists across refresh (`COOKIE_SECURE=true`, `COOKIE_SAMESITE=none`)

---

## 11. Custom Domain Setup

- **Frontend (Vercel):** Project Settings → Domains → add `app.yourdomain.com`. Add the Vercel DNS record.
- **Backend (Render/Railway):** Service Settings → Custom Domains → add `api.yourdomain.com`.
- Update `FRONTEND_ORIGIN=https://app.yourdomain.com` on the backend and `VITE_API_URL=https://api.yourdomain.com/api/v1` on Vercel, then redeploy both.
- Optional: if both share `yourdomain.com`, you can set `COOKIE_DOMAIN=.yourdomain.com`.

---

## 12. Troubleshooting

| Symptom | Cause | Fix |
| :--- | :--- | :--- |
| Refreshing `/documents` returns 404 on Vercel | Missing SPA rewrite | Confirm `Root Directory` is `frontend` and `frontend/vercel.json` is present. |
| Login succeeds, but next page redirects back to `/login` | Cross-origin cookie blocked | Ensure backend has `COOKIE_SECURE=true`, `COOKIE_SAMESITE=none`, HTTPS, and exact `FRONTEND_ORIGIN`. |
| CORS error in browser console | `FRONTEND_ORIGIN` mismatch | Match exact scheme + domain without trailing slash (comma-separate multiple origins). |
| Backend exits immediately on startup | Placeholder secret in production | Set strong `AUTH_SECRET` (≥ 24 chars), `ADMIN_API_KEY`, and `EVALUATOR_API_KEY`. |
| `CREATE EXTENSION vector` fails | Host DB lacks `pgvector` | Use a `pgvector`-enabled Postgres instance (Neon, Supabase, Railway pgvector template, or Render Postgres with pgvector). |
| Out-of-memory crash on boot | Model loading exceeds container RAM | Upgrade to ≥ 2 GB RAM, or set `ENABLE_LEGAL_TRANSFORMER_NLP=false`. |
| Uploaded PDFs vanish after redeploy | `STORAGE_BACKEND=local` | Configure Cloudflare R2 and set `STORAGE_BACKEND=r2`. |
