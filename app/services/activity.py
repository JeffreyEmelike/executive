from app.models import ActivityLog, Notification


def record(db, user_id: int, action: str, details: dict | None = None,
           actor: str = "user") -> None:
    db.add(ActivityLog(user_id=user_id, action=action, details=details, actor=actor))


def notify(db, user_id: int, title: str, message: str,
           dedupe_key: str | None = None) -> None:
    db.add(Notification(user_id=user_id, title=title, message=message,
                        dedupe_key=dedupe_key))