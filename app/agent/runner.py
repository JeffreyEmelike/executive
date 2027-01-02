import logging
import time
from uuid import UUID

from sqlalchemy import select, update

from app.agent.events import publish
from app.agent.providers import ProviderError, get_model_provider
from app.core.security import utcnow
from app.database.connection import SessionLocal
from app.models import AgentExecution, Message


def execute(execution_id: str, provider=None) -> None:
    match = AgentExecution.public_id == UUID(execution_id).bytes
    with SessionLocal() as db:
        claimed = db.execute(update(AgentExecution)
                             .where(match, AgentExecution.status == "pending")
                             .values(status="running", started_at=utcnow())).rowcount
        db.commit()
        if not claimed:
            return
        row = db.scalar(select(AgentExecution).where(match))
        publish(execution_id, "execution.status", {"status": "running"})
        try:
            reply(db, row, execution_id, provider or get_model_provider())
        except Exception as exc:
            db.rollback()
            known = isinstance(exc, ProviderError)
            if not known:
                logging.getLogger(__name__).exception("Execution failed")
            row.status = "failed"
            row.error_code = exc.code if known else "INTERNAL_ERROR"
            row.error_message = exc.message if known else "Something went wrong"
        row.completed_at = utcnow()
        db.commit()
        publish(execution_id, "execution.status", {"status": row.status})


def reply(db, row, execution_id, provider) -> None:
    recent = db.scalars(select(Message).where(
        Message.conversation_id == row.conversation_id,
        Message.user_id == row.user_id,
        Message.role.in_(["user", "assistant"]),
    ).order_by(Message.id.desc()).limit(20)).all()
    history = [{"role": m.role, "content": m.content} for m in reversed(recent)]
    sent = []

    def on_delta(text):
        sent.append(text)
        publish(execution_id, "message.delta", {"text": text})

    for attempt in range(1, 4):
        row.model_calls = attempt
        db.commit()
        try:
            result = provider.generate(history, on_delta)
            break
        except ProviderError as exc:
            if not exc.retryable or sent or attempt == 3:
                raise
            time.sleep(2 ** attempt)
    row.input_tokens, row.output_tokens = result.input_tokens, result.output_tokens
    if not result.text:
        raise ProviderError("MODEL_EMPTY", "The model returned no reply")
    db.add(Message(user_id=row.user_id, conversation_id=row.conversation_id,
                   execution_id=row.id, role="assistant", content=result.text))
    row.status = "completed" if result.complete else "partially_completed"
    db.commit()
    publish(execution_id, "message.completed", {"text": result.text})