# Real-Time Social Platform (Pulse)

Full-stack real-time social platform powered by **FastAPI**, **Pydantic**, **Redis Streams**, **PostgreSQL**, **SQLAlchemy (async)**, **Alembic**, **React + TypeScript (Vite)**, **Docker Compose**, and **Pytest**.

## Architecture Highlights

- **Asynchronous REST APIs**: User registration/login (JWT + `bcrypt`), post CRUD/feed, and follower/following APIs (`POST/DELETE /api/v1/users/{id}/follow`, `GET /api/v1/users?exclude_connected=true`).
- **Write-Behind Like Pipeline**: `POST /api/v1/posts/{id}/like` and `DELETE /api/v1/posts/{id}/like` enqueue events into Redis Stream `likes:stream` (`XADD`) and immediately return `202 Accepted`.
- **Idempotent Background Worker**: `app/workers/like_worker.py` consumes batches via Redis Consumer Groups (`XREADGROUP` + `XAUTOCLAIM`), collapses per-`(post_id, user_id)` events, persists to PostgreSQL using `ON CONFLICT (post_id, user_id) DO NOTHING` (`uq_likes_post_user`), atomically updates `posts.like_count`, and acknowledges via `XACK`.
- **Real-Time Live Feed**: Committed post, like-batch, and follow updates are published over Redis Pub/Sub (`social:events`) and pushed to connected React clients via WebSocket (`/api/v1/ws`).

## Quick Start (Docker Compose)

```powershell
cd D:\social-platform
docker compose up -d --build
```

- **Frontend UI**: http://localhost:3000
- **Backend API Docs (Swagger)**: http://localhost:8000/docs
- **Health Check**: http://localhost:8000/health

Seed demo users (`sudhanshu` / `password123`), posts, follows, and likes:

```powershell
cd D:\social-platform\backend
uv run python -m app.seed
```

## Running Tests (Pytest)

```powershell
cd D:\social-platform\backend
uv run pytest -v
```

## Deploying to Railway or Render

First, push `D:\social-platform` to a GitHub repository (`.gitignore` excludes `.env`, `.venv`, and `node_modules`).

### Option 1: Railway (Recommended for Multi-Container Docker)
1. Create a new Railway project and add **PostgreSQL** and **Redis** services.
2. Add **3 services from your GitHub repo**:
   - **API** (Root Directory: `backend`, Dockerfile: `backend/Dockerfile`):
     - Pre-deploy / Start command: `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`
     - Variables: `DATABASE_URL=${{Postgres.DATABASE_URL}}`, `REDIS_URL=${{Redis.REDIS_URL}}`, `JWT_SECRET_KEY=<random-32+-char-secret>`, `CORS_ORIGINS=<your-frontend-https-url>`
     - Generate a public domain (e.g. `https://pulse-api.up.railway.app`).
   - **Worker** (Root Directory: `backend`, Dockerfile: `backend/Dockerfile`):
     - Start command: `python -m app.workers.like_worker`
     - Variables: `DATABASE_URL=${{Postgres.DATABASE_URL}}`, `REDIS_URL=${{Redis.REDIS_URL}}`
   - **Frontend** (Root Directory: `frontend`, Dockerfile: `frontend/Dockerfile`):
     - Variables: `VITE_API_URL=https://<your-api-domain>`
     - Generate a public domain, then copy it into `CORS_ORIGINS` on the **API** service.

### Option 2: Render (Using `render.yaml` Blueprint)
1. Push your repo to GitHub, then in Render choose **New -> Blueprint** and select the repo.
2. Render creates `pulse-db` (Postgres), `pulse-redis` (Key Value), `pulse-api`, `pulse-worker`, and `pulse-frontend` (note: Render background `worker` services require a paid/starter plan, whereas Railway runs all 5 containers on its hobby/trial tier).
3. Set `VITE_API_URL` on `pulse-frontend` to your `pulse-api` URL, and `CORS_ORIGINS` on `pulse-api` to your `pulse-frontend` URL.
