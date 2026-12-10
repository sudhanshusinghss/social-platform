import json
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from redis.asyncio import Redis
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_current_user, get_optional_current_user, get_redis
from app.core.config import settings
from app.core.database import get_db
from app.models.follow import Follow
from app.models.like import Like
from app.models.post import Post
from app.models.user import User
from app.schemas.post import PostCreate, PostListResponse, PostRead
from app.schemas.user import UserPublic

router = APIRouter(prefix="/posts", tags=["posts"])


async def _serialize_posts(
    db: AsyncSession,
    posts: list[Post],
    current_user_id: int | None,
) -> list[PostRead]:
    liked_post_ids: set[int] = set()
    followed_author_ids: set[int] = set()
    if current_user_id is not None and posts:
        post_ids = [post.id for post in posts]
        author_ids = {post.author_id for post in posts}
        liked_rows = await db.execute(
            select(Like.post_id).where(
                Like.user_id == current_user_id,
                Like.post_id.in_(post_ids),
            )
        )
        liked_post_ids = set(liked_rows.scalars().all())

        follow_rows = await db.execute(
            select(Follow.following_id).where(
                Follow.follower_id == current_user_id,
                Follow.following_id.in_(author_ids),
            )
        )
        followed_author_ids = set(follow_rows.scalars().all())

    return [
        PostRead(
            id=post.id,
            author_id=post.author_id,
            author=UserPublic.model_validate(post.author),
            content=post.content,
            like_count=post.like_count,
            liked_by_me=post.id in liked_post_ids,
            author_is_following=post.author_id in followed_author_ids,
            created_at=post.created_at,
        )
        for post in posts
    ]


@router.post("", response_model=PostRead, status_code=status.HTTP_201_CREATED)
async def create_post(
    payload: PostCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    redis: Annotated[Redis, Depends(get_redis)],
) -> PostRead:
    post = Post(author_id=current_user.id, content=payload.content)
    db.add(post)
    await db.commit()
    await db.refresh(post, attribute_names=["author"])

    serialized = (await _serialize_posts(db, [post], current_user.id))[0]
    await redis.publish(
        settings.EVENTS_CHANNEL,
        json.dumps(
            {
                "type": "post_created",
                "post": serialized.model_dump(mode="json") | {"liked_by_me": False},
            }
        ),
    )
    return serialized


@router.get("", response_model=PostListResponse)
async def list_posts(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User | None, Depends(get_optional_current_user)],
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    author_id: int | None = Query(default=None, ge=1),
    feed: Literal["all", "following"] = Query(default="all"),
) -> PostListResponse:
    base_query = select(Post)
    count_query = select(func.count(Post.id))
    if author_id is not None:
        base_query = base_query.where(Post.author_id == author_id)
        count_query = count_query.where(Post.author_id == author_id)

    if feed == "following":
        if current_user is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required for following feed",
                headers={"WWW-Authenticate": "Bearer"},
            )
        following_subquery = select(Follow.following_id).where(
            Follow.follower_id == current_user.id
        )
        base_query = base_query.where(Post.author_id.in_(following_subquery))
        count_query = count_query.where(Post.author_id.in_(following_subquery))

    total = int((await db.execute(count_query)).scalar_one())
    rows = await db.execute(
        base_query.options(selectinload(Post.author))
        .order_by(Post.created_at.desc(), Post.id.desc())
        .limit(limit)
        .offset(offset)
    )
    posts = list(rows.scalars().all())
    items = await _serialize_posts(db, posts, current_user.id if current_user else None)
    return PostListResponse(items=items, total=total, limit=limit, offset=offset)


@router.get("/{post_id}", response_model=PostRead)
async def get_post(
    post_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User | None, Depends(get_optional_current_user)],
) -> PostRead:
    result = await db.execute(
        select(Post).options(selectinload(Post.author)).where(Post.id == post_id)
    )
    post = result.scalar_one_or_none()
    if post is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Post not found",
        )
    items = await _serialize_posts(db, [post], current_user.id if current_user else None)
    return items[0]


@router.delete("/{post_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_post(
    post_id: int,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    redis: Annotated[Redis, Depends(get_redis)],
) -> Response:
    result = await db.execute(select(Post).where(Post.id == post_id))
    post = result.scalar_one_or_none()
    if post is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Post not found",
        )
    if post.author_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to delete this post",
        )

    await db.delete(post)
    await db.commit()
    await redis.publish(
        settings.EVENTS_CHANNEL,
        json.dumps({"type": "post_deleted", "post_id": post_id}),
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
