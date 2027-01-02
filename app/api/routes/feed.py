from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.api.common import Page, UtcDatetime, get_owned, iso, uid
from app.api.dependencies import current_user
from app.core.responses import success
from app.database.connection import get_db
from app.models import ActivityLog, Notification, User, AgentExecution

router = APIRouter(tags=["feed"])


def notification_data(n: Notification) -> dict:
    return {"id": uid(n.public_id), "title": n.title, "message": n.message,
            "is_read": n.is_read, "created_at": iso(n.created_at)}


def activity_data(a: ActivityLog) -> dict:
    return {"id": uid(a.public_id), "actor": a.actor, "action": a.action,
            "details": a.details, "created_at": iso(a.created_at)}


@router.get("/notifications")
def notifications(is_read: bool | None = None, page: Page = Depends(),
                  user: User = Depends(current_user), db: Session = Depends(get_db)):
    query = select(Notification).where(Notification.user_id == user.id)
    if is_read is not None:
        query = query.where(Notification.is_read == is_read)
    return success(page.run(db, query, Notification, notification_data))


@router.patch("/notifications/{notification_id}/read")
def mark_read(notification_id: UUID, user: User = Depends(current_user),
              db: Session = Depends(get_db)):
    row = get_owned(db, Notification, user, notification_id)
    row.is_read = True
    db.commit()
    return success(notification_data(row))


@router.post("/notifications/read-all")
def mark_all_read(user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.execute(update(Notification).where(Notification.user_id == user.id)
               .values(is_read=True))
    db.commit()
    return success(message="All notifications marked as read")


@router.get("/activity")
def activity(start: UtcDatetime | None = Query(None, alias="from"),
             end: UtcDatetime | None = Query(None, alias="to"), page: Page = Depends(),
             user: User = Depends(current_user), db: Session = Depends(get_db),
             execution_id: UUID | None = None):
    query = select(ActivityLog).where(ActivityLog.user_id == user.id)
    if start:
        query = query.where(ActivityLog.created_at >= start)
    if end:
        query = query.where(ActivityLog.created_at <= end)
    if execution_id:
        parent = get_owned(db, AgentExecution, user, execution_id)
        query = query.where(ActivityLog.execution_id == parent.id)
    return success(page.run(db, query, ActivityLog, activity_data))