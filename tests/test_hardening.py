import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

import app.main as main_module
from app.core.config import Settings


@pytest.mark.parametrize("env", ["production", "staging"])
def test_local_auth_is_refused_outside_development(env):
    with pytest.raises(ValidationError, match="only allowed with APP_ENV"):
        Settings(app_env=env, auth_mode="local")


def test_unimplemented_auth_mode_is_refused():
    with pytest.raises(ValidationError, match="not implemented"):
        Settings(auth_mode="supabase")


def test_development_settings_are_accepted():
    assert Settings(app_env="development").auth_mode == "local"


def test_health_returns_503_when_database_is_down(monkeypatch):
    class Down:
        def __enter__(self):
            raise OSError("connection refused")

        def __exit__(self, *exc):
            return False

    monkeypatch.setattr(main_module, "get_connection", lambda: Down())
    response = TestClient(main_module.app).get("/health")
    assert response.status_code == 503
    assert response.json() == {"ok": False, "database": "unavailable"}


def test_chunked_body_over_limit_is_rejected_without_content_length(client, tenant_a, widget_payload):
    widget = client.post("/widgets", json=widget_payload, headers=tenant_a).json()

    def body():
        yield b'{"payload": {"email": "a@example.com", "name": "'
        for _ in range(64):
            yield b"x" * 64
        yield b'"}}'

    response = client.post(
        f"/public/widgets/{widget['public_id']}/submissions",
        content=body(),
        headers={"Content-Type": "application/json"},
    )
    assert "content-length" not in {k.lower() for k in response.request.headers}
    assert response.status_code == 413


def test_non_numeric_content_length_is_rejected(client, tenant_a, widget_payload):
    widget = client.post("/widgets", json=widget_payload, headers=tenant_a).json()
    response = client.post(
        f"/public/widgets/{widget['public_id']}/submissions",
        content=b'{"payload": {"email": "a@example.com"}}',
        headers={"Content-Type": "application/json", "Content-Length": "abc"},
    )
    assert response.status_code in (400, 413)
