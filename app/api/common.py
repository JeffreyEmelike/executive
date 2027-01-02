import base64
import hashlib
from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from cryptography.fernet import Fernet, InvalidToken
from fastapi import Query
from pydantic import AfterValidator, AwareDatetime
from sqlalchemy import select

from app.core.config import get_settings
from app.core.exceptions import AppError

# Accepts only times with a zone and stores them as UTC.
UtcDatetime = Annotated[
    AwareDatetime, AfterValidator(lambda v: v.astimezone(UTC).replace(tzinfo=None))]


def iso(value: datetime | None) -> str | None:
    return value.isoformat() + "Z" if value else None


def uid(value: bytes) -> str:
    return str(UUID(bytes=value))


def get_owned(db, model, user, public_id: UUID):
    row = db.scalar(select(model).where(
        model.public_id == public_id.bytes, model.user_id == user.id))
    if not row:
        raise AppError("NOT_FOUND", "Not found", 404)
    return row


def cipher() -> Fernet:
    key = hashlib.sha256(b"cursor:" + get_settings().jwt_secret.encode()).digest()
    return Fernet(base64.urlsafe_b64encode(key))


class Page:
    def __init__(self, limit: int = Query(20, ge=1, le=100), cursor: str | None = None):
        self.limit, self.cursor = limit, cursor

    def run(self, db, statement, model, serialize) -> dict:
        """Newest first. The statement must already be filtered by user."""
        if self.cursor:
            try:
                last = int(cipher().decrypt(self.cursor.encode()))
            except (InvalidToken, ValueError):
                raise AppError("VALIDATION_ERROR", "Invalid cursor", 422)
            statement = statement.where(model.id < last)
        rows = db.scalars(
            statement.order_by(model.id.desc()).limit(self.limit + 1)).all()
        cursor = None
        if len(rows) > self.limit:
            cursor = cipher().encrypt(str(rows[self.limit - 1].id).encode()).decode()
        return {"items": [serialize(r) for r in rows[:self.limit]], "next_cursor": cursor}