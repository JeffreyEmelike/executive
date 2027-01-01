import logging

from fastapi import APIRouter, Depends
from redis import Redis
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.responses import failure, success
from app.database.connection import get_db

router = APIRouter(tags=["health"])
redis_client = Redis.from_url(
    get_settings().redis_url, socket_connect_timeout=2, socket_timeout=2)


def is_up(check) -> bool:
    try:
        check()
        return True
    except Exception:
        logging.getLogger(__name__).exception("Health check failed")
        return False


@router.get("/health")
def health(db: Session = Depends(get_db)):
    checks = {
        "database": is_up(lambda: db.execute(text("SELECT 1"))),
        "redis": is_up(redis_client.ping),
    }
    if all(checks.values()):
        return success(checks)
    down = [{"field": name, "issue": "unavailable"} for name, ok in checks.items() if not ok]
    return failure(503, "SERVICE_UNAVAILABLE", "A dependency is unavailable", down)