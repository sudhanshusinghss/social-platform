from pydantic import BaseModel


class FollowStatusResponse(BaseModel):
    follower_id: int
    following_id: int
    is_following: bool
    followers_count: int
    following_count: int
