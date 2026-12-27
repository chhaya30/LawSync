# LawSync — Final Deployment Guide (Vercel + Render, No Cloudflare)

This guide deploys **LawSync** with the simplest, most economical, reliable architecture **without Cloudflare**:
- **Frontend:** **Vercel** (`frontend/`, Vite SPA)
- **Backend:** **Render** Web Service (`backend/Dockerfile`)
- **PDF Storage:** **Render Persistent Disk** mounted at `/var/data/lawsync` (`STORAGE_BACKEND=local`, `STORAGE_LOCAL_PATH=/var/data/lawsync/uploads`)
- **Database:** **PostgreSQL 16+ with `pgvector`**
- **Background Jobs:** **FastAPI in-process background tasks** (`USE_WORKER=false` — no Redis or separate worker needed)

---

## 1. Provision PostgreSQL with `pgvector`

Use any PostgreSQL 16+ host with `pgvector` support (e.g., **Neon**, **Supabase**, or **Render Postgres**):

1. Create a new database.
2. Run in its SQL editor or `psql`:
   ```sql
   CREATE EXTENSION IF NOT EXISTS vector;
   ```
3. Copy the connection string (`DATABASE_URL`). LawSync automatically converts `postgres://` and `postgresql://` to `postgresql+psycopg://`.

---

## 2. Deploy Backend on Render

1. **Push your approved changes to GitHub** (`https://github.com/chhaya30/LawSync`).
2. In Render → **New** → **Blueprint** → select `chhaya30/LawSync`.
3. Render reads [`render.yaml`](render.yaml) and creates:
   - Service: `lawsync-api` (Docker, `rootDir: backend`, `Dockerfile`)
   - Plan: `standard` (`2 GB` RAM recommended for embeddings/NER; Persistent Disks require a paid Render instance)
   - Persistent Disk: `lawsync-data` (`5 GB`) mounted at **`/var/data/lawsync`**
   - Health check: **`/api/v1/health`**
4. Fill in the required dashboard environment variables:
   - `DATABASE_URL` → your PostgreSQL + `pgvector` connection string
   - `FRONTEND_ORIGIN` → your Vercel URL (e.g. `https://law-sync.vercel.app`, no trailing slash — update after Step 3)
   - `LLM_API_KEY` → your OpenAI-compatible API key (or set `LLM_PROVIDER=mock` to run without an external LLM key)
5. `AUTH_SECRET`, `ADMIN_API_KEY`, and `EVALUATOR_API_KEY` are auto-generated securely by `render.yaml`.
6. On boot, `backend/Dockerfile` automatically runs:
   ```sh
   python -m alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers
   ```

> **Note:** Keep **Instance Count = 1** because Render Persistent Disks attach to a single service instance.

---

## 3. Deploy Frontend on Vercel

1. Go to https://vercel.com/new and import `chhaya30/LawSync`.
2. Configure:
   - **Root Directory:** `frontend`
   - **Framework Preset:** `Vite`
   - **Install Command:** `npm ci`
   - **Build Command:** `npm run build`
   - **Output Directory:** `dist`
3. Add Environment Variable:
   - `VITE_API_URL` = `https://<your-render-service>.onrender.com/api/v1`
4. Click **Deploy**.
   [`frontend/vercel.json`](frontend/vercel.json) automatically handles SPA route rewrites (no 404s on refresh) and security headers.

---

## 4. Connect Frontend & Backend

1. Copy your deployed Vercel URL (e.g., `https://law-sync.vercel.app`).
2. In Render → `lawsync-api` → **Environment**: set `FRONTEND_ORIGIN=https://law-sync.vercel.app` (exact origin, **no trailing slash**, never `*`).
3. Render automatically redeploys/restarts with the updated CORS origin.

---

## 5. Post-Deployment Verification Checklist

Run these checks against your live URLs:

- [ ] `GET https://<render-host>/api/v1/health` returns `{"status":"ok","phase":5,"database":"ok"}`.
- [ ] Open `https://<vercel-host>/login` → shows **API Online** badge.
- [ ] Refresh `https://<vercel-host>/login` and `https://<vercel-host>/documents` → no 404.
- [ ] Click **Try Live Demo** → enters dashboard with **LIVE DEMO** banner.
- [ ] Sign up with a new email/password → reload the page → stays signed in (confirms `COOKIE_SECURE=true` + `COOKIE_SAMESITE=none` + credentialed CORS).
- [ ] Log out → navigating directly to `/` redirects to `/login`.
- [ ] Upload `backend/tests/fixtures/sample_judgment.pdf` → progresses to `ready` and persists across a Render service restart.
- [ ] Test **Search**, **Ask**, **Similar Cases**, **Issues**, **Timeline**, **Compare**, **Analytics**, and **Exports**.

---

## 6. Environment Variable Reference

### Backend (Render)
| Variable | Value |
| :--- | :--- |
| `ENVIRONMENT` | `production` |
| `DATABASE_URL` | `postgresql://...` (with `pgvector` enabled) |
| `FRONTEND_ORIGIN` | `https://your-app.vercel.app` |
| `COOKIE_SECURE` | `true` |
| `COOKIE_SAMESITE` | `none` |
| `STORAGE_BACKEND` | `local` |
| `STORAGE_LOCAL_PATH` | `/var/data/lawsync/uploads` |
| `PROCESSED_DIR` | `/var/data/lawsync/processed` |
| `USE_WORKER` | `false` |
| `AUTH_SECRET` | Strong random secret (≥ 24 chars) |
| `ADMIN_API_KEY` | Strong random secret |
| `EVALUATOR_API_KEY` | Strong random secret |
| `LLM_PROVIDER` | `openai-compatible` or `mock` |
| `LLM_API_KEY` | Provider API key (if `openai-compatible`) |
| `ENABLE_EMBEDDINGS` | `true` |
| `ENABLE_LEGAL_TRANSFORMER_NLP` | `true` (set `false` if tight on RAM) |

### Frontend (Vercel)
| Variable | Value |
| :--- | :--- |
| `VITE_API_URL` | `https://<render-host>/api/v1` |

*(Never place backend secrets in `VITE_*` variables.)*

---

## 7. Troubleshooting

| Issue | Likely Cause | Fix |
| :--- | :--- | :--- |
| Login succeeds, refresh kicks back to `/login` | Cross-origin cookie blocked | Verify `COOKIE_SECURE=true`, `COOKIE_SAMESITE=none`, HTTPS on both sites, and exact `FRONTEND_ORIGIN`. |
| CORS error in browser | `FRONTEND_ORIGIN` mismatch | Match exact Vercel origin with no trailing slash. |
| Startup fails with `Invalid production configuration` | Placeholder secret or `USE_WORKER=true` | Set real random secrets, `STORAGE_BACKEND=local`, and `USE_WORKER=false`. |
| `CREATE EXTENSION vector` fails | DB lacks `pgvector` | Use Neon, Supabase, or a `pgvector`-enabled Postgres instance. |
| Out-of-memory on boot | Container RAM too low for PyTorch/NER | Use Render `standard` (2 GB+ RAM) or set `ENABLE_LEGAL_TRANSFORMER_NLP=false`. |
