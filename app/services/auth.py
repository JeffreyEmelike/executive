from datetime import timedelta
from uuid import UUID, uuid4

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import AppError
from app.core.security import (DUMMY_HASH, create_access_token, hash_token, hasher,
                               new_token, utcnow, verify_password)
from app.models import AuthSession, PasswordResetToken, User, UserSettings


def unauthenticated() -> AppError:
    return AppError("UNAUTHENTICATED", "Sign in again", 401)


def find_user(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == email.lower()))


def register(db: Session, email: str, password: str, full_name: str) -> User:
    user = User(email=email.lower(), password_hash=hasher.hash(password),
                full_name=full_name)
    try:
        db.add(user)
        db.flush()
        db.add(UserSettings(user_id=user.id))
        db.commit()
    except IntegrityError:
        db.rollback()
        raise AppError("CONFLICT", "That email is already registered", 409)
    return user


def issue_tokens(db: Session, user: User, family_id: str) -> tuple[str, str]:
    refresh = new_token()
    days = get_settings().refresh_token_days
    db.add(AuthSession(user_id=user.id, family_id=family_id,
                       refresh_token_hash=hash_token(refresh),
                       expires_at=utcnow() + timedelta(days=days)))
    db.commit()
    return create_access_token(str(UUID(bytes=user.public_id)), family_id), refresh


def login(db: Session, email: str, password: str) -> tuple[str, str]:
    user = find_user(db, email)
    valid = verify_password(password, user.password_hash if user else DUMMY_HASH)
    if not (user and valid and user.is_active):
        raise AppError("UNAUTHENTICATED", "Incorrect email or password", 401)
    return issue_tokens(db, user, str(uuid4()))


def revoke(db: Session, *conditions) -> None:
    db.execute(update(AuthSession)
               .where(AuthSession.revoked_at.is_(None), *conditions)
               .values(revoked_at=utcnow()))


def find_session(db: Session, token: str) -> AuthSession | None:
    return db.scalar(select(AuthSession)
                     .where(AuthSession.refresh_token_hash == hash_token(token))
                     .with_for_update())


def refresh(db: Session, token: str) -> tuple[str, str]:
    session = find_session(db, token)
    if not session:
        raise unauthenticated()
    if session.revoked_at:  # an old token was reused: end the whole session
        revoke(db, AuthSession.family_id == session.family_id)
        db.commit()
        raise unauthenticated()
    user = db.get(User, session.user_id)
    if session.expires_at <= utcnow() or not user.is_active:
        raise unauthenticated()
    session.revoked_at = utcnow()
    return issue_tokens(db, user, session.family_id)


def logout(db: Session, token: str) -> None:
    session = find_session(db, token)
    if session:
        revoke(db, AuthSession.family_id == session.family_id)
        db.commit()


def create_reset(db: Session, email: str) -> str | None:
    user = find_user(db, email)
    if not user or not user.is_active:
        return None
    token = new_token()
    minutes = get_settings().reset_token_minutes
    db.add(PasswordResetToken(user_id=user.id, token_hash=hash_token(token),
                              expires_at=utcnow() + timedelta(minutes=minutes)))
    db.commit()
    return token


def reset_password(db: Session, token: str, password: str) -> None:
    row = db.scalar(select(PasswordResetToken)
                    .where(PasswordResetToken.token_hash == hash_token(token))
                    .with_for_update())
    if not row or row.used_at or row.expires_at <= utcnow():
        raise AppError("BAD_REQUEST", "This reset link is invalid or has expired")
    db.get(User, row.user_id).password_hash = hasher.hash(password)
    db.execute(update(PasswordResetToken)
               .where(PasswordResetToken.user_id == row.user_id,
                      PasswordResetToken.used_at.is_(None))
               .values(used_at=utcnow()))
    revoke(db, AuthSession.user_id == row.user_id)
    db.commit()