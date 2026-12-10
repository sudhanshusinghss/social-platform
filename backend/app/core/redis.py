from redis.asyncio import Redis, from_url

from app.core.config import settings

redis_client: Redis | None = None


def get_redis_client() -> Redis:
    global redis_client
    if redis_client is None:
        redis_client = from_url(settings.REDIS_URL, decode_responses=True)
    return redis_client


async def close_redis_client() -> None:
    global redis_client
    if redis_client is not None:
        await redis_client.aclose()
        redis_client = None