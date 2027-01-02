from datetime import datetime

from sqlalchemy import MetaData, text
from sqlalchemy.dialects.mysql import BIGINT, DATETIME, BINARY
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from uuid import uuid4

NOW = text("CURRENT_TIMESTAMP(6)")


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention={
        "ix": "ix_%(table_name)s_%(column_0_N_name)s",
        "uq": "uq_%(table_name)s_%(column_0_N_name)s",
        "ck": "ck_%(table_name)s_%(constraint_name)s",
        "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
        "pk": "pk_%(table_name)s",
    })


class IdMixin:
    id: Mapped[int] = mapped_column(BIGINT(unsigned=True), primary_key=True)


class CreatedAtMixin:
    created_at: Mapped[datetime] = mapped_column(DATETIME(fsp=6), server_default=NOW)


class UpdatedAtMixin:
    updated_at: Mapped[datetime] = mapped_column(
        DATETIME(fsp=6), server_default=NOW, onupdate=NOW)

class PublicIdMixin:
    public_id: Mapped[bytes] = mapped_column(
        BINARY(16), unique=True, default=lambda: uuid4().bytes)