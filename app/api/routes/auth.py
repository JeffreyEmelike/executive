from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Cookie, Depends, Response
from sqlalchemy.orm import Session

from app.api.dependencies import check_origin
from app.core.config import get_settings
from app.core.rate_limit import rate_limit
from app.core.responses import success
from app.database.connection import get_db
from app.schemas.auth import ForgotIn, LoginIn, RegisterIn, ResetIn
from app.services import auth
from app.services.email import EmailSender, get_email_sender

router = APIRouter(prefix="/auth", tags=["auth"])
COOKIE_PATH = "/api/v1/auth"


def limited(name: str, limit: int = 10):
    return [Depends(rate_limit(name, limit, 300))]


def token_response(response: Response, tokens: tuple[str, str]) -> dict:
    access, refresh = tokens
    settings = get_settings()
    response.set_cookie(
        "refresh_token", refresh, path=COOKIE_PATH, httponly=True,
        secure=settings.cookie_secure, samesite="lax",
        max_age=settings.refresh_token_days * 86400)
    return success({"access_token": access, "token_type": "bearer",
                    "expires_in": settings.access_token_minutes * 60})


@router.post("/register", status_code=201, dependencies=limited("register"))
def register(body: RegisterIn, db: Session = Depends(get_db)):
    user = auth.register(db, body.email, body.password, body.full_name)
    return success({"id": str(UUID(bytes=user.public_id)), "email": user.email},
                   "Account created")


@router.post("/login", dependencies=limited("login"))
def login(body: LoginIn, response: Response, db: Session = Depends(get_db)):
    return token_response(response, auth.login(db, body.email, body.password))


@router.post("/refresh", dependencies=[Depends(check_origin)])
def refresh(response: Response, db: Session = Depends(get_db),
            refresh_token: str | None = Cookie(default=None)):
    if not refresh_token:
        raise auth.unauthenticated()
    return token_response(response, auth.refresh(db, refresh_token))


@router.post("/logout", dependencies=[Depends(check_origin)])
def logout(response: Response, db: Session = Depends(get_db),
           refresh_token: str | None = Cookie(default=None)):
    if refresh_token:
        auth.logout(db, refresh_token)
    response.delete_cookie("refresh_token", path=COOKIE_PATH)
    return success(message="Signed out")


@router.post("/password/forgot", status_code=202, dependencies=limited("forgot", 5))
def forgot(body: ForgotIn, tasks: BackgroundTasks, db: Session = Depends(get_db),
           sender: EmailSender = Depends(get_email_sender)):
    token = auth.create_reset(db, body.email)
    if token:
        link = f"{get_settings().frontend_origin}/reset-password#token={token}"
        tasks.add_task(sender.send, body.email, "Reset your password", link)
    return success(message="If that account exists, a reset link has been sent")


@router.post("/password/reset", dependencies=limited("reset"))
def reset(body: ResetIn, db: Session = Depends(get_db)):
    auth.reset_password(db, body.token, body.password)
    return success(message="Password updated")