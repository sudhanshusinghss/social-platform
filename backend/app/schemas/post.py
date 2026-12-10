from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.user import UserPublic


class PostCreate(BaseModel):
    content: str = Field(min_length=1, max_length=1000)

    @field_validator("content")
    @classmethod
    def strip_and_validate_content(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Post content cannot be blank.")
        return stripped


class PostRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    author_id: int
    author: UserPublic
    content: str
    like_count: int
    liked_by_me: bool = False
    author_is_following: bool = False
    created_at: datetime


class PostListResponse(BaseModel):
    items: list[PostRead]
    total: int
    limit: int
    offset: int
