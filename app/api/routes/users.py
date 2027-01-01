from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import current_user
from app.core.responses import success
from app.database.connection import get_db
from app.models import User, UserSettings
from app.schemas.auth import SettingsUpdate, UserUpdate

router = APIRouter(prefix="/users/me", tags=["users"])
FIELDS = ("timezone", "notification_prefs", "proactive_enabled", "briefing_time")


def profile(user: User) -> dict:
    return {"id": str(UUID(bytes=user.public_id)), "email": user.email,
            "full_name": user.full_name}


def settings_for(db: Session, user: User) -> UserSettings:
    return db.scalars(select(UserSettings).where(UserSettings.user_id == user.id)).one()


def settings_data(row: UserSettings) -> dict:
    return {name: getattr(row, name) for name in FIELDS}


@router.get("")
def get_me(user: User = Depends(current_user)):
    return success(profile(user))


@router.patch("")
def update_me(body: UserUpdate, user: User = Depends(current_user),
              db: Session = Depends(get_db)):
    user.full_name = body.full_name
    db.commit()
    return success(profile(user))


@router.get("/settings")
def get_my_settings(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return success(settings_data(settings_for(db, user)))


@router.patch("/settings")
def update_my_settings(body: SettingsUpdate, user: User = Depends(current_user),
                       db: Session = Depends(get_db)):
    row = settings_for(db, user)
    for name, value in body.model_dump(exclude_unset=True).items():
        setattr(row, name, value)
    db.commit()
    return success(settings_data(row))