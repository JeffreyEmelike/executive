from fastapi import Request
from redis import Redis

from app.core.config import get_settings
from app.core.exceptions import AppError

redis_client = Redis.from_url(get_settings().redis_url)


def rate_limit(name: str, limit: int, window: int):
    def check(request: Request) -> None:
        host = request.client.host if request.client else "unknown"
        key = f"rate:{name}:{host}"
        pipe = redis_client.pipeline()
        pipe.incr(key)
        pipe.expire(key, window, nx=True)
        count, _ = pipe.execute()
        if count > limit:
            raise AppError("RATE_LIMITED", "Too many attempts. Try again later.", 429,
                           {"Retry-After": str(redis_client.ttl(key))})
    return check