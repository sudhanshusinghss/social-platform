import asyncio
from contextlib import suppress

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.core.config import settings
from app.core.redis import get_redis_client

router = APIRouter(tags=["events"])


@router.websocket("/ws")
async def realtime_events(websocket: WebSocket) -> None:
    """Stream real-time post and batched like updates from Redis Pub/Sub."""
    await websocket.accept()
    redis = get_redis_client()
    pubsub = redis.pubsub()
    await pubsub.subscribe(settings.EVENTS_CHANNEL)

    async def forward_pubsub() -> None:
        async for message in pubsub.listen():
            if message.get("type") == "message" and message.get("data"):
                await websocket.send_text(str(message["data"]))

    async def receive_client() -> None:
        while True:
            await websocket.receive_text()

    forward_task = asyncio.create_task(forward_pubsub())
    receive_task = asyncio.create_task(receive_client())

    try:
        done, pending = await asyncio.wait(
            {forward_task, receive_task},
            return_when=asyncio.FIRST_COMPLETED,
        )
        for task in pending:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task
        for task in done:
            exc = task.exception()
            if exc is not None and not isinstance(exc, WebSocketDisconnect):
                raise exc
    except WebSocketDisconnect:
        pass
    finally:
        with suppress(Exception):
            await pubsub.unsubscribe(settings.EVENTS_CHANNEL)
            await pubsub.aclose()
