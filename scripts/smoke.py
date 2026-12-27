"""End-to-end check of a running stack (default http://127.0.0.1:8000).

    docker compose up -d --build --wait
    python scripts/smoke.py

Creates a widget as tenant A, submits a lead cross-origin, retries it with the same
Idempotency-Key, and checks that tenant B cannot see any of it. Exits non-zero on failure.
"""
from __future__ import annotations

import sys
import uuid

import httpx

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
RUN = uuid.uuid4().hex[:8]
A = {"Authorization": f"Bearer tenant:smoke-a-{RUN}"}
B = {"Authorization": f"Bearer tenant:smoke-b-{RUN}"}


def check(label: str, condition: bool, detail: object = "") -> None:
    print(f"{'PASS' if condition else 'FAIL'}  {label}" + (f"  ({detail})" if detail != "" else ""))
    if not condition:
        sys.exit(1)


with httpx.Client(base_url=BASE, timeout=10) as http:
    health = http.get("/health")
    check("health reports database ok", health.status_code == 200 and health.json().get("database") == "ok", health.json())

    widget = http.post("/widgets", headers=A, json={
        "type": "signup", "title": "Smoke test", "description": "", "button_text": "Join",
        "fields": [{"name": "email", "label": "Email", "type": "email", "required": True}],
        "display_options": {},
    })
    check("tenant A creates a widget", widget.status_code in (200, 201), widget.status_code)
    w = widget.json()

    origin = {"Origin": "http://localhost:5500", "Idempotency-Key": f"smoke-{RUN}"}
    first = http.post(f"/public/widgets/{w['public_id']}/submissions", headers=origin, json={"payload": {"email": "lead@example.com"}})
    check("public cross-origin submission stored", first.status_code == 200 and first.json()["stored"], first.json())
    check("CORS header allows the customer site", first.headers.get("access-control-allow-origin") == "http://localhost:5500")

    retry = http.post(f"/public/widgets/{w['public_id']}/submissions", headers=origin, json={"payload": {"email": "lead@example.com"}})
    check("retry with same Idempotency-Key is a replay", retry.json().get("idempotent_replay") is True and retry.json()["submission_id"] == first.json()["submission_id"])

    check("tenant A dashboard counts 1 lead", http.get("/dashboard/stats", headers=A).json()["total"] == 1)
    check("tenant B cannot read A's widget", http.get(f"/widgets/{w['id']}", headers=B).status_code == 404)
    check("tenant B dashboard is empty", http.get("/dashboard/stats", headers=B).json()["total"] == 0)
    check("unauthenticated dashboard is rejected", http.get("/dashboard/stats").status_code == 401)
    big = http.post(f"/public/widgets/{w['public_id']}/submissions", json={"payload": {"email": "a@example.com", "x": "y" * 20000}})
    check("oversized body rejected with 413", big.status_code == 413, big.status_code)

print("ALL PASS")
