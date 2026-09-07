from fastapi import BackgroundTasks, HTTPException, status
import logging

from app.repositories.submission_repository import SubmissionRepository
from app.repositories.widget_repository import WidgetRepository
from app.schemas.submission import PublicSubmission
from app.services.geo_service import GeoService
from app.services.notification_service import NotificationService
from app.services.rate_limit_service import rate_limiter
from app.services.spam_service import SpamService


logger = logging.getLogger(__name__)


class SubmissionService:
    def __init__(
        self,
        widget_repo: WidgetRepository | None = None,
        submission_repo: SubmissionRepository | None = None,
        geo_service: GeoService | None = None,
        spam_service: SpamService | None = None,
        notification_service: NotificationService | None = None,
    ) -> None:
        self.widget_repo = widget_repo or WidgetRepository()
        self.submission_repo = submission_repo or SubmissionRepository()
        self.geo_service = geo_service or GeoService()
        self.spam_service = spam_service or SpamService()
        self.notification_service = notification_service or NotificationService()

    def submit(
        self,
        public_id: str,
        submission: PublicSubmission,
        ip_address: str | None,
        user_agent: str | None,
        idempotency_key: str | None,
        background_tasks: BackgroundTasks,
    ) -> dict:
        widget = self.widget_repo.get_by_public_id(public_id)
        if not widget:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Widget not found")
        rate_limiter.check(f"ip:{ip_address or 'unknown'}")
        rate_limiter.check(f"widget:{public_id}")
        self._validate_against_widget(widget, submission.payload)
        if self.spam_service.is_spam(submission.payload):
            return {"ok": True, "stored": False, "reason": "spam_dropped"}
        geo = self.geo_service.enrich(ip_address)
        row, created = self.submission_repo.create(
            widget_id=widget["id"],
            tenant_id=widget["tenant_id"],
            payload=submission.payload,
            ip_address=ip_address,
            country=geo.country,
            city=geo.city,
            user_agent=user_agent,
            idempotency_key=idempotency_key,
        )
        if created:
            background_tasks.add_task(self._safe_notify, row)
        return {"ok": True, "stored": True, "submission_id": row["id"], "idempotent_replay": not created}

    def _safe_notify(self, row: dict) -> None:
        try:
            self.notification_service.notify_new_lead(row)
        except Exception:
            logger.exception("Background notification failed after submission was stored")

    def _validate_against_widget(self, widget: dict, payload: dict) -> None:
        allowed = {field["name"]: field for field in widget["fields"]}
        allowed[SpamService.honeypot_field] = {"required": False, "type": "text"}
        extras = set(payload) - set(allowed)
        if extras:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unexpected fields: {sorted(extras)}")
        missing = [name for name, field in allowed.items() if field.get("required") and name not in payload]
        if missing:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Missing required fields: {missing}")
