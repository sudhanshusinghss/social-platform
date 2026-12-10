from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_optional_current_user
from app.api.v1.follows import get_follow_counts
from app.core.database import get_db
from app.models.follow import Follow
from app.models.user import User
from app.schemas.user import UserProfileStats, UserRead

router = APIRouter(prefix="/users", tags=["users"])


@router.get("", response_model=list[UserProfileStats])
async def list_users(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User | None, Depends(get_optional_current_user)],
    only_unfollowed: bool = Query(default=False),
    exclude_connected: bool = Query(default=False),
    limit: int = Query(default=50, ge=1, le=100),
) -> list[UserProfileStats]:
    query = select(User).order_by(User.created_at.desc(), User.id.desc())

    following_ids: set[int] = set()
    if current_user is not None:
        query = query.where(User.id != current_user.id)
        rows = await db.execute(
            select(Follow.following_id).where(Follow.follower_id == current_user.id)
        )
        following_ids = set(rows.scalars().all())
        excluded_ids = set(following_ids) if (only_unfollowed or exclude_connected) else set()

        if exclude_connected:
            follower_rows = await db.execute(
                select(Follow.follower_id).where(Follow.following_id == current_user.id)
            )
            excluded_ids |= set(follower_rows.scalars().all())

        if excluded_ids:
            query = query.where(User.id.notin_(excluded_ids))

    users = list((await db.execute(query.limit(limit))).scalars().all())
    if not users:
        return []

    user_ids = [u.id for u in users]
    follower_counts = dict(
        (
            await db.execute(
                select(Follow.following_id, func.count(Follow.id))
                .where(Follow.following_id.in_(user_ids))
                .group_by(Follow.following_id)
            )
        ).all()
    )
    following_counts = dict(
        (
            await db.execute(
                select(Follow.follower_id, func.count(Follow.id))
                .where(Follow.follower_id.in_(user_ids))
                .group_by(Follow.follower_id)
            )
        ).all()
    )

    return [
        UserProfileStats(
            id=u.id,
            username=u.username,
            created_at=u.created_at,
            followers_count=int(follower_counts.get(u.id, 0)),
            following_count=int(following_counts.get(u.id, 0)),
            is_following=u.id in following_ids,
        )
        for u in users
    ]


@router.get("/me", response_model=UserRead)
async def read_current_user(
    current_user: Annotated[User, Depends(get_current_user)],
) -> User:
    return current_user


@router.get("/{user_id}", response_model=UserProfileStats)
async def read_user_profile(
    user_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User | None, Depends(get_optional_current_user)],
) -> UserProfileStats:
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    followers_count, following_count = await get_follow_counts(db, user_id)
    is_following = False
    if current_user is not None and current_user.id != user_id:
        follow_row = (
            await db.execute(
                select(Follow.id).where(
                    Follow.follower_id == current_user.id,
                    Follow.following_id == user_id,
                )
            )
        ).scalar_one_or_none()
        is_following = follow_row is not None

    return UserProfileStats(
        id=user.id,
        username=user.username,
        created_at=user.created_at,
        followers_count=followers_count,
        following_count=following_count,
        is_following=is_following,
    )
