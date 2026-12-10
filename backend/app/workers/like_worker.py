import asyncio
import json
import logging
import signal
from collections import Counter
from typing import Any

from redis.asyncio import Redis
from redis.exceptions import ResponseError
from sqlalchemy import delete, func, select, tuple_, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import settings
from app.core.database import AsyncSessionLocal, engine
from app.core.redis import close_redis_client, get_redis_client
from app.models.like import Like
from app.models.post import Post
from app.models.user import User

logger = logging.getLogger("like_worker")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)


async def ensure_consumer_group(
    redis: Redis,
    stream_key: str = settings.LIKE_STREAM_KEY,
    group_name: str = settings.LIKE_CONSUMER_GROUP,
) -> None:
    """Create the Redis Stream and consumer group if they do not exist."""
    try:
        await redis.xgroup_create(
            name=stream_key,
            groupname=group_name,
            id="0",
            mkstream=True,
        )
    except ResponseError as exc:
        if "BUSYGROUP" not in str(exc):
            raise


def _collapse_batch(
    entries: list[tuple[str, dict[str, Any]]],
) -> tuple[list[str], dict[tuple[int, int], str]]:
    """Collapse multiple events for the same (post_id, user_id) in stream order."""
    stream_ids: list[str] = []
    final_actions: dict[tuple[int, int], str] = {}

    for stream_id, fields in entries:
        stream_ids.append(stream_id)
        action = fields.get("action")
        if action not in ("like", "unlike"):
            continue
        try:
            post_id = int(fields["post_id"])
            user_id = int(fields["user_id"])
        except (KeyError, TypeError, ValueError):
            continue
        final_actions[(post_id, user_id)] = action

    return stream_ids, final_actions


async def flush_like_entries(
    entries: list[tuple[str, dict[str, Any]]],
    *,
    redis: Redis,
    session_factory: async_sessionmaker[AsyncSession] = AsyncSessionLocal,
    stream_key: str = settings.LIKE_STREAM_KEY,
    group_name: str = settings.LIKE_CONSUMER_GROUP,
    events_channel: str = settings.EVENTS_CHANNEL,
) -> int:
    """Persist a batch of Redis Stream like/unlike events idempotently into PostgreSQL."""
    if not entries:
        return 0

    stream_ids, final_actions = _collapse_batch(entries)
    if not final_actions:
        if stream_ids:
            await redis.xack(stream_key, group_name, *stream_ids)
        return len(stream_ids)

    candidate_post_ids = {post_id for post_id, _ in final_actions}
    candidate_user_ids = {user_id for _, user_id in final_actions}

    updated_counts: dict[int, int] = {}
    applied_events: list[dict[str, Any]] = []

    async with session_factory() as session:
        async with session.begin():
            existing_posts = set(
                (
                    await session.execute(
                        select(Post.id).where(Post.id.in_(candidate_post_ids))
                    )
                )
                .scalars()
                .all()
            )
            existing_users = set(
                (
                    await session.execute(
                        select(User.id).where(User.id.in_(candidate_user_ids))
                    )
                )
                .scalars()
                .all()
            )

            like_rows: list[dict[str, int]] = []
            unlike_pairs: list[tuple[int, int]] = []

            for (post_id, user_id), action in final_actions.items():
                if post_id not in existing_posts or user_id not in existing_users:
                    continue
                if action == "like":
                    like_rows.append({"post_id": post_id, "user_id": user_id})
                else:
                    unlike_pairs.append((post_id, user_id))
                applied_events.append(
                    {"post_id": post_id, "user_id": user_id, "action": action}
                )

            inserted_counts: Counter[int] = Counter()
            if like_rows:
                stmt = (
                    pg_insert(Like)
                    .values(like_rows)
                    .on_conflict_do_nothing(constraint="uq_likes_post_user")
                    .returning(Like.post_id)
                )
                inserted_post_ids = (await session.execute(stmt)).scalars().all()
                inserted_counts.update(inserted_post_ids)

            deleted_counts: Counter[int] = Counter()
            if unlike_pairs:
                del_stmt = (
                    delete(Like)
                    .where(tuple_(Like.post_id, Like.user_id).in_(unlike_pairs))
                    .returning(Like.post_id)
                )
                deleted_post_ids = (await session.execute(del_stmt)).scalars().all()
                deleted_counts.update(deleted_post_ids)

            affected_post_ids = set(inserted_counts) | set(deleted_counts)
            for post_id in affected_post_ids:
                delta = inserted_counts[post_id] - deleted_counts[post_id]
                if delta == 0:
                    continue
                upd_stmt = (
                    update(Post)
                    .where(Post.id == post_id)
                    .values(like_count=func.greatest(0, Post.like_count + delta))
                    .returning(Post.like_count)
                )
                new_count = (await session.execute(upd_stmt)).scalar_one_or_none()
                if new_count is not None:
                    updated_counts[post_id] = int(new_count)

    await redis.xack(stream_key, group_name, *stream_ids)

    if updated_counts or applied_events:
        await redis.publish(
            events_channel,
            json.dumps(
                {
                    "type": "likes_updated",
                    "counts": {str(pid): count for pid, count in updated_counts.items()},
                    "events": applied_events,
                }
            ),
        )

    return len(stream_ids)


async def consume_once(
    redis: Redis,
    *,
    consumer_name: str = "worker-1",
    batch_size: int = 100,
    block_ms: int = 1000,
    claim_idle_ms: int = 30000,
    session_factory: async_sessionmaker[AsyncSession] = AsyncSessionLocal,
    stream_key: str = settings.LIKE_STREAM_KEY,
    group_name: str = settings.LIKE_CONSUMER_GROUP,
    events_channel: str = settings.EVENTS_CHANNEL,
) -> int:
    """Reclaim stale pending entries or read a fresh batch from Redis Streams."""
    await ensure_consumer_group(redis, stream_key=stream_key, group_name=group_name)

    claimed = await redis.xautoclaim(
        name=stream_key,
        groupname=group_name,
        consumername=consumer_name,
        min_idle_time=claim_idle_ms,
        start_id="0-0",
        count=batch_size,
    )
    # xautoclaim returns (next_start_id, entries, deleted_ids)
    pending_entries = claimed[1] if len(claimed) > 1 else []
    if pending_entries:
        return await flush_like_entries(
            pending_entries,
            redis=redis,
            session_factory=session_factory,
            stream_key=stream_key,
            group_name=group_name,
            events_channel=events_channel,
        )

    streams = await redis.xreadgroup(
        groupname=group_name,
        consumername=consumer_name,
        streams={stream_key: ">"},
        count=batch_size,
        block=block_ms,
    )
    if not streams:
        return 0

    entries = streams[0][1]
    return await flush_like_entries(
        entries,
        redis=redis,
        session_factory=session_factory,
        stream_key=stream_key,
        group_name=group_name,
        events_channel=events_channel,
    )


async def run_worker_loop(stop_event: asyncio.Event) -> None:
    """Poll Redis Streams and flush batched likes until stop_event is set."""
    redis = get_redis_client()
    logger.info(
        "Starting like worker (stream=%s, group=%s)",
        settings.LIKE_STREAM_KEY,
        settings.LIKE_CONSUMER_GROUP,
    )
    while not stop_event.is_set():
        try:
            processed = await consume_once(redis, block_ms=1000)
            if processed:
                logger.info("Flushed batch of %d like event(s) to PostgreSQL", processed)
        except asyncio.CancelledError:
            logger.info("Worker cancelled, shutting down.")
            raise
        except Exception:
            logger.exception("Like worker iteration failed; retrying in 2s")
            await asyncio.sleep(2)


async def run_worker() -> None:
    """Run the standalone Redis Streams write-behind worker process."""
    stop_event = asyncio.Event()

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop_event.set)
        except NotImplementedError:
            # Windows event loops do not support add_signal_handler
            pass

    try:
        await run_worker_loop(stop_event)
    except asyncio.CancelledError:
        pass
    finally:
        await close_redis_client()
        await engine.dispose()


if __name__ == "__main__":
    try:
        asyncio.run(run_worker())
    except KeyboardInterrupt:
        logger.info("Like worker stopped by user.")
