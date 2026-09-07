from fastapi import APIRouter, Depends, Response, status

from app.core.security import AuthenticatedUser, get_current_user
from app.schemas.widget import WidgetCreate, WidgetUpdate
from app.services.widget_service import WidgetService


router = APIRouter(prefix="/widgets", tags=["widgets"])


@router.post("", status_code=status.HTTP_201_CREATED)
def create_widget(data: WidgetCreate, user: AuthenticatedUser = Depends(get_current_user)) -> dict:
    return WidgetService().create(user.tenant_id, data)


@router.get("")
def list_widgets(user: AuthenticatedUser = Depends(get_current_user)) -> list[dict]:
    return WidgetService().list(user.tenant_id)


@router.get("/{widget_id}")
def get_widget(widget_id: int, user: AuthenticatedUser = Depends(get_current_user)) -> dict:
    return WidgetService().get(user.tenant_id, widget_id)


@router.put("/{widget_id}")
def update_widget(widget_id: int, data: WidgetUpdate, user: AuthenticatedUser = Depends(get_current_user)) -> dict:
    return WidgetService().update(user.tenant_id, widget_id, data)


@router.delete("/{widget_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_widget(widget_id: int, user: AuthenticatedUser = Depends(get_current_user)) -> Response:
    WidgetService().delete(user.tenant_id, widget_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{widget_id}/embed")
def embed_widget(widget_id: int, user: AuthenticatedUser = Depends(get_current_user)) -> dict:
    widget = WidgetService().get(user.tenant_id, widget_id)
    return {"embed_snippet": WidgetService().embed_snippet(widget["public_id"]), "public_id": widget["public_id"]}

