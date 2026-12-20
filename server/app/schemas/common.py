from typing import Any, ClassVar

from pydantic import BaseModel, ValidationInfo, field_validator


class WriteModel(BaseModel):
    # A PATCH can omit a required column, but cannot clear it.
    nullable: ClassVar[set[str]] = set()

    @field_validator("*", mode="before")
    @classmethod
    def validate_value(cls, value: Any, info: ValidationInfo) -> Any:
        if value is None and info.field_name not in cls.nullable:
            raise ValueError("Field cannot be null")
        if isinstance(value, str) and info.field_name in {
            "title", "name", "nick_name", "color", "content", "timezone"
        }:
            if not value.strip():
                raise ValueError("Field cannot be blank")
            return value if info.field_name == "content" else value.strip()
        return value


class MessageResponse(BaseModel):
    message: str


class ErrorResponse(BaseModel):
    code: str
    detail: str
    extra: dict[str, Any] = {}


class HealthResponse(BaseModel):
    status: str


class DatabaseHealthResponse(BaseModel):
    status: str
    database: str
