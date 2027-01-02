import json
from datetime import timedelta
from time import monotonic
from uuid import UUID

from fastapi import APIRouter, Depends, Header, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field
from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.agent.events import channel
from app.api.common import Page, get_owned, iso, uid
from app.api.dependencies import current_user
from app.core.config import get_settings
from app.core.exceptions import AppError
from app.core.rate_limit import rate_limit, redis_client
from app.core.responses import success
from app.core.security import hash_token, new_token, utcnow
from app.database.connection import SessionLocal, get_db
from app.models import AgentExecution, Conversation, Message, User
from app.services.activity import record
from app.workers.celery_app import run_execution

router = APIRouter(prefix="/agent", tags=["agent"])
ACTIVE = ("pending", "planning", "running")
STREAMING_DONE = ("completed", "partially_completed", "failed", "cancelled",
                  "awaiting_approval")


class ExecutionIn(BaseModel):
    conversation_id: UUID | None = None
    instruction: str = Field(min_length=1, max_length=8000)


def get_enqueue():
    return run_execution.delay


def data(db: Session, row: AgentExecution) -> dict:
    conversation = row.conversation_id and db.get(Conversation, row.conversation_id)
    result = db.scalar(select(Message.content).where(
        Message.execution_id == row.id, Message.role == "assistant"))
    return {
        "id": uid(row.public_id), "status": row.status,
        "conversation_id": uid(conversation.public_id) if conversation else None,
        "instruction": row.objective, "result": result,
        "error": {"code": row.error_code, "message": row.error_message}
        if row.error_code else None,
        "usage": {"input_tokens": row.input_tokens, "output_tokens": row.output_tokens},
        "created_at": iso(row.created_at), "completed_at": iso(row.completed_at)}


@router.post("/executions", status_code=202,
             dependencies=[Depends(rate_limit("execute", 20, 60))])
def create(body: ExecutionIn, idempotency_key: UUID = Header(),
           user: User = Depends(current_user), db: Session = Depends(get_db),
           enqueue=Depends(get_enqueue)):
    key = str(idempotency_key)
    db.commit()  # new transaction, so reads after the lock see the latest rows
    # Lock the user so that two requests cannot pass the checks together.
    db.execute(select(User.id).where(User.id == user.id).with_for_update())
    old = db.scalar(select(AgentExecution).where(
        AgentExecution.user_id == user.id, AgentExecution.request_key == key))
    if old:
        previous = data(db, old)
        if old.objective != body.instruction or (
                body.conversation_id
                and previous["conversation_id"] != str(body.conversation_id)):
            raise AppError("CONFLICT", "That key was used for another request", 409)
        return success(previous, "Execution already accepted")
    if body.conversation_id:
        conversation = get_owned(db, Conversation, user, body.conversation_id)
        busy = db.scalar(select(AgentExecution.id).where(
            AgentExecution.conversation_id == conversation.id,
            AgentExecution.status.in_(ACTIVE),
            AgentExecution.created_at > utcnow() - timedelta(minutes=10)).limit(1))
        if busy:
            raise AppError("CONFLICT", "Wait for the current reply to finish", 409)
    else:
        conversation = Conversation(user_id=user.id, title=body.instruction[:60])
        db.add(conversation)
        db.flush()
    row = AgentExecution(user_id=user.id, conversation_id=conversation.id,
                         request_key=key, objective=body.instruction)
    db.add(row)
    db.flush()
    db.add(Message(user_id=user.id, conversation_id=conversation.id,
                   execution_id=row.id, role="user", content=body.instruction))
    record(db, user.id, "execution.created", execution_id=row.id)
    db.commit()
    try:
        enqueue(uid(row.public_id))
    except Exception:
        row.status, row.error_code = "failed", "QUEUE_UNAVAILABLE"
        row.error_message = "The request could not be queued"
        db.commit()
    return success(data(db, row), "Execution accepted")


@router.get("/executions")
def index(status: str | None = None, conversation_id: UUID | None = None,
          page: Page = Depends(), user: User = Depends(current_user),
          db: Session = Depends(get_db)):
    query = select(AgentExecution).where(AgentExecution.user_id == user.id)
    if status:
        query = query.where(AgentExecution.status == status)
    if conversation_id:
        parent = get_owned(db, Conversation, user, conversation_id)
        query = query.where(AgentExecution.conversation_id == parent.id)
    return success(page.run(db, query, AgentExecution, lambda r: data(db, r)))


@router.get("/executions/{execution_id}")
def show(execution_id: UUID, user: User = Depends(current_user),
         db: Session = Depends(get_db)):
    return success(data(db, get_owned(db, AgentExecution, user, execution_id)))


@router.post("/executions/{execution_id}/stream-ticket")
def ticket(execution_id: UUID, user: User = Depends(current_user),
           db: Session = Depends(get_db)):
    get_owned(db, AgentExecution, user, execution_id)
    token = new_token()
    redis_client.setex(f"ticket:{hash_token(token)}", 30, str(execution_id))
    return success({"ticket": token, "expires_in": 30})


def current_status(execution_id: UUID) -> str:
    with SessionLocal() as db:
        return db.scalar(select(AgentExecution.status).where(
            AgentExecution.public_id == execution_id.bytes))


@router.websocket("/executions/{execution_id}/stream")
async def stream(websocket: WebSocket, execution_id: UUID, ticket: str = ""):
    redis = Redis.from_url(get_settings().redis_url, decode_responses=True)
    try:
        owner_of = await redis.getdel(f"ticket:{hash_token(ticket)}")
        origin = websocket.headers.get("origin")
        if owner_of != str(execution_id) or (
                origin and origin != get_settings().frontend_origin):
            await websocket.close(code=1008)
            return
        await websocket.accept()
        async with redis.pubsub() as pubsub:
            await pubsub.subscribe(channel(str(execution_id)))
            # Subscribe first, then read, so that no final event is missed.
            status = await run_in_threadpool(current_status, execution_id)
            await websocket.send_json(
                {"event": "execution.status", "sequence": 0, "data": {"status": status}})
            deadline = monotonic() + 240
            while status not in STREAMING_DONE and monotonic() < deadline:
                message = await pubsub.get_message(
                    ignore_subscribe_messages=True, timeout=1.0)
                if message:
                    event = json.loads(message["data"])
                    await websocket.send_json(event)
                    if event["event"] == "execution.status":
                        status = event["data"]["status"]
        await websocket.close()
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        await redis.aclose()