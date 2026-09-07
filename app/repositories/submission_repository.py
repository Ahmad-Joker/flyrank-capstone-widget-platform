import json

from psycopg.errors import UniqueViolation

from app.db.connection import get_connection


class SubmissionRepository:
    def create(
        self,
        *,
        widget_id: int,
        tenant_id: str,
        payload: dict,
        ip_address: str | None,
        country: str | None,
        city: str | None,
        user_agent: str | None,
        idempotency_key: str | None,
    ) -> tuple[dict, bool]:
        with get_connection() as conn:
            try:
                row = conn.execute(
                    """
                    INSERT INTO submissions
                    (widget_id, tenant_id, payload, ip_address, country, city, user_agent, idempotency_key)
                    VALUES (%s, %s, %s::jsonb, %s, %s, %s, %s, %s)
                    RETURNING *
                    """,
                    (widget_id, tenant_id, json.dumps(payload), ip_address, country, city, user_agent, idempotency_key),
                ).fetchone()
                return dict(row), True
            except UniqueViolation:
                conn.rollback()
                row = conn.execute(
                    "SELECT * FROM submissions WHERE widget_id = %s AND idempotency_key = %s",
                    (widget_id, idempotency_key),
                ).fetchone()
                return dict(row), False

    def list_for_tenant(self, tenant_id: str) -> list[dict]:
        with get_connection() as conn:
            return [dict(row) for row in conn.execute("SELECT * FROM submissions WHERE tenant_id=%s ORDER BY id", (tenant_id,))]

    def list_for_widget_tenant(self, tenant_id: str, widget_id: int) -> list[dict]:
        with get_connection() as conn:
            return [
                dict(row)
                for row in conn.execute(
                    "SELECT * FROM submissions WHERE tenant_id=%s AND widget_id=%s ORDER BY id",
                    (tenant_id, widget_id),
                )
            ]

    def stats_for_tenant(self, tenant_id: str, widget_id: int | None = None) -> dict:
        with get_connection() as conn:
            args: tuple = (tenant_id,)
            widget_clause = ""
            if widget_id is not None:
                widget_clause = " AND widget_id = %s"
                args = (tenant_id, widget_id)
            total = conn.execute(f"SELECT count(*) AS count FROM submissions WHERE tenant_id=%s{widget_clause}", args).fetchone()["count"]
            by_widget = [
                dict(row)
                for row in conn.execute(
                    f"SELECT widget_id, count(*) AS count FROM submissions WHERE tenant_id=%s{widget_clause} GROUP BY widget_id ORDER BY widget_id",
                    args,
                )
            ]
            by_country = [
                dict(row)
                for row in conn.execute(
                    f"SELECT coalesce(country, 'Unknown') AS country, count(*) AS count FROM submissions WHERE tenant_id=%s{widget_clause} GROUP BY country ORDER BY count DESC",
                    args,
                )
            ]
            over_time = [
                dict(row)
                for row in conn.execute(
                    f"SELECT date(created_at) AS day, count(*) AS count FROM submissions WHERE tenant_id=%s{widget_clause} GROUP BY day ORDER BY day",
                    args,
                )
            ]
            return {"total": total, "by_widget": by_widget, "country_breakdown": by_country, "over_time": over_time}

