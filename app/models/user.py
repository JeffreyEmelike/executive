from datetime import datetime, time
from uuid import uuid4

from sqlalchemy import JSON, ForeignKey, String, Time, false, true
from sqlalchemy.dialects.mysql import BIGINT, BINARY, CHAR, DATETIME
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, CreatedAtMixin, IdMixin, UpdatedAtMixin


def user_fk(**kwargs):
    return mapped_column(BIGINT(unsigned=True),
                         ForeignKey("users.id", ondelete="RESTRICT"), **kwargs)


class User(IdMixin, CreatedAtMixin, UpdatedAtMixin, Base):
    __tablename__ = "users"
    public_id: Mapped[bytes] = mapped_column(
        BINARY(16), unique=True, default=lambda: uuid4().bytes)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    full_name: Mapped[str] = mapped_column(String(150))
    is_active: Mapped[bool] = mapped_column(default=True, server_default=true())


class UserSettings(IdMixin, CreatedAtMixin, UpdatedAtMixin, Base):
    __tablename__ = "user_settings"
    user_id: Mapped[int] = user_fk(unique=True)
    timezone: Mapped[str] = mapped_column(String(64), default="UTC")
    notification_prefs: Mapped[dict] = mapped_column(JSON, default=dict)
    proactive_enabled: Mapped[bool] = mapped_column(default=False, server_default=false())
    briefing_time: Mapped[time | None] = mapped_column(Time)


class AuthSession(IdMixin, CreatedAtMixin, UpdatedAtMixin, Base):
    __tablename__ = "auth_sessions"
    user_id: Mapped[int] = user_fk(index=True)
    refresh_token_hash: Mapped[str] = mapped_column(CHAR(64), unique=True)
    family_id: Mapped[str] = mapped_column(CHAR(36), index=True)
    expires_at: Mapped[datetime] = mapped_column(DATETIME(fsp=6))
    revoked_at: Mapped[datetime | None] = mapped_column(DATETIME(fsp=6))


class PasswordResetToken(IdMixin, CreatedAtMixin, Base):
    __tablename__ = "password_reset_tokens"
    user_id: Mapped[int] = user_fk(index=True)
    token_hash: Mapped[str] = mapped_column(CHAR(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DATETIME(fsp=6))
    used_at: Mapped[datetime | None] = mapped_column(DATETIME(fsp=6))