from pathlib import Path

from app.db.migrate import MIGRATIONS_DIR
from app.services.geo_service import GeoResult, GeoService


def create_widget(client, headers, payload):
    response = client.post("/widgets", headers=headers, json=payload)
    assert response.status_code == 201
    return response.json()


def submit(client, public_id, payload=None, headers=None):
    return client.post(
        f"/public/widgets/{public_id}/submissions",
        headers=headers or {},
        json={"payload": payload or {"email": "lead@example.com", "name": "Lead"}},
    )


def test_auth_rejects_missing_token_and_accepts_valid_token(client, tenant_a, widget_payload):
    assert client.get("/widgets").status_code == 401
    assert client.post("/widgets", headers=tenant_a, json=widget_payload).status_code == 201


def test_root_redirects_to_docs(client):
    response = client.get("/", follow_redirects=False)
    assert response.status_code == 307
    assert response.headers["location"] == "/docs"


def test_widget_crud_and_embed(client, tenant_a, widget_payload):
    widget = create_widget(client, tenant_a, widget_payload)
    assert widget["embed_snippet"].endswith(f"/widget.v1.js?id={widget['public_id']}\"></script>")
    assert client.get("/widgets", headers=tenant_a).json()[0]["id"] == widget["id"]
    assert client.get(f"/widgets/{widget['id']}", headers=tenant_a).status_code == 200
    updated_payload = {**widget_payload, "title": "Updated"}
    assert client.put(f"/widgets/{widget['id']}", headers=tenant_a, json=updated_payload).json()["title"] == "Updated"
    embed = client.post(f"/widgets/{widget['id']}/embed", headers=tenant_a).json()
    assert embed["public_id"] == widget["public_id"]
    assert client.delete(f"/widgets/{widget['id']}", headers=tenant_a).status_code == 204
    assert client.get(f"/widgets/{widget['id']}", headers=tenant_a).status_code == 404


def test_invalid_widget_rejected(client, tenant_a):
    response = client.post("/widgets", headers=tenant_a, json={"type": "invalid"})
    assert response.status_code == 422


def test_tenant_isolation_for_widgets(client, tenant_a, tenant_b, widget_payload):
    widget = create_widget(client, tenant_a, widget_payload)
    assert client.get(f"/widgets/{widget['id']}", headers=tenant_b).status_code == 404
    assert client.put(f"/widgets/{widget['id']}", headers=tenant_b, json=widget_payload).status_code == 404
    assert client.delete(f"/widgets/{widget['id']}", headers=tenant_b).status_code == 404


def test_public_config_is_limited_and_cached(client, tenant_a, widget_payload):
    widget = create_widget(client, tenant_a, widget_payload)
    response = client.get(f"/public/widgets/{widget['public_id']}/config")
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "public, max-age=60"
    assert "tenant_id" not in response.json()
    assert "id" not in response.json()


def test_widget_js_accessible_and_long_cached(client):
    response = client.get("/widget.v1.js")
    assert response.status_code == 200
    assert "immutable" in response.headers["Cache-Control"]
    assert "document.currentScript" in response.text


def test_cors_preflight_and_actual_post_headers(client, tenant_a, widget_payload):
    widget = create_widget(client, tenant_a, widget_payload)
    preflight = client.options(
        f"/public/widgets/{widget['public_id']}/submissions",
        headers={
            "Origin": "http://localhost:5500",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type,idempotency-key",
        },
    )
    assert preflight.status_code == 200
    assert preflight.headers["access-control-allow-origin"] == "http://localhost:5500"
    response = client.post(
        f"/public/widgets/{widget['public_id']}/submissions",
        headers={"Origin": "http://localhost:5500"},
        json={"payload": {"email": "lead@example.com", "name": "Lead"}},
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5500"


def test_submission_validation_cases(client, tenant_a, widget_payload):
    widget = create_widget(client, tenant_a, widget_payload)
    assert client.post(f"/public/widgets/{widget['public_id']}/submissions", content=b"{bad").status_code == 422
    assert submit(client, widget["public_id"], {"email": "not-an-email"}).status_code == 422
    assert submit(client, widget["public_id"], {"email": "lead@example.com", "extra": "no"}).status_code == 400
    oversized = {"payload": {"email": "lead@example.com", "name": "x" * 1000}}
    assert client.post(f"/public/widgets/{widget['public_id']}/submissions", json=oversized).status_code == 413


def test_submission_rate_limit_bursts_to_429(client, tenant_a, widget_payload):
    widget = create_widget(client, tenant_a, widget_payload)
    statuses = [submit(client, widget["public_id"], {"email": f"lead{i}@example.com"}).status_code for i in range(6)]
    assert statuses[:5] == [200, 200, 200, 200, 200]
    assert statuses[5] == 429


def test_honeypot_submission_is_dropped(client, tenant_a, widget_payload, state):
    widget = create_widget(client, tenant_a, widget_payload)
    response = submit(client, widget["public_id"], {"email": "lead@example.com", "website_url": "spam"})
    assert response.status_code == 200
    assert response.json()["stored"] is False
    assert state["submissions"] == {}


def test_idempotency_key_prevents_duplicate_submission(client, tenant_a, widget_payload, state):
    widget = create_widget(client, tenant_a, widget_payload)
    headers = {"Idempotency-Key": "retry-1"}
    first = submit(client, widget["public_id"], headers=headers)
    second = submit(client, widget["public_id"], headers=headers)
    assert first.status_code == 200
    assert second.json()["idempotent_replay"] is True
    assert len(state["submissions"]) == 1


def test_dashboard_counts_and_tenant_isolation(client, tenant_a, tenant_b, widget_payload):
    widget_a = create_widget(client, tenant_a, widget_payload)
    widget_b = create_widget(client, tenant_b, widget_payload)
    assert submit(client, widget_a["public_id"]).status_code == 200
    assert submit(client, widget_b["public_id"]).status_code == 200
    assert len(client.get("/dashboard/submissions", headers=tenant_a).json()) == 1
    assert client.get(f"/dashboard/widgets/{widget_b['id']}/submissions", headers=tenant_a).status_code == 404
    assert client.get(f"/dashboard/widgets/{widget_b['id']}/stats", headers=tenant_a).status_code == 404
    stats = client.get("/dashboard/stats", headers=tenant_a).json()
    assert stats["total"] == 1
    assert stats["country_breakdown"][0] == {"country": "Egypt", "count": 1}
    widget_stats = client.get(f"/dashboard/widgets/{widget_a['id']}/stats", headers=tenant_a).json()
    assert widget_stats["by_widget"][0]["widget_id"] == widget_a["id"]


def test_notification_failure_does_not_change_submission_success(client, tenant_a, widget_payload, monkeypatch, state):
    from app.services.notification_service import NotificationService

    def fail(self, row):
        raise RuntimeError("mail down")

    monkeypatch.setattr(NotificationService, "notify_new_lead", fail)
    widget = create_widget(client, tenant_a, widget_payload)
    response = submit(client, widget["public_id"])
    assert response.status_code == 200
    assert len(state["submissions"]) == 1


def test_geo_fallback_chain_cases():
    class Provider:
        def __init__(self, result=None, error=False):
            self.result = result
            self.error = error

        def lookup(self, ip):
            if self.error:
                raise RuntimeError("provider failed")
            return self.result

    assert GeoService([Provider(GeoResult("France", "Paris"))]).enrich("1.1.1.1").country == "France"
    fallback = GeoService([Provider(error=True), Provider(GeoResult("Canada", "Toronto"))]).enrich("1.1.1.1")
    assert fallback.city == "Toronto"
    assert GeoService([Provider(error=True), Provider(error=True)]).enrich("1.1.1.1") == GeoResult()


def test_migration_declares_required_indexes_and_constraints():
    sql = (MIGRATIONS_DIR / "001_initial.sql").read_text()
    assert "idx_widgets_tenant_id" in sql
    assert "idx_widgets_public_id" in sql
    assert "idx_submissions_widget_id" in sql
    assert "idx_submissions_tenant_id" in sql
    assert "idx_submissions_created_at" in sql
    assert "UNIQUE (widget_id, idempotency_key)" in sql


def test_openapi_generated(client):
    response = client.get("/openapi.json")
    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "/widgets" in paths
    assert "/public/widgets/{public_id}/submissions" in paths


def test_customer_site_exists():
    html = Path("customer-site/index.html").read_text()
    assert "localhost:8000/widget.v1.js" in html
