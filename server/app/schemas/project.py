from datetime import datetime
from typing import ClassVar, Literal

from pydantic import BaseModel, ConfigDict, Field

from .common import WriteModel

ProjectIcon = Literal[
    "folder",
    "calendar",
    "grid",
    "list",
    "columns",
    "note",
    "clock",
    "sun",
    "moon",
    "bell",
    "star",
    "heart",
    "code",
    "flag",
]


class ProjectCreate(WriteModel):
    icon: ProjectIcon = "folder"
    nullable: ClassVar[set[str]] = {"description"}
    name: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=5555)
    color: str = Field(default="blue", max_length=20)


class ProjectUpdate(WriteModel):
    icon: ProjectIcon | None = None
    nullable: ClassVar[set[str]] = {"description"}
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=5555)
    color: str | None = Field(default=None, max_length=20)
    status: Literal["active", "archived"] | None = None


class ProjectResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    owner_id: int
    name: str
    description: str | None
    icon: ProjectIcon
    color: str
    status: str
    role: str | None = None
    progress: int = 0
    tasks_total: int = 0
    tasks_done: int = 0
    created_at: datetime
    updated_at: datetime
