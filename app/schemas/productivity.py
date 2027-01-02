from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from app.api.common import UtcDatetime

Priority = Literal["low", "medium", "high"]
Status = Literal["todo", "in_progress", "completed", "cancelled"]


class ConversationIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)


class TaskIn(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    description: str | None = Field(None, max_length=10000)
    priority: Priority = "medium"
    due_at: UtcDatetime | None = None


class TaskUpdate(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=255)
    description: str | None = Field(None, max_length=10000)
    priority: Priority | None = None
    status: Status | None = None
    due_at: UtcDatetime | None = None

    @model_validator(mode="after")
    def no_nulls(self):
        for name in self.model_fields_set & {"title", "priority", "status"}:
            if getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null")
        return self


class ReminderIn(BaseModel):
    task_id: UUID
    remind_at: UtcDatetime


class ReminderUpdate(BaseModel):
    remind_at: UtcDatetime