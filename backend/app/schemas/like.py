from typing import Literal

from pydantic import BaseModel


class LikeQueuedResponse(BaseModel):
    status: Literal["queued"] = "queued"
    action: Literal["like", "unlike"]
    post_id: int
    user_id: int
    stream_id: str


class LikeStatusResponse(BaseModel):
    post_id: int
    like_count: int
    liked_by_me: bool
