from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Header, HTTPException, Request, Response, status

from app.core.config import get_settings
from app.repositories.widget_repository import WidgetRepository
from app.schemas.submission import PublicSubmission
from app.services.submission_service import SubmissionService


router = APIRouter(tags=["public"])


@router.get("/public/widgets/{public_id}/config")
def public_config(public_id: str, response: Response) -> dict:
    widget = WidgetRepository().get_by_public_id(public_id)
    if not widget:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Widget not found")
    response.headers["Cache-Control"] = f"public, max-age={get_settings().widget_config_cache_seconds}"
    return {
        "public_id": widget["public_id"],
        "type": widget["type"],
        "title": widget["title"],
        "description": widget["description"],
        "button_text": widget["button_text"],
        "fields": widget["fields"],
        "display_options": widget["display_options"],
    }


@router.get("/widget.v1.js")
def widget_js(response: Response) -> Response:
    path = Path(__file__).resolve().parents[1] / "static" / "widget.v1.js"
    response = Response(path.read_text(encoding="utf-8"), media_type="application/javascript")
    response.headers["Cache-Control"] = f"public, max-age={get_settings().widget_js_cache_seconds}, immutable"
    return response


@router.post("/public/widgets/{public_id}/submissions")
def submit_public(
    public_id: str,
    submission: PublicSubmission,
    request: Request,
    background_tasks: BackgroundTasks,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    user_agent: str | None = Header(default=None, alias="User-Agent"),
) -> dict:
    ip_address = request.client.host if request.client else None
    return SubmissionService().submit(public_id, submission, ip_address, user_agent, idempotency_key, background_tasks)

