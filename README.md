# FlyRank Capstone Widget Platform

> **Status:** Implemented and tested capstone for local demonstration. No public deployment is currently claimed.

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

Local development auth accepts `Authorization: Bearer tenant:<tenant-id>`. The auth boundary is isolated in `app/core/security.py` so Supabase Auth verification can replace the local mode when credentials are provided. Password storage is not implemented.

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

## Limitations

- Local bearer-token auth is used unless Supabase credentials are added.
- The rate limiter is in-memory and intended for development/demo, not multi-instance production.
- No runtime AI APIs are used, so no AI inference cost tracking is applicable.

## BUILDLOG

`BUILDLOG.md` records AI assistance, design decisions, and corrections.

## EVIDENCE

`EVIDENCE.md` maps capstone requirements to concrete test names and command output.
