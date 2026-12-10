from httpx import AsyncClient
from redis.asyncio import Redis
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models.like import Like
from app.models.post import Post
from app.workers.like_worker import consume_once
from tests.conftest import (
    TEST_CONSUMER_GROUP,
    TEST_EVENTS_CHANNEL,
    TEST_STREAM_KEY,
    register_and_login,
)


async def test_write_behind_likes_batch_and_idempotency(
    client: AsyncClient,
    redis_client: Redis,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    user1, token1 = await register_and_login(
        client, username="user1", email="user1@example.com"
    )
    user2, token2 = await register_and_login(
        client, username="user2", email="user2@example.com"
    )

    post_res = await client.post(
        "/api/v1/posts",
        json={"content": "Batching likes with Redis Streams"},
        headers={"Authorization": f"Bearer {token1}"},
    )
    assert post_res.status_code == 201
    post_id = post_res.json()["id"]

    # Enqueue duplicate likes from user1 and one like from user2
    res1 = await client.post(
        f"/api/v1/posts/{post_id}/like",
        headers={"Authorization": f"Bearer {token1}"},
    )
    res2 = await client.post(
        f"/api/v1/posts/{post_id}/like",
        headers={"Authorization": f"Bearer {token1}"},
    )
    res3 = await client.post(
        f"/api/v1/posts/{post_id}/like",
        headers={"Authorization": f"Bearer {token2}"},
    )
    assert res1.status_code == 202
    assert res2.status_code == 202
    assert res3.status_code == 202

    # Confirm events are queued in Redis Stream and not yet in PostgreSQL
    assert await redis_client.xlen(TEST_STREAM_KEY) == 3

    # Flush batch via write-behind worker
    processed = await consume_once(
        redis_client,
        block_ms=10,
        session_factory=db_session_factory,
        stream_key=TEST_STREAM_KEY,
        group_name=TEST_CONSUMER_GROUP,
        events_channel=TEST_EVENTS_CHANNEL,
    )
    assert processed == 3

    # Verify PostgreSQL contains exactly 2 unique likes and like_count == 2
    async with db_session_factory() as session:
        like_rows = (
            await session.execute(select(func.count(Like.id)).where(Like.post_id == post_id))
        ).scalar_one()
        like_count = (
            await session.execute(select(Post.like_count).where(Post.id == post_id))
        ).scalar_one()
        assert like_rows == 2
        assert like_count == 2

    # Subsequent duplicate like in a separate batch must remain idempotent via uq_likes_post_user
    res4 = await client.post(
        f"/api/v1/posts/{post_id}/like",
        headers={"Authorization": f"Bearer {token1}"},
    )
    assert res4.status_code == 202
    processed_dup = await consume_once(
        redis_client,
        block_ms=10,
        session_factory=db_session_factory,
        stream_key=TEST_STREAM_KEY,
        group_name=TEST_CONSUMER_GROUP,
        events_channel=TEST_EVENTS_CHANNEL,
    )
    assert processed_dup == 1

    status_res = await client.get(
        f"/api/v1/posts/{post_id}/likes",
        headers={"Authorization": f"Bearer {token1}"},
    )
    assert status_res.status_code == 200
    assert status_res.json() == {
        "post_id": post_id,
        "like_count": 2,
        "liked_by_me": True,
    }

    # Test unlike flow + collapsing in stream order
    unlike_res = await client.delete(
        f"/api/v1/posts/{post_id}/like",
        headers={"Authorization": f"Bearer {token1}"},
    )
    assert unlike_res.status_code == 202
    await consume_once(
        redis_client,
        block_ms=10,
        session_factory=db_session_factory,
        stream_key=TEST_STREAM_KEY,
        group_name=TEST_CONSUMER_GROUP,
        events_channel=TEST_EVENTS_CHANNEL,
    )

    status_after_unlike = await client.get(
        f"/api/v1/posts/{post_id}/likes",
        headers={"Authorization": f"Bearer {token1}"},
    )
    assert status_after_unlike.status_code == 200
    assert status_after_unlike.json() == {
        "post_id": post_id,
        "like_count": 1,
        "liked_by_me": False,
    }
    assert user1["id"] != user2["id"]
