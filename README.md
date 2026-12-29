# FlyRank Capstone Widget Platform

[![CI](https://github.com/Ahmad-Joker/flyrank-capstone-widget-platform/actions/workflows/ci.yml/badge.svg)](https://github.com/Ahmad-Joker/flyrank-capstone-widget-platform/actions/workflows/ci.yml)

> **Status:** Implemented and tested capstone for local demonstration. No public deployment is currently claimed, and it has not been used by real site owners.

Five-minute summary of what was verified and how to re-run it: [PROJECT_EVIDENCE.md](PROJECT_EVIDENCE.md).

![Embeddable widget rendered on a separate customer site (localhost:5500) from config served by the API (localhost:8000)](docs/images/customer-site-widget.png)

## Quick start (verified 2026-12-27, Docker only)

```bash
docker compose up -d --build --wait      # PostgreSQL 16 + API; migrations run on start
python scripts/smoke.py                  # needs `pip install httpx`; 10 end-to-end checks
open http://localhost:8000/docs          # interactive API docs (OpenAPI)
docker compose down -v
```

If port 5432 is already used locally, set `POSTGRES_HOST_PORT=55433` first. The smoke
script creates a widget as one tenant, submits a lead cross-origin, retries it with the same
`Idempotency-Key`, and checks that a second tenant sees nothing. It also checks that an
unauthenticated request gets 401 and an oversized body gets 413.

### Sample requests

```bash
# 1. Create a widget (owner API; local dev auth, see Security Model)
curl -s -X POST localhost:8000/widgets -H "Authorization: Bearer tenant:demo" -H "Content-Type: application/json" \
  -d '{"type":"signup","title":"Get launch updates","description":"","button_text":"Join",
       "fields":[{"name":"email","label":"Email","type":"email","required":true}],"display_options":{}}'
# -> 201 {"id": 1, "public_id": "74e4…", ..., "embed_snippet": "<script src=...>"}

# 2. Submit a lead as the public widget would (no auth; rate limited, idempotent)
curl -s -X POST localhost:8000/public/widgets/<public_id>/submissions -H "Content-Type: application/json" \
  -H "Idempotency-Key: lead-123" -d '{"payload":{"email":"lead@example.com"}}'
# -> {"ok": true, "stored": true, "submission_id": 1, "idempotent_replay": false}
# same request again -> "idempotent_replay": true, same submission_id

# 3. Read the owner's dashboard
curl -s localhost:8000/dashboard/stats -H "Authorization: Bearer tenant:demo"
# -> {"total": 1, "by_widget": [...], "country_breakdown": [...], "over_time": [...]}
```

To try the embed in a browser, run `python -m http.server 5500` in `customer-site/` after
replacing `REPLACE_WITH_WIDGET_PUBLIC_ID` in `index.html` with the `public_id` from step 1.

## Tests

| Suite | Count | What it exercises |
|---|---:|---|
| `tests/test_api.py` | 18 | HTTP contract with in-memory repositories: validation, CORS, caching, honeypot, rate limit, notification failure |
| `tests/test_hardening.py` | 7 | config guard against unsafe auth, health check with DB down, streamed body-size limit |
| `tests/integration/` | 9 | **real PostgreSQL 16**: migrations, tenant isolation in SQL, the unique-constraint idempotency under 8 concurrent inserts, rate limiting, cascade delete |

```bash
pip install -r requirements.txt
python -m pytest -q                                  # 25 passed, 9 skipped (no database)
TEST_DATABASE_URL=postgresql://flyrank:flyrank_dev_password@localhost:5432/flyrank_test \
  python -m pytest -q                                # 34 passed (needs a disposable database)
```

CI runs all 34 against a PostgreSQL service container, plus ruff, pip-audit, a Docker
Compose end-to-end job and a gitleaks secret scan.

## Problem

Small site owners need a simple way to capture leads from their own pages without building backend forms, storage, analytics, spam handling, or cross-origin API plumbing themselves.

## Product Overview

FlyRank Widget Platform lets an authenticated customer create a widget, copy an embeddable script tag, and receive validated public submissions from a different origin. The API stores submissions in PostgreSQL, enriches them best-effort with geo data, triggers a safe background notification, and exposes owner-only dashboard JSON.

## Features

- Authenticated widget CRUD.
- Public widget config and versioned JavaScript delivery.
- Public lead submission endpoint with validation, request-size limits, honeypot spam protection, rate limiting, idempotency, geo fallback, and background notification.
- Tenant-isolated owner dashboard and analytics.
- PostgreSQL migrations, indexes, and persistence through Docker volumes.
- Plain HTML customer-site demo.

## Architecture Diagram

```text
Customer site :5500
  |
  | <script src="http://localhost:8000/widget.v1.js?id=public_id">
  v
FastAPI :8000
  |-- api/ routes
  |-- services/ business rules
  |-- repositories/ parameterized SQL
  v
PostgreSQL

External geo providers:
ip-api.com -> ipapi.co -> continue without geo
```

## Main Request Flows

Owner flow: bearer token -> `/widgets` -> tenant-scoped SQL -> embed snippet with public ID.

Public flow: customer page -> `widget.v1.js` -> public config -> rendered form -> public submission -> validation/rate limit/spam/idempotency/geo -> PostgreSQL -> background notification.

Dashboard flow: bearer token -> dashboard route -> tenant-scoped SQL aggregation.

## Technology Stack

Python 3.11+, FastAPI, Uvicorn, PostgreSQL, psycopg 3, Pydantic, httpx, Docker, Docker Compose, pytest, FastAPI TestClient. SlowAPI is included as an approved dependency, while the implemented limiter is a small deterministic FastAPI-compatible in-memory limiter for testability.

## Database Schema Overview

`widgets`: `id`, `public_id`, `tenant_id`, `type`, `title`, `description`, `button_text`, `fields` JSONB, `display_options` JSONB, timestamps.

`submissions`: `id`, `widget_id`, `tenant_id`, `payload` JSONB, `ip_address`, `country`, `city`, `user_agent`, `idempotency_key`, timestamp.

Indexes: tenant and public-ID indexes support isolation and lookup; submission widget/tenant/time indexes support dashboard queries; unique `(widget_id, idempotency_key)` protects retry idempotency.

## Multi-Tenancy

Protected endpoints derive `tenant_id` from the authenticated bearer token. Clients never submit tenant IDs. Widget and dashboard repositories include `tenant_id` in SQL `WHERE` clauses, so isolation is enforced before rows leave the database.

## Public Widget Flow

`POST /widgets` returns an embed snippet:

```html
<script src="http://localhost:8000/widget.v1.js?id=<public_id>"></script>
```

The script discovers its own tag, fetches `/public/widgets/{public_id}/config`, renders fields plus a hidden honeypot, and posts to `/public/widgets/{public_id}/submissions`.

## Security Model

Local development auth accepts `Authorization: Bearer tenant:<tenant-id>`. **This is not authentication:** any caller can claim any tenant ID. It exists so the multi-tenant data model can be exercised locally. The auth boundary is isolated in `app/core/security.py`, so real token verification (e.g. Supabase or another OIDC provider's JWTs) can replace it there. **That replacement is not implemented.** The `SUPABASE_*` settings are placeholders, and setting them changes nothing.

To keep this from being deployed by accident, settings validation refuses to start the app if `AUTH_MODE=local` is combined with any `APP_ENV` other than `development` or `test`, or if `AUTH_MODE` is set to anything else (`tests/test_hardening.py`). Password storage is not implemented.

## CORS

The API allows `http://localhost:5500` by default. Allowed methods and headers are explicit, including `Content-Type`, `Authorization`, and `Idempotency-Key`. Tests cover OPTIONS preflight and actual cross-origin POST headers.

## Rate Limiting

The public submission endpoint rate limits by both client IP and widget public ID. Development defaults are `5` submissions per `60` seconds, configured by `RATE_LIMIT_MAX` and `RATE_LIMIT_WINDOW_SECONDS`.

## Spam Protection

The widget renders a hidden `website_url` honeypot field. If it is filled, the API returns success-shaped JSON but does not store the lead. This avoids giving simple bots a useful signal.

## Geo Fallback

`GeoService` tries ip-api.com first, then ipapi.co. Provider failures are swallowed and the submission continues without geo data if both fail. Tests use fake providers, so the suite never depends on internet access.

## Failure-Tolerant Side Effects

New-lead notification runs through FastAPI `BackgroundTasks`. Notification failure is caught and logged after the lead is stored, so a non-critical side effect cannot turn a successful lead into an HTTP failure.

## Caching

`/widget.v1.js` is versioned and served with long-lived immutable caching. Public widget config is served with `Cache-Control: public, max-age=60`, because owners may update copy or fields and clients should refresh soon.

## Idempotency

Public submissions accept `Idempotency-Key`. Reusing the same key for the same widget returns the existing submission result rather than inserting another row. PostgreSQL enforces this with a unique `(widget_id, idempotency_key)` constraint.

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
```

## Environment Variables

Copy `.env.example` to `.env` for local customization. Do not commit `.env`.

Key variables: `DATABASE_URL`, `API_BASE_URL`, `ALLOWED_ORIGINS`, `AUTH_MODE`, `RATE_LIMIT_MAX`, `RATE_LIMIT_WINDOW_SECONDS`, `MAX_SUBMISSION_BYTES`, cache durations, and notification retry count.

## Docker Instructions

```powershell
docker compose up --build
```

The API container runs migrations before starting Uvicorn. PostgreSQL data persists in the `postgres-data` named volume.

## Migration Command

```powershell
.\.venv\Scripts\python -m app.db.migrate
```

## Seed/Demo Command

```powershell
.\.venv\Scripts\python -m app.db.seed
```

## Customer-Site Command

```powershell
cd customer-site
python -m http.server 5500
```

Replace `REPLACE_WITH_WIDGET_PUBLIC_ID` in `customer-site/index.html` with a created widget public ID.

## API URLs

- API: `http://localhost:8000`
- Swagger: `http://localhost:8000/docs`
- Customer site: `http://localhost:5500`

## API Reference

- `GET /health`
- `GET /auth/me`
- `POST /widgets`
- `GET /widgets`
- `GET /widgets/{widget_id}`
- `PUT /widgets/{widget_id}`
- `DELETE /widgets/{widget_id}`
- `POST /widgets/{widget_id}/embed`
- `GET /public/widgets/{public_id}/config`
- `POST /public/widgets/{public_id}/submissions`
- `GET /dashboard/submissions`
- `GET /dashboard/widgets/{widget_id}/submissions`
- `GET /dashboard/stats`
- `GET /dashboard/widgets/{widget_id}/stats`

## Test Command

```powershell
.\.venv\Scripts\python -m pytest -q
```

## Acceptance Probe Instructions

Create a widget with `Authorization: Bearer tenant:demo-tenant`, paste its public ID into the customer site, submit a lead from `localhost:5500`, then verify it through `/dashboard/submissions`. Additional probes are covered in `EVIDENCE.md` and pytest names.

## Review fixes (2026-12-27)

| Problem found | Why it mattered | Fix | Evidence |
|---|---|---|---|
| Every test replaced the repositories with in-memory fakes | Tenant isolation and idempotency live in SQL, which was never executed under test | 9 integration tests against real PostgreSQL, run in CI | `tests/integration/` |
| The widget generated a new `Idempotency-Key` on every click | A double-click stored the lead twice (reproduced in a browser: 2 rows); server idempotency never protected widget users | One key per lead, kept across error retries; button disabled while in flight | browser check: triple-click → 1 row; lost response + retry → 1 row |
| FastAPI 0.116 pinned Starlette 0.47.3 | 12 published advisories (plus 2 for pytest 8.4.1) | Upgraded to FastAPI 0.169.1 / Starlette 1.11.2 / pytest 9.2.0 | `pip-audit -r requirements.txt`: no known vulnerabilities |
| README said Supabase auth activates when credentials are provided | No such code exists; the claim was false | Corrected the docs; startup now refuses unsafe auth configurations | `tests/test_hardening.py` |
| Body-size check read the whole body first | A chunked request without `Content-Length` was buffered without bound before rejection | Reject on declared length; count while streaming | `test_chunked_body_over_limit_is_rejected_without_content_length` |
| `/health` returned ok without touching the database | The container could report healthy with the DB down | `SELECT 1` round-trip, 503 on failure; Docker `HEALTHCHECK` | `test_health_returns_503_when_database_is_down` |
| No CI | Nothing ran the tests on push | GitHub Actions: tests on Postgres, ruff, pip-audit, Compose smoke, secret scan | `.github/workflows/ci.yml` |

Smaller changes: the container runs as a non-root user; Compose binds ports to 127.0.0.1;
geo-provider failures are logged instead of swallowed silently.

## Limitations

- **No real authentication** (see Security Model). This is the main gap before any deployment.
- The rate limiter is in-memory and per-process: it resets on restart, is not shared across instances, and keeps a bucket per IP. Production would use Redis or a gateway limit.
- Rate limiting runs before the idempotency check, so a retry within the window can get a 429 even though it would have been a replay. The widget keeps the key, so a later retry still deduplicates.
- Reusing an `Idempotency-Key` with a *different* payload returns the original submission instead of a 409.
- `widget.v1.js` is served `immutable` for a year, so changes to it (such as the double-click fix) do not reach browsers that cached the old file. Production would publish versioned or content-hashed filenames.
- Geo enrichment calls free third-party services synchronously during the request.
- No runtime AI APIs are used, so no AI inference cost tracking is applicable.

## BUILDLOG

`BUILDLOG.md` records AI assistance, design decisions, and corrections.

## EVIDENCE

`EVIDENCE.md` maps capstone requirements to concrete test names and command output. [`PROJECT_EVIDENCE.md`](PROJECT_EVIDENCE.md) summarizes the 2026-12-27 review: what was re-checked, the bugs found and fixed, and what is not claimed.
