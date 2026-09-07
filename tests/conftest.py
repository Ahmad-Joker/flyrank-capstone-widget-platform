import itertools

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import app
from app.repositories.submission_repository import SubmissionRepository
from app.repositories.widget_repository import WidgetRepository
from app.services.geo_service import GeoResult, GeoService
from app.services.notification_service import NotificationService
from app.services.rate_limit_service import rate_limiter


VALID_WIDGET = {
    "type": "signup",
    "title": "Join the list",
    "description": "Launch updates",
    "button_text": "Join",
    "fields": [
        {"name": "email", "label": "Email", "type": "email", "required": True},
        {"name": "name", "label": "Name", "type": "text", "required": False},
    ],
    "display_options": {"theme": "light"},
}


@pytest.fixture()
def state(monkeypatch):
    data = {"widgets": {}, "submissions": {}, "widget_ids": itertools.count(1), "submission_ids": itertools.count(1)}
    settings = get_settings()
    settings.rate_limit_max = 5
    settings.rate_limit_window_seconds = 60
    settings.max_submission_bytes = 512
    rate_limiter.reset()

    def create_widget(self, tenant_id, payload):
        widget_id = next(data["widget_ids"])
        widget = {
            "id": widget_id,
            "public_id": f"pub-{widget_id}",
            "tenant_id": tenant_id,
            "type": payload.type,
            "title": payload.title,
            "description": payload.description,
            "button_text": payload.button_text,
            "fields": [field.model_dump() for field in payload.fields],
            "display_options": payload.display_options,
        }
        data["widgets"][widget_id] = widget
        return dict(widget)

    def list_widgets(self, tenant_id):
        return [dict(widget) for widget in data["widgets"].values() if widget["tenant_id"] == tenant_id]

    def get_widget(self, tenant_id, widget_id):
        widget = data["widgets"].get(widget_id)
        return dict(widget) if widget and widget["tenant_id"] == tenant_id else None

    def get_public(self, public_id):
        for widget in data["widgets"].values():
            if widget["public_id"] == public_id:
                return dict(widget)
        return None

    def update_widget(self, tenant_id, widget_id, payload):
        widget = get_widget(self, tenant_id, widget_id)
        if not widget:
            return None
        widget.update(
            {
                "type": payload.type,
                "title": payload.title,
                "description": payload.description,
                "button_text": payload.button_text,
                "fields": [field.model_dump() for field in payload.fields],
                "display_options": payload.display_options,
            }
        )
        data["widgets"][widget_id] = widget
        return dict(widget)

    def delete_widget(self, tenant_id, widget_id):
        if get_widget(self, tenant_id, widget_id):
            del data["widgets"][widget_id]
            return True
        return False

    def create_submission(self, **kwargs):
        key = kwargs.get("idempotency_key")
        if key:
            for row in data["submissions"].values():
                if row["widget_id"] == kwargs["widget_id"] and row.get("idempotency_key") == key:
                    return dict(row), False
        submission_id = next(data["submission_ids"])
        row = {"id": submission_id, **kwargs}
        data["submissions"][submission_id] = row
        return dict(row), True

    def list_submissions(self, tenant_id):
        return [dict(row) for row in data["submissions"].values() if row["tenant_id"] == tenant_id]

    def list_widget_submissions(self, tenant_id, widget_id):
        return [dict(row) for row in list_submissions(self, tenant_id) if row["widget_id"] == widget_id]

    def stats(self, tenant_id, widget_id=None):
        rows = list_submissions(self, tenant_id)
        if widget_id is not None:
            rows = [row for row in rows if row["widget_id"] == widget_id]
        by_widget = {}
        by_country = {}
        for row in rows:
            by_widget[row["widget_id"]] = by_widget.get(row["widget_id"], 0) + 1
            country = row.get("country") or "Unknown"
            by_country[country] = by_country.get(country, 0) + 1
        return {
            "total": len(rows),
            "by_widget": [{"widget_id": key, "count": value} for key, value in by_widget.items()],
            "country_breakdown": [{"country": key, "count": value} for key, value in by_country.items()],
            "over_time": [],
        }

    monkeypatch.setattr(WidgetRepository, "create", create_widget)
    monkeypatch.setattr(WidgetRepository, "list_for_tenant", list_widgets)
    monkeypatch.setattr(WidgetRepository, "get_for_tenant", get_widget)
    monkeypatch.setattr(WidgetRepository, "get_by_public_id", get_public)
    monkeypatch.setattr(WidgetRepository, "update_for_tenant", update_widget)
    monkeypatch.setattr(WidgetRepository, "delete_for_tenant", delete_widget)
    monkeypatch.setattr(SubmissionRepository, "create", create_submission)
    monkeypatch.setattr(SubmissionRepository, "list_for_tenant", list_submissions)
    monkeypatch.setattr(SubmissionRepository, "list_for_widget_tenant", list_widget_submissions)
    monkeypatch.setattr(SubmissionRepository, "stats_for_tenant", stats)
    monkeypatch.setattr(GeoService, "enrich", lambda self, ip: GeoResult(country="Egypt", city="Cairo"))
    monkeypatch.setattr(NotificationService, "notify_new_lead", lambda self, row: None)
    return data


@pytest.fixture()
def client(state):
    return TestClient(app)


@pytest.fixture()
def tenant_a():
    return {"Authorization": "Bearer tenant:tenant-a"}


@pytest.fixture()
def tenant_b():
    return {"Authorization": "Bearer tenant:tenant-b"}


@pytest.fixture()
def widget_payload():
    return dict(VALID_WIDGET)

