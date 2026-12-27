"""Integration tests against a real PostgreSQL database.

Unlike tests/test_api.py, nothing here replaces the repositories: every request runs the
real SQL, constraints and migrations. Set TEST_DATABASE_URL to a disposable database;
the tests drop and recreate its public schema. Skipped when the variable is unset.
"""
import os

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.db.migrate import run_migrations
from app.services.geo_service import GeoResult, GeoService
from app.services.notification_service import NotificationService
from app.services.rate_limit_service import rate_limiter

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL")


def pytest_collection_modifyitems(config, items):
    if TEST_DATABASE_URL:
        return
    skip = pytest.mark.skip(reason="TEST_DATABASE_URL not set; integration tests need PostgreSQL")
    for item in items:
        if "integration" in str(item.fspath):
            item.add_marker(skip)


@pytest.fixture()
def pg(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "database_url", TEST_DATABASE_URL)
    monkeypatch.setattr(settings, "rate_limit_max", 1000)
    monkeypatch.setattr(settings, "rate_limit_window_seconds", 60)
    monkeypatch.setattr(settings, "max_submission_bytes", 8192)
    with psycopg.connect(TEST_DATABASE_URL, autocommit=True) as conn:
        conn.execute("DROP SCHEMA public CASCADE")
        conn.execute("CREATE SCHEMA public")
    applied = run_migrations()
    rate_limiter.reset()
    # External calls are the only things faked: no internet access in tests.
    monkeypatch.setattr(GeoService, "enrich", lambda self, ip: GeoResult(country="Egypt", city="Cairo"))
    monkeypatch.setattr(NotificationService, "notify_new_lead", lambda self, row: None)
    return applied


@pytest.fixture()
def api(pg):
    from app.main import app

    return TestClient(app)


def auth(tenant: str) -> dict:
    return {"Authorization": f"Bearer tenant:{tenant}"}


WIDGET = {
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
