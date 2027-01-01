import logging
from time import perf_counter
from uuid import uuid4

from fastapi import Request

from app.core.logging import request_id_var
from app.core.responses import failure

logger = logging.getLogger("app.request")


async def request_context(request: Request, call_next):
    request_id = str(uuid4())
    token = request_id_var.set(request_id)
    start = perf_counter()
    try:
        try:
            response = await call_next(request)
        except Exception:
            logger.exception("Unhandled error")
            response = failure(500, "INTERNAL_ERROR", "Something went wrong")
        response.headers["X-Request-ID"] = request_id
        logger.info("%s %s %s %.1fms", request.method, request.url.path,
                    response.status_code, (perf_counter() - start) * 1000)
        return response
    finally:
        request_id_var.reset(token)