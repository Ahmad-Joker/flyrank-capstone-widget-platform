from fastapi import APIRouter, Depends

from app.core.security import AuthenticatedUser, get_current_user
from app.repositories.submission_repository import SubmissionRepository
from app.services.widget_service import WidgetService


router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/submissions")
def list_submissions(user: AuthenticatedUser = Depends(get_current_user)) -> list[dict]:
    return SubmissionRepository().list_for_tenant(user.tenant_id)


@router.get("/widgets/{widget_id}/submissions")
def list_widget_submissions(widget_id: int, user: AuthenticatedUser = Depends(get_current_user)) -> list[dict]:
    WidgetService().get(user.tenant_id, widget_id)
    return SubmissionRepository().list_for_widget_tenant(user.tenant_id, widget_id)


@router.get("/stats")
def stats(user: AuthenticatedUser = Depends(get_current_user)) -> dict:
    return SubmissionRepository().stats_for_tenant(user.tenant_id)


@router.get("/widgets/{widget_id}/stats")
def widget_stats(widget_id: int, user: AuthenticatedUser = Depends(get_current_user)) -> dict:
    WidgetService().get(user.tenant_id, widget_id)
    return SubmissionRepository().stats_for_tenant(user.tenant_id, widget_id)

