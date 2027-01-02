from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import health, auth, users, conversations, feed, reminders, tasks, agent
from app.core.config import get_settings
from app.core.exceptions import register_error_handlers
from app.core.logging import setup_logging
from app.core.middleware import request_context

settings = get_settings()
setup_logging(settings.log_level)

app = FastAPI(title="Executive API", version="0.1.0")
register_error_handlers(app)
app.middleware("http")(request_context)
# Added last so that it wraps everything, including error responses.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["Authorization", "Content-Type", "Idempotency-Key"],
    expose_headers=["X-Request-ID"],
)
for module in (tasks, conversations, reminders, feed):
    app.include_router(module.router, prefix="/api/v1")
app.include_router(health.router, prefix="/api/v1")
app.include_router(auth.router, prefix="/api/v1")
app.include_router(users.router, prefix="/api/v1")
app.include_router(agent.router, prefix="/api/v1")