import asyncio
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.api.v1 import api_router
from app.core.config import settings
from app.core.database import AsyncSessionLocal, engine
from app.core.redis import close_redis_client, get_redis_client
from app.seed import seed
from app.workers.like_worker import run_worker_loop


@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.SEED_DEMO_DATA:
        await seed(dispose_engine=False)

    stop_event = asyncio.Event()
    worker_task: asyncio.Task[None] | None = None
    if settings.RUN_EMBEDDED_WORKER:
        worker_task = asyncio.create_task(run_worker_loop(stop_event))

    try:
        yield
    finally:
        stop_event.set()
        if worker_task is not None:
            worker_task.cancel()
            with suppress(asyncio.CancelledError):
                await worker_task
        await close_redis_client()
        await engine.dispose()


app = FastAPI(
    title=settings.PROJECT_NAME,
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix=settings.API_V1_PREFIX)


@app.get("/health", tags=["health"])
async def health_check() -> dict[str, str]:
    async with AsyncSessionLocal() as session:
        await session.execute(text("SELECT 1"))
    redis = get_redis_client()
    await redis.ping()
    return {"status": "ok", "postgres": "ok", "redis": "ok"}
