import json

from app.db.connection import get_connection
from app.schemas.widget import WidgetCreate, WidgetUpdate


class WidgetRepository:
    def create(self, tenant_id: str, data: WidgetCreate) -> dict:
        with get_connection() as conn:
            row = conn.execute(
                """
                INSERT INTO widgets (tenant_id, type, title, description, button_text, fields, display_options)
                VALUES (%s, %s, %s, %s, %s, %s::jsonb, %s::jsonb)
                RETURNING *
                """,
                (
                    tenant_id,
                    data.type,
                    data.title,
                    data.description,
                    data.button_text,
                    json.dumps([field.model_dump() for field in data.fields]),
                    json.dumps(data.display_options),
                ),
            ).fetchone()
            return dict(row)

    def list_for_tenant(self, tenant_id: str) -> list[dict]:
        with get_connection() as conn:
            return [dict(row) for row in conn.execute("SELECT * FROM widgets WHERE tenant_id = %s ORDER BY id", (tenant_id,))]

    def get_for_tenant(self, tenant_id: str, widget_id: int) -> dict | None:
        with get_connection() as conn:
            row = conn.execute("SELECT * FROM widgets WHERE tenant_id = %s AND id = %s", (tenant_id, widget_id)).fetchone()
            return dict(row) if row else None

    def get_by_public_id(self, public_id: str) -> dict | None:
        with get_connection() as conn:
            row = conn.execute("SELECT * FROM widgets WHERE public_id = %s", (public_id,)).fetchone()
            return dict(row) if row else None

    def update_for_tenant(self, tenant_id: str, widget_id: int, data: WidgetUpdate) -> dict | None:
        with get_connection() as conn:
            row = conn.execute(
                """
                UPDATE widgets
                SET type=%s, title=%s, description=%s, button_text=%s, fields=%s::jsonb,
                    display_options=%s::jsonb, updated_at=now()
                WHERE tenant_id=%s AND id=%s
                RETURNING *
                """,
                (
                    data.type,
                    data.title,
                    data.description,
                    data.button_text,
                    json.dumps([field.model_dump() for field in data.fields]),
                    json.dumps(data.display_options),
                    tenant_id,
                    widget_id,
                ),
            ).fetchone()
            return dict(row) if row else None

    def delete_for_tenant(self, tenant_id: str, widget_id: int) -> bool:
        with get_connection() as conn:
            result = conn.execute("DELETE FROM widgets WHERE tenant_id = %s AND id = %s", (tenant_id, widget_id))
            return result.rowcount == 1

