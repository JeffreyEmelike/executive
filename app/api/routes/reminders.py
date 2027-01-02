from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.common import Page, get_owned, iso, uid
from app.api.dependencies import current_user
from app.core.exceptions import AppError
from app.core.responses import success
from app.core.security import utcnow
from app.database.connection import get_db
from app.models import Reminder, Task, User
from app.schemas.productivity import ReminderIn, ReminderUpdate
from app.services.activity import record

router = APIRouter(prefix="/reminders", tags=["reminders"])


def require_future(value):
    if value <= utcnow():
        raise AppError("VALIDATION_ERROR", "Reminder time must be in the future", 422)


def serializer(db):
    def data(r: Reminder) -> dict:
        task = db.get(Task, r.task_id)
        return {"id": uid(r.public_id), "task_id": uid(task.public_id),
                "remind_at": iso(r.remind_at), "sent_at": iso(r.sent_at)}
    return data


@router.post("", status_code=201)
def create(body: ReminderIn, user: User = Depends(current_user),
           db: Session = Depends(get_db)):
    require_future(body.remind_at)
    task = get_owned(db, Task, user, body.task_id)
    row = Reminder(user_id=user.id, task_id=task.id, remind_at=body.remind_at)
    db.add(row)
    record(db, user.id, "reminder.created", {"task_id": uid(task.public_id)})
    db.commit()
    return success(serializer(db)(row))


@router.get("")
def index(page: Page = Depends(), user: User = Depends(current_user),
          db: Session = Depends(get_db)):
    query = select(Reminder).where(Reminder.user_id == user.id)
    return success(page.run(db, query, Reminder, serializer(db)))


@router.patch("/{reminder_id}")
def reschedule(reminder_id: UUID, body: ReminderUpdate,
               user: User = Depends(current_user), db: Session = Depends(get_db)):
    require_future(body.remind_at)
    row = get_owned(db, Reminder, user, reminder_id)
    row.remind_at, row.sent_at = body.remind_at, None
    db.commit()
    return success(serializer(db)(row))


@router.delete("/{reminder_id}")
def delete(reminder_id: UUID, user: User = Depends(current_user),
           db: Session = Depends(get_db)):
    row = get_owned(db, Reminder, user, reminder_id)
    record(db, user.id, "reminder.deleted", {"reminder_id": uid(row.public_id)})
    db.delete(row)
    db.commit()
    return success(message="Reminder deleted")