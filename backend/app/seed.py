import asyncio
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.core.database import AsyncSessionLocal, engine
from app.core.security import hash_password
from app.models import Follow, Like, Post, User

DEMO_PASSWORD = "password123"

DEMO_USERS = [
    ("sudhanshu", "sudhanshu@pulse.dev"),
    ("priya_k", "priya@pulse.dev"),
    ("arjun_dev", "arjun@pulse.dev"),
    ("meera", "meera@pulse.dev"),
    ("rohan_s", "rohan@pulse.dev"),
    ("ananya", "ananya@pulse.dev"),
    ("vikram_99", "vikram@pulse.dev"),
]

# (author_username, content, minutes_ago)
DEMO_POSTS = [
    (
        "priya_k",
        "Shipped my first FastAPI endpoint today. The free docs page is a nice touch.",
        2,
    ),
    (
        "arjun_dev",
        "Redis Streams finally clicked: the worker only acknowledges an event after the database write succeeds.",
        60,
    ),
    (
        "meera",
        "Morning walk in Cubbon Park before standup. Highly recommend.",
        1440,
    ),
    (
        "rohan_s",
        "Testing idempotency with PostgreSQL unique constraints + ON CONFLICT DO NOTHING. Zero duplicate likes!",
        180,
    ),
    (
        "ananya",
        "Docker Compose brings up Postgres, Redis, Alembic migrations, FastAPI, worker, and React in one command.",
        240,
    ),
    (
        "sudhanshu",
        "Welcome to Pulse! Post updates, follow people, and test real-time likes powered by Redis Streams.",
        320,
    ),
]

# (follower_username, following_username)
DEMO_FOLLOWS = [
    ("sudhanshu", "priya_k"),
    ("sudhanshu", "arjun_dev"),
    ("priya_k", "sudhanshu"),
    ("meera", "sudhanshu"),
    ("priya_k", "arjun_dev"),
    ("arjun_dev", "meera"),
]

# (post_author_username, liker_usernames)
DEMO_LIKES = [
    ("priya_k", ["sudhanshu", "arjun_dev", "meera"]),
    ("arjun_dev", ["sudhanshu", "priya_k", "rohan_s", "ananya"]),
    ("meera", ["priya_k", "vikram_99"]),
    ("rohan_s", ["arjun_dev"]),
    ("ananya", ["priya_k", "meera"]),
    ("sudhanshu", ["priya_k", "meera"]),
]


async def seed(*, dispose_engine: bool = True) -> None:
    now = datetime.now(timezone.utc)
    hashed_pw = hash_password(DEMO_PASSWORD)

    async with AsyncSessionLocal() as session:
        async with session.begin():
            users_by_name: dict[str, User] = {}
            for username, email in DEMO_USERS:
                existing = (
                    await session.execute(select(User).where(User.username == username))
                ).scalar_one_or_none()
                if existing is None:
                    user = User(
                        username=username,
                        email=email,
                        hashed_password=hashed_pw,
                    )
                    session.add(user)
                    await session.flush()
                    users_by_name[username] = user
                else:
                    users_by_name[username] = existing

            posts_by_author: dict[str, Post] = {}
            for author_name, content, minutes_ago in DEMO_POSTS:
                author = users_by_name[author_name]
                existing_post = (
                    await session.execute(
                        select(Post).where(
                            Post.author_id == author.id,
                            Post.content == content,
                        )
                    )
                ).scalar_one_or_none()
                if existing_post is None:
                    post = Post(
                        author_id=author.id,
                        content=content,
                        created_at=now - timedelta(minutes=minutes_ago),
                    )
                    session.add(post)
                    await session.flush()
                    posts_by_author[author_name] = post
                else:
                    posts_by_author[author_name] = existing_post

            follow_rows = [
                {
                    "follower_id": users_by_name[follower].id,
                    "following_id": users_by_name[following].id,
                }
                for follower, following in DEMO_FOLLOWS
            ]
            if follow_rows:
                await session.execute(
                    pg_insert(Follow)
                    .values(follow_rows)
                    .on_conflict_do_nothing(constraint="uq_follows_follower_following")
                )

            # Seed sample connections for existing user 'rain' if present
            rain_user = (
                await session.execute(select(User).where(User.username == "rain"))
            ).scalar_one_or_none()
            if rain_user is not None:
                rain_follows = [
                    # Followers of rain
                    {"follower_id": users_by_name["priya_k"].id, "following_id": rain_user.id},
                    {"follower_id": users_by_name["meera"].id, "following_id": rain_user.id},
                    # Accounts rain follows
                    {"follower_id": rain_user.id, "following_id": users_by_name["priya_k"].id},
                    {"follower_id": rain_user.id, "following_id": users_by_name["arjun_dev"].id},
                ]
                await session.execute(
                    pg_insert(Follow)
                    .values(rain_follows)
                    .on_conflict_do_nothing(constraint="uq_follows_follower_following")
                )

            like_rows = []
            for author_name, likers in DEMO_LIKES:
                post = posts_by_author[author_name]
                for liker_name in likers:
                    like_rows.append(
                        {
                            "post_id": post.id,
                            "user_id": users_by_name[liker_name].id,
                        }
                    )
            if like_rows:
                await session.execute(
                    pg_insert(Like)
                    .values(like_rows)
                    .on_conflict_do_nothing(constraint="uq_likes_post_user")
                )

            # Sync materialized like_count for seeded posts
            for post in posts_by_author.values():
                count = int(
                    (
                        await session.execute(
                            select(func.count(Like.id)).where(Like.post_id == post.id)
                        )
                    ).scalar_one()
                )
                await session.execute(
                    update(Post).where(Post.id == post.id).values(like_count=count)
                )

    if dispose_engine:
        await engine.dispose()
    print("Seeded 7 demo users, 6 posts, follow relationships, and likes.")


if __name__ == "__main__":
    asyncio.run(seed())
