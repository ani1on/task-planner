from datetime import datetime
from typing import ClassVar

from pydantic import BaseModel, ConfigDict, Field

from .common import WriteModel


class NoteCreate(WriteModel):
    nullable: ClassVar[set[str]] = {"project_id", "task_id"}
    title: str = Field(min_length=1, max_length=255)
    content: str = Field(min_length=1)
    project_id: int | None = None
    task_id: int | None = None
    is_pinned: bool = False


class NoteUpdate(WriteModel):
    nullable: ClassVar[set[str]] = {"project_id", "task_id"}
    title: str | None = Field(default=None, min_length=1, max_length=255)
    content: str | None = Field(default=None, min_length=1)
    project_id: int | None = None
    task_id: int | None = None
    is_pinned: bool | None = None


class NoteResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    project_id: int | None
    task_id: int | None
    title: str
    content: str
    is_pinned: bool
    created_at: datetime
    updated_at: datetime
