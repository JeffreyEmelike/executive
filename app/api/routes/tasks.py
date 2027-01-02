from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.common import Page, UtcDatetime, get_owned, iso, uid
from app.api.dependencies import current_user
from app.core.responses import success
from app.core.security import utcnow
from app.database.connection import get_db
from app.models import Task, User
from app.schemas.productivity import Priority, Status, TaskIn, TaskUpdate
from app.services.activity import record

router = APIRouter(prefix="/tasks", tags=["tasks"])


def data(t: Task) -> dict:
    return {"id": uid(t.public_id), "title": t.title, "description": t.description,
            "priority": t.priority, "status": t.status, "due_at": iso(t.due_at),
            "completed_at": iso(t.completed_at), "created_at": iso(t.created_at)}


@router.post("", status_code=201)
def create(body: TaskIn, user: User = Depends(current_user),
           db: Session = Depends(get_db)):
    task = Task(user_id=user.id, **body.model_dump())
    db.add(task)
    db.flush()
    record(db, user.id, "task.created", {"task_id": uid(task.public_id)})
    db.commit()
    return success(data(task), "Task created")


@router.get("")
def index(status: Status | None = None, priority: Priority | None = None,
          due_before: UtcDatetime | None = None, page: Page = Depends(),
          user: User = Depends(current_user), db: Session = Depends(get_db)):
    query = select(Task).where(Task.user_id == user.id)
    if status:
        query = query.where(Task.status == status)
    if priority:
        query = query.where(Task.priority == priority)
    if due_before:
        query = query.where(Task.due_at < due_before)
    return success(page.run(db, query, Task, data))


@router.get("/{task_id}")
def show(task_id: UUID, user: User = Depends(current_user),
         db: Session = Depends(get_db)):
    return success(data(get_owned(db, Task, user, task_id)))


@router.patch("/{task_id}")
def update(task_id: UUID, body: TaskUpdate, user: User = Depends(current_user),
           db: Session = Depends(get_db)):
    task = get_owned(db, Task, user, task_id)
    changes = body.model_dump(exclude_unset=True)
    if "status" in changes and changes["status"] != task.status:
        task.completed_at = utcnow() if changes["status"] == "completed" else None
    for name, value in changes.items():
        setattr(task, name, value)
    record(db, user.id, "task.updated",
           {"task_id": uid(task.public_id), "fields": list(changes)})
    db.commit()
    return success(data(task))


@router.delete("/{task_id}")
def delete(task_id: UUID, user: User = Depends(current_user),
           db: Session = Depends(get_db)):
    task = get_owned(db, Task, user, task_id)
    record(db, user.id, "task.deleted", {"task_id": uid(task.public_id)})
    db.delete(task)
    db.commit()
    return success(message="Task deleted")