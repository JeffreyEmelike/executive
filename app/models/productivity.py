from datetime import datetime

from sqlalchemy import (JSON, CheckConstraint, ForeignKeyConstraint, Index, String, Text,
                        UniqueConstraint, false)
from sqlalchemy.dialects.mysql import BIGINT, DATETIME, MEDIUMTEXT
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import (Base, CreatedAtMixin, IdMixin, PublicIdMixin,
                               UpdatedAtMixin)
from app.models.user import user_fk

UBIGINT = BIGINT(unsigned=True)


class Conversation(IdMixin, PublicIdMixin, CreatedAtMixin, UpdatedAtMixin, Base):
    __tablename__ = "conversations"
    __table_args__ = (UniqueConstraint("id", "user_id"),)
    user_id: Mapped[int] = user_fk(index=True)
    title: Mapped[str] = mapped_column(String(200))


class Message(IdMixin, PublicIdMixin, CreatedAtMixin, Base):
    __tablename__ = "messages"
    __table_args__ = (
        ForeignKeyConstraint(["conversation_id", "user_id"],
                             ["conversations.id", "conversations.user_id"],
                             ondelete="CASCADE"),
        ForeignKeyConstraint(["execution_id", "user_id"],
                             ["agent_executions.id", "agent_executions.user_id"]),
        CheckConstraint("role IN ('user','assistant','tool')", name="role"),
    )
    user_id: Mapped[int] = user_fk()
    conversation_id: Mapped[int] = mapped_column(UBIGINT)
    role: Mapped[str] = mapped_column(String(20))
    content: Mapped[str] = mapped_column(MEDIUMTEXT)
    execution_id: Mapped[int | None] = mapped_column(UBIGINT)


class Task(IdMixin, PublicIdMixin, CreatedAtMixin, UpdatedAtMixin, Base):
    __tablename__ = "tasks"
    __table_args__ = (
        UniqueConstraint("id", "user_id"),
        CheckConstraint("priority IN ('low','medium','high')", name="priority"),
        CheckConstraint("status IN ('todo','in_progress','completed','cancelled')",
                        name="status"),
        Index("ix_tasks_user_status_due", "user_id", "status", "due_at"),
    )
    user_id: Mapped[int] = user_fk()
    title: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text)
    priority: Mapped[str] = mapped_column(String(10), default="medium")
    status: Mapped[str] = mapped_column(String(20), default="todo")
    due_at: Mapped[datetime | None] = mapped_column(DATETIME(fsp=6))
    completed_at: Mapped[datetime | None] = mapped_column(DATETIME(fsp=6))


class Reminder(IdMixin, PublicIdMixin, CreatedAtMixin, UpdatedAtMixin, Base):
    __tablename__ = "reminders"
    __table_args__ = (
        ForeignKeyConstraint(["task_id", "user_id"], ["tasks.id", "tasks.user_id"],
                             ondelete="CASCADE"),
        Index("ix_reminders_due", "sent_at", "remind_at"),
    )
    user_id: Mapped[int] = user_fk(index=True)
    task_id: Mapped[int | None] = mapped_column(UBIGINT)
    remind_at: Mapped[datetime] = mapped_column(DATETIME(fsp=6))
    sent_at: Mapped[datetime | None] = mapped_column(DATETIME(fsp=6))


class Notification(IdMixin, PublicIdMixin, CreatedAtMixin, UpdatedAtMixin, Base):
    __tablename__ = "notifications"
    __table_args__ = (UniqueConstraint("user_id", "dedupe_key"),)
    user_id: Mapped[int] = user_fk()
    title: Mapped[str] = mapped_column(String(200))
    message: Mapped[str] = mapped_column(Text)
    is_read: Mapped[bool] = mapped_column(default=False, server_default=false())
    dedupe_key: Mapped[str | None] = mapped_column(String(150))


class ActivityLog(IdMixin, PublicIdMixin, CreatedAtMixin, Base):
    __tablename__ = "activity_logs"
    __table_args__ = (Index("ix_activity_user_created", "user_id", "created_at"),)
    user_id: Mapped[int] = user_fk()
    execution_id: Mapped[int | None] = mapped_column(UBIGINT, index=True)
    actor: Mapped[str] = mapped_column(String(20))
    action: Mapped[str] = mapped_column(String(80))
    details: Mapped[dict | None] = mapped_column(JSON)