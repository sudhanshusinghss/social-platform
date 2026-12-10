from fastapi import APIRouter

from app.api.v1 import auth, events, follows, likes, posts, users

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(follows.router)
api_router.include_router(posts.router)
api_router.include_router(likes.router)
api_router.include_router(events.router)
