from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from .common import WriteModel


class CommentCreate(WriteModel):
    task_id: int
    content: str = Field(min_length=1)


class CommentUpdate(WriteModel):
    content: str = Field(min_length=1)


class CommentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    task_id: int
    author_id: int
    content: str
    created_at: datetime
    updated_at: datetime
