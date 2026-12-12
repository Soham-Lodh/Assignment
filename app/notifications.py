from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.models import Notification


def capture_notification(db: Session, run_id: str | None, template: str, subject: str, body: str) -> str:
    settings = get_settings()
    dedupe = f"{run_id or 'portfolio'}:{template}:{settings.demo_recipient}"
    existing = db.scalar(select(Notification).where(Notification.dedupe_key == dedupe))
    if existing:
        return existing.id
    status = "CAPTURED" if settings.email_mode != "resend" else "PENDING"
    item = Notification(run_id=run_id, recipient=settings.demo_recipient, template=template, subject=subject, body=body, status=status, dedupe_key=dedupe)
    db.add(item)
    db.commit()
    return item.id
