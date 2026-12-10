from datetime import datetime, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, status
from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_optional_current_user, get_redis
from app.core.config import settings
from app.core.database import get_db
from app.models.like import Like
from app.models.post import Post
from app.models.user import User
from app.schemas.like import LikeQueuedResponse, LikeStatusResponse

router = APIRouter(prefix="/posts", tags=["likes"])


async def _enqueue_like_action(
    *,
    action: Literal["like", "unlike"],
    post_id: int,
    user_id: int,
    db: AsyncSession,
    redis: Redis,
) -> LikeQueuedResponse:
    exists = await db.execute(select(Post.id).where(Post.id == post_id))
    if exists.scalar_one_or_none() is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Post not found",
        )

    stream_id = await redis.xadd(
        settings.LIKE_STREAM_KEY,
        {
            "action": action,
            "post_id": str(post_id),
            "user_id": str(user_id),
            "ts": datetime.now(timezone.utc).isoformat(),
        },
    )
    return LikeQueuedResponse(
        action=action,
        post_id=post_id,
        user_id=user_id,
        stream_id=str(stream_id),
    )


@router.post(
    "/{post_id}/like",
    response_model=LikeQueuedResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def like_post(
    post_id: int,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    redis: Annotated[Redis, Depends(get_redis)],
) -> LikeQueuedResponse:
    return await _enqueue_like_action(
        action="like",
        post_id=post_id,
        user_id=current_user.id,
        db=db,
        redis=redis,
    )


@router.delete(
    "/{post_id}/like",
    response_model=LikeQueuedResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def unlike_post(
    post_id: int,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    redis: Annotated[Redis, Depends(get_redis)],
) -> LikeQueuedResponse:
    return await _enqueue_like_action(
        action="unlike",
        post_id=post_id,
        user_id=current_user.id,
        db=db,
        redis=redis,
    )


@router.get("/{post_id}/likes", response_model=LikeStatusResponse)
async def get_like_status(
    post_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User | None, Depends(get_optional_current_user)],
) -> LikeStatusResponse:
    post_row = await db.execute(select(Post.like_count).where(Post.id == post_id))
    like_count = post_row.scalar_one_or_none()
    if like_count is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Post not found",
        )

    liked_by_me = False
    if current_user is not None:
        like_row = await db.execute(
            select(Like.id).where(
                Like.post_id == post_id,
                Like.user_id == current_user.id,
            )
        )
        liked_by_me = like_row.scalar_one_or_none() is not None

    return LikeStatusResponse(
        post_id=post_id,
        like_count=like_count,
        liked_by_me=liked_by_me,
    )
