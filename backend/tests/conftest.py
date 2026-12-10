from collections.abc import AsyncGenerator

import pytest
from httpx import ASGITransport, AsyncClient
from redis.asyncio import Redis, from_url
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

import app.models  # noqa: F401
from app.api.deps import get_redis
from app.core.config import settings
from app.core.database import Base, get_db
from app.main import app

ADMIN_DATABASE_URL = settings.DATABASE_URL.rsplit("/", 1)[0] + "/postgres"
TEST_DATABASE_URL = settings.DATABASE_URL.rsplit("/", 1)[0] + "/social_platform_test"
TEST_STREAM_KEY = "likes:stream:test"
TEST_CONSUMER_GROUP = "likes_group_test"
TEST_EVENTS_CHANNEL = "social:events:test"


@pytest.fixture(autouse=True)
def _override_stream_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "LIKE_STREAM_KEY", TEST_STREAM_KEY)
    monkeypatch.setattr(settings, "LIKE_CONSUMER_GROUP", TEST_CONSUMER_GROUP)
    monkeypatch.setattr(settings, "EVENTS_CHANNEL", TEST_EVENTS_CHANNEL)


@pytest.fixture
async def db_session_factory() -> AsyncGenerator[async_sessionmaker[AsyncSession], None]:
    admin_engine = create_async_engine(
        ADMIN_DATABASE_URL,
        isolation_level="AUTOCOMMIT",
        poolclass=NullPool,
    )
    async with admin_engine.connect() as conn:
        exists = (
            await conn.execute(
                text("SELECT 1 FROM pg_database WHERE datname = 'social_platform_test'")
            )
        ).scalar_one_or_none()
        if exists is None:
            await conn.execute(text("CREATE DATABASE social_platform_test"))
    await admin_engine.dispose()

    test_engine = create_async_engine(TEST_DATABASE_URL, poolclass=NullPool)
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )
    try:
        yield session_factory
    finally:
        async with test_engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
        await test_engine.dispose()


@pytest.fixture
async def db_session(
    db_session_factory: async_sessionmaker[AsyncSession],
) -> AsyncGenerator[AsyncSession, None]:
    async with db_session_factory() as session:
        yield session


@pytest.fixture
async def redis_client() -> AsyncGenerator[Redis, None]:
    client = from_url(settings.REDIS_URL, decode_responses=True)
    await client.delete(TEST_STREAM_KEY)
    try:
        yield client
    finally:
        await client.delete(TEST_STREAM_KEY)
        await client.aclose()


@pytest.fixture
async def client(
    db_session_factory: async_sessionmaker[AsyncSession],
    redis_client: Redis,
) -> AsyncGenerator[AsyncClient, None]:
    async def _override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with db_session_factory() as session:
            yield session

    def _override_get_redis() -> Redis:
        return redis_client

    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_redis] = _override_get_redis

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    app.dependency_overrides.clear()


async def register_and_login(
    client: AsyncClient,
    *,
    username: str = "alice",
    email: str = "alice@example.com",
    password: str = "secret123",
) -> tuple[dict, str]:
    reg_res = await client.post(
        "/api/v1/auth/register",
        json={"username": username, "email": email, "password": password},
    )
    assert reg_res.status_code == 201, reg_res.text
    login_res = await client.post(
        "/api/v1/auth/login",
        json={"identifier": email, "password": password},
    )
    assert login_res.status_code == 200, login_res.text
    token = login_res.json()["access_token"]
    return reg_res.json(), token
