from datetime import datetime

from sqlalchemy import (JSON, CheckConstraint, ForeignKeyConstraint, Index, String, Text,
                        UniqueConstraint)
from sqlalchemy.dialects.mysql import BIGINT, DATETIME, INTEGER
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import (Base, CreatedAtMixin, IdMixin, PublicIdMixin,
                               UpdatedAtMixin)
from app.models.user import user_fk

STATUSES = ("pending", "planning", "awaiting_approval", "running", "completed",
            "partially_completed", "failed", "cancelled")


def counter(type_=INTEGER):
    return mapped_column(type_(unsigned=True), default=0, server_default="0")


class AgentExecution(IdMixin, PublicIdMixin, CreatedAtMixin, UpdatedAtMixin, Base):
    __tablename__ = "agent_executions"
    __table_args__ = (
        UniqueConstraint("id", "user_id"),
        UniqueConstraint("user_id", "request_key"),
        ForeignKeyConstraint(["conversation_id", "user_id"],
                             ["conversations.id", "conversations.user_id"]),
        CheckConstraint(f"status IN {STATUSES}", name="status"),
        Index("ix_executions_status_updated", "status", "updated_at"),
    )
    user_id: Mapped[int] = user_fk()
    conversation_id: Mapped[int | None] = mapped_column(BIGINT(unsigned=True))
    trigger_type: Mapped[str] = mapped_column(String(20), default="user")
    request_key: Mapped[str | None] = mapped_column(String(100))
    objective: Mapped[str] = mapped_column(Text)
    plan: Mapped[dict | None] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(30), default="pending")
    step_count: Mapped[int] = counter()
    model_calls: Mapped[int] = counter()
    tool_calls: Mapped[int] = counter()
    input_tokens: Mapped[int] = counter(BIGINT)
    output_tokens: Mapped[int] = counter(BIGINT)
    lock_version: Mapped[int] = counter()
    started_at: Mapped[datetime | None] = mapped_column(DATETIME(fsp=6))
    completed_at: Mapped[datetime | None] = mapped_column(DATETIME(fsp=6))
    error_code: Mapped[str | None] = mapped_column(String(60))
    error_message: Mapped[str | None] = mapped_column(Text)