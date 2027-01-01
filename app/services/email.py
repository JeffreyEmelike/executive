import logging
from typing import Protocol

import httpx

from app.core.config import get_settings


class EmailSender(Protocol):
    def send(self, to: str, subject: str, text: str) -> None: ...


class ConsoleEmailSender:
    def send(self, to: str, subject: str, text: str) -> None:
        logging.getLogger(__name__).info("Email to %s: %s | %s", to, subject, text)


class ResendEmailSender:
    def send(self, to: str, subject: str, text: str) -> None:
        settings = get_settings()
        httpx.post(
            "https://api.resend.com/emails",
            headers={"Authorization": f"Bearer {settings.resend_api_key}"},
            json={"from": settings.email_from, "to": [to],
                  "subject": subject, "text": text},
            timeout=10,
        ).raise_for_status()


def get_email_sender() -> EmailSender:
    if get_settings().email_backend == "resend":
        return ResendEmailSender()
    return ConsoleEmailSender()