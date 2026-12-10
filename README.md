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

## $0/Month Forever Interview Deployment (No Expiry, No Credit Card)

1. **PostgreSQL (Neon.tech — Free Forever)**: Create a free project on https://neon.tech and copy the `postgresql://...` connection string.
2. **Redis (Redis Cloud — Free Forever)**: Create a free 30 MB database on https://redis.io/cloud and copy the `redis://default:<password>@<host>:<port>` URL.
3. **Backend + Frontend (Render — Free Forever)**:
   - In Render, click **New → Blueprint** and select your GitHub repo (`render.yaml`).
   - Paste your Neon `DATABASE_URL` and Redis Cloud `REDIS_URL` into `pulse-api`. (`RUN_EMBEDDED_WORKER=true` runs the Redis Streams worker inside the free web service, and `SEED_DEMO_DATA=true` populates demo data automatically.)
   - Set `VITE_API_URL` on `pulse-frontend` to your `pulse-api` URL, and `CORS_ORIGINS` on `pulse-api` to your `pulse-frontend` URL.
