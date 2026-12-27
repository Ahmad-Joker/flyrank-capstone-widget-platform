import concurrent.futures

import psycopg

from app.db.migrate import run_migrations
from app.repositories.submission_repository import SubmissionRepository
from app.services.rate_limit_service import rate_limiter
from tests.integration.conftest import TEST_DATABASE_URL, WIDGET, auth


def create_widget(api, tenant="tenant-a"):
    response = api.post("/widgets", json=WIDGET, headers=auth(tenant))
    assert response.status_code in (200, 201), response.text
    return response.json()


def submit(api, public_id, email="lead@example.com", key=None):
    headers = {"Idempotency-Key": key} if key else {}
    return api.post(f"/public/widgets/{public_id}/submissions", json={"payload": {"email": email}}, headers=headers)


def test_migrations_apply_once_and_are_idempotent(pg):
    assert pg == ["001_initial.sql"]
    assert run_migrations() == []
    with psycopg.connect(TEST_DATABASE_URL) as conn:
        indexes = {r[0] for r in conn.execute("SELECT indexname FROM pg_indexes WHERE schemaname='public'")}
    assert {"idx_widgets_tenant_id", "idx_submissions_tenant_id", "submissions_widget_id_idempotency_key_key"} <= indexes


def test_tenant_isolation_enforced_by_sql(api):
    a = create_widget(api, "tenant-a")
    b_headers = auth("tenant-b")
    assert api.get(f"/widgets/{a['id']}", headers=b_headers).status_code == 404
    assert api.put(f"/widgets/{a['id']}", json={**WIDGET, "title": "hijacked"}, headers=b_headers).status_code == 404
    assert api.delete(f"/widgets/{a['id']}", headers=b_headers).status_code == 404
    assert api.get("/widgets", headers=b_headers).json() == []
    assert api.get(f"/widgets/{a['id']}", headers=auth("tenant-a")).json()["title"] == "Join the list"


def test_submission_stored_under_widget_owner_and_hidden_from_other_tenants(api):
    a = create_widget(api, "tenant-a")
    assert submit(api, a["public_id"]).json()["stored"] is True
    assert api.get("/dashboard/stats", headers=auth("tenant-a")).json()["total"] == 1
    assert api.get("/dashboard/stats", headers=auth("tenant-b")).json()["total"] == 0
    assert api.get("/dashboard/submissions", headers=auth("tenant-b")).json() == []
    assert api.get(f"/dashboard/widgets/{a['id']}/submissions", headers=auth("tenant-b")).json() in ([], {"detail": "Widget not found"})
    with psycopg.connect(TEST_DATABASE_URL) as conn:
        assert conn.execute("SELECT tenant_id FROM submissions").fetchone()[0] == "tenant-a"


def test_idempotency_key_dedupes_through_the_unique_constraint(api):
    a = create_widget(api)
    first = submit(api, a["public_id"], key="retry-1").json()
    second = submit(api, a["public_id"], key="retry-1").json()
    assert first["idempotent_replay"] is False and second["idempotent_replay"] is True
    assert first["submission_id"] == second["submission_id"]
    assert api.get("/dashboard/stats", headers=auth("tenant-a")).json()["total"] == 1


def test_same_key_on_different_widgets_is_independent(api):
    w1, w2 = create_widget(api), create_widget(api)
    assert submit(api, w1["public_id"], key="k").json()["idempotent_replay"] is False
    assert submit(api, w2["public_id"], key="k").json()["idempotent_replay"] is False
    assert api.get("/dashboard/stats", headers=auth("tenant-a")).json()["total"] == 2


def test_concurrent_retries_with_one_key_create_one_row(api):
    """Eight simultaneous inserts with the same key: the database constraint, not an
    application-level check, decides the winner; the losers return the winner's row."""
    widget = create_widget(api)
    repo = SubmissionRepository()

    def insert(_):
        row, created = repo.create(
            widget_id=widget["id"], tenant_id="tenant-a", payload={"email": "x@example.com"},
            ip_address="203.0.113.7", country=None, city=None, user_agent="test", idempotency_key="race",
        )
        return row["id"], created

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(insert, range(8)))
    assert sum(created for _, created in results) == 1
    assert len({row_id for row_id, _ in results}) == 1
    with psycopg.connect(TEST_DATABASE_URL) as conn:
        assert conn.execute("SELECT count(*) FROM submissions").fetchone()[0] == 1


def test_rate_limit_returns_429_and_stores_nothing_extra(api, monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "rate_limit_max", 3)
    rate_limiter.reset()
    widget = create_widget(api)
    codes = [submit(api, widget["public_id"], email=f"l{i}@example.com").status_code for i in range(5)]
    assert codes == [200, 200, 200, 429, 429]
    assert api.get("/dashboard/stats", headers=auth("tenant-a")).json()["total"] == 3


def test_invalid_payload_and_honeypot_never_reach_the_table(api):
    widget = create_widget(api)
    pid = widget["public_id"]
    assert api.post(f"/public/widgets/{pid}/submissions", json={"payload": {}}).status_code == 400
    assert api.post(f"/public/widgets/{pid}/submissions", json={"payload": {"email": "a@example.com", "admin": "x"}}).status_code == 400
    assert api.post(f"/public/widgets/{pid}/submissions", json={"payload": {"email": "a@example.com", "name": True}}).status_code == 422
    spam = api.post(f"/public/widgets/{pid}/submissions", json={"payload": {"email": "a@example.com", "website_url": "http://spam"}})
    assert spam.json()["stored"] is False
    with psycopg.connect(TEST_DATABASE_URL) as conn:
        assert conn.execute("SELECT count(*) FROM submissions").fetchone()[0] == 0


def test_deleting_a_widget_cascades_to_its_submissions(api):
    widget = create_widget(api)
    submit(api, widget["public_id"])
    assert api.delete(f"/widgets/{widget['id']}", headers=auth("tenant-a")).status_code in (200, 204)
    with psycopg.connect(TEST_DATABASE_URL) as conn:
        assert conn.execute("SELECT count(*) FROM submissions").fetchone()[0] == 0
