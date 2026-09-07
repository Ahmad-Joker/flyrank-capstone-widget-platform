from fastapi import HTTPException, status

from app.core.config import get_settings
from app.repositories.widget_repository import WidgetRepository
from app.schemas.widget import WidgetCreate, WidgetUpdate


class WidgetService:
    def __init__(self, repo: WidgetRepository | None = None) -> None:
        self.repo = repo or WidgetRepository()

    def create(self, tenant_id: str, data: WidgetCreate) -> dict:
        widget = self.repo.create(tenant_id, data)
        widget["embed_snippet"] = self.embed_snippet(widget["public_id"])
        return widget

    def list(self, tenant_id: str) -> list[dict]:
        return self.repo.list_for_tenant(tenant_id)

    def get(self, tenant_id: str, widget_id: int) -> dict:
        widget = self.repo.get_for_tenant(tenant_id, widget_id)
        if not widget:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Widget not found")
        return widget

    def update(self, tenant_id: str, widget_id: int, data: WidgetUpdate) -> dict:
        widget = self.repo.update_for_tenant(tenant_id, widget_id, data)
        if not widget:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Widget not found")
        return widget

    def delete(self, tenant_id: str, widget_id: int) -> None:
        if not self.repo.delete_for_tenant(tenant_id, widget_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Widget not found")

    def embed_snippet(self, public_id: str) -> str:
        return f'<script src="{get_settings().api_base_url}/widget.v1.js?id={public_id}"></script>'

