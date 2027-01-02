import json
import logging

from app.core.rate_limit import redis_client


def channel(execution_id: str) -> str:
    return f"execution:{execution_id}"


def publish(execution_id: str, event: str, data: dict) -> None:
    """Live updates are best effort. The database holds the truth."""
    try:
        key = channel(execution_id) + ":seq"
        sequence = redis_client.incr(key)
        redis_client.expire(key, 3600)
        redis_client.publish(channel(execution_id), json.dumps(
            {"event": event, "sequence": sequence, "data": data}))
    except Exception:
        logging.getLogger(__name__).exception("Could not publish event")