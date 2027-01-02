from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.api.common import Page, get_owned, iso, uid
from app.api.dependencies import current_user
from app.core.responses import success
from app.core.exceptions import AppError
from app.database.connection import get_db
from app.models import Conversation, Message, User, AgentExecution
from app.schemas.productivity import ConversationIn
from app.services.activity import record

router = APIRouter(prefix="/conversations", tags=["conversations"])


def data(c: Conversation) -> dict:
    return {"id": uid(c.public_id), "title": c.title, "created_at": iso(c.created_at)}


def message_data(m: Message) -> dict:
    return {"id": uid(m.public_id), "role": m.role, "content": m.content,
            "created_at": iso(m.created_at)}


@router.post("", status_code=201)
def create(body: ConversationIn, user: User = Depends(current_user),
           db: Session = Depends(get_db)):
    row = Conversation(user_id=user.id, title=body.title)
    db.add(row)
    db.commit()
    return success(data(row))


@router.get("")
def index(page: Page = Depends(), user: User = Depends(current_user),
          db: Session = Depends(get_db)):
    query = select(Conversation).where(Conversation.user_id == user.id)
    return success(page.run(db, query, Conversation, data))


@router.get("/{conversation_id}")
def show(conversation_id: UUID, user: User = Depends(current_user),
         db: Session = Depends(get_db)):
    return success(data(get_owned(db, Conversation, user, conversation_id)))


@router.patch("/{conversation_id}")
def rename(conversation_id: UUID, body: ConversationIn,
           user: User = Depends(current_user), db: Session = Depends(get_db)):
    row = get_owned(db, Conversation, user, conversation_id)
    row.title = body.title
    db.commit()
    return success(data(row))


@router.delete("/{conversation_id}")
def delete(conversation_id: UUID, user: User = Depends(current_user),
           db: Session = Depends(get_db)):
    row = get_owned(db, Conversation, user, conversation_id)
    linked = AgentExecution.conversation_id == row.id
    if db.scalar(select(AgentExecution.id).where(
            linked, AgentExecution.status.in_(("pending", "running"))).limit(1)):
        raise AppError("CONFLICT", "Wait for the current reply to finish", 409)
    db.execute(update(AgentExecution).where(linked).values(conversation_id=None))
    record(db, user.id, "conversation.deleted", {"conversation_id": uid(row.public_id)})
    db.delete(row)
    db.commit()
    return success(message="Conversation deleted")


@router.get("/{conversation_id}/messages")
def messages(conversation_id: UUID, page: Page = Depends(),
             user: User = Depends(current_user), db: Session = Depends(get_db)):
    row = get_owned(db, Conversation, user, conversation_id)
    query = select(Message).where(Message.conversation_id == row.id,
                                  Message.user_id == user.id)
    return success(page.run(db, query, Message, message_data))