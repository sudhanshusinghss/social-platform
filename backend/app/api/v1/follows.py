import json
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from redis.asyncio import Redis
from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_redis
from app.core.config import settings
from app.core.database import get_db
from app.models.follow import Follow
from app.models.user import User
from app.schemas.follow import FollowStatusResponse
from app.schemas.user import UserPublic

router = APIRouter(prefix="/users", tags=["follows"])


async def _ensure_user_exists(db: AsyncSession, user_id: int) -> None:
    exists = (await db.execute(select(User.id).where(User.id == user_id))).scalar_one_or_none()
    if exists is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )


async def get_follow_counts(db: AsyncSession, user_id: int) -> tuple[int, int]:
    followers_count = int(
        (
            await db.execute(
                select(func.count(Follow.id)).where(Follow.following_id == user_id)
            )
        ).scalar_one()
    )
    following_count = int(
        (
            await db.execute(
                select(func.count(Follow.id)).where(Follow.follower_id == user_id)
            )
        ).scalar_one()
    )
    return followers_count, following_count


@router.post("/{user_id}/follow", response_model=FollowStatusResponse)
async def follow_user(
    user_id: int,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    redis: Annotated[Redis, Depends(get_redis)],
) -> FollowStatusResponse:
    if user_id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot follow yourself",
        )
    await _ensure_user_exists(db, user_id)

    stmt = (
        pg_insert(Follow)
        .values(follower_id=current_user.id, following_id=user_id)
        .on_conflict_do_nothing(constraint="uq_follows_follower_following")
    )
    await db.execute(stmt)
    await db.commit()

    followers_count, following_count = await get_follow_counts(db, user_id)
    await redis.publish(
        settings.EVENTS_CHANNEL,
        json.dumps(
            {
                "type": "follow_updated",
                "follower_id": current_user.id,
                "following_id": user_id,
                "is_following": True,
                "followers_count": followers_count,
            }
        ),
    )
    return FollowStatusResponse(
        follower_id=current_user.id,
        following_id=user_id,
        is_following=True,
        followers_count=followers_count,
        following_count=following_count,
    )


@router.delete("/{user_id}/follow", response_model=FollowStatusResponse)
async def unfollow_user(
    user_id: int,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    redis: Annotated[Redis, Depends(get_redis)],
) -> FollowStatusResponse:
    if user_id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot unfollow yourself",
        )
    await _ensure_user_exists(db, user_id)

    await db.execute(
        delete(Follow).where(
            Follow.follower_id == current_user.id,
            Follow.following_id == user_id,
        )
    )
    await db.commit()

    followers_count, following_count = await get_follow_counts(db, user_id)
    await redis.publish(
        settings.EVENTS_CHANNEL,
        json.dumps(
            {
                "type": "follow_updated",
                "follower_id": current_user.id,
                "following_id": user_id,
                "is_following": False,
                "followers_count": followers_count,
            }
        ),
    )
    return FollowStatusResponse(
        follower_id=current_user.id,
        following_id=user_id,
        is_following=False,
        followers_count=followers_count,
        following_count=following_count,
    )


@router.get("/{user_id}/followers", response_model=list[UserPublic])
async def list_followers(
    user_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[User]:
    await _ensure_user_exists(db, user_id)
    rows = await db.execute(
        select(User)
        .join(Follow, Follow.follower_id == User.id)
        .where(Follow.following_id == user_id)
        .order_by(Follow.created_at.desc())
    )
    return list(rows.scalars().all())


@router.get("/{user_id}/following", response_model=list[UserPublic])
async def list_following(
    user_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[User]:
    await _ensure_user_exists(db, user_id)
    rows = await db.execute(
        select(User)
        .join(Follow, Follow.following_id == User.id)
        .where(Follow.follower_id == user_id)
        .order_by(Follow.created_at.desc())
    )
    return list(rows.scalars().all())
