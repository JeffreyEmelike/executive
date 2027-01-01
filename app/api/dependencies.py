from uuid import UUID

import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import AppError
from app.core.security import decode_access_token, utcnow
from app.database.connection import get_db
from app.models import AuthSession, User
from app.services.auth import unauthenticated

bearer = HTTPBearer(auto_error=False)


def current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> User:
    if not credentials:
        raise unauthenticated()
    try:
        claims = decode_access_token(credentials.credentials)
        public_id = UUID(claims["sub"]).bytes
    except (jwt.InvalidTokenError, ValueError):
        raise unauthenticated()
    user = db.scalar(
        select(User).join(AuthSession, AuthSession.user_id == User.id).where(
            User.public_id == public_id, User.is_active,
            AuthSession.family_id == claims["sid"],
            AuthSession.revoked_at.is_(None),
            AuthSession.expires_at > utcnow()).limit(1))
    if not user:
        raise unauthenticated()
    return user


def check_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    own = f"{request.url.scheme}://{request.url.netloc}"  # Swagger UI
    if origin and origin not in {get_settings().frontend_origin, own}:
        raise AppError("PERMISSION_DENIED", "Origin not allowed", 403)