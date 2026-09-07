import logging

from app.core.config import get_settings


logger = logging.getLogger(__name__)


class NotificationService:
    def notify_new_lead(self, submission: dict) -> None:
        last_error: Exception | None = None
        for attempt in range(get_settings().notification_retries + 1):
            try:
                print(f"New lead received: submission_id={submission['id']} widget_id={submission['widget_id']}")
                return
            except Exception as exc:
                last_error = exc
                logger.warning("Notification attempt %s failed", attempt + 1, exc_info=exc)
        logger.error("Notification failed after retries", exc_info=last_error)

