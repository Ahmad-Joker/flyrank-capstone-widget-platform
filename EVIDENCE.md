# Evidence

Date: 2026-09-07

## Test Run

Command:

```powershell
.\.venv\Scripts\python -m pytest -q
```

Observed output:

```text
17 passed, 1 warning in 1.23s
```

Latest rerun after documentation and Docker command patch:

```text
17 passed, 1 warning in 2.01s
```

## Requirements Evidence

Layered architecture: implemented under `app/api`, `app/services`, `app/repositories`, `app/db`; exercised by `tests/test_api.py`.

Boundary validation: `test_submission_validation_cases` covers malformed JSON, invalid email, unexpected fields, and oversized payload returning clean 4xx responses.

Background job: `test_notification_failure_does_not_change_submission_success` verifies background notification failure does not change submission success or storage.

Persistence and migrations: `app/db/migrations/001_initial.sql` creates PostgreSQL tables, indexes, and constraints. `test_migration_declares_required_indexes_and_constraints` verifies required indexes and the idempotency constraint exist in the migration.

Idempotency: `test_idempotency_key_prevents_duplicate_submission` verifies the same idempotency key creates one stored submission.

Secret handling: `.gitignore` excludes `.env`; `.env.example` contains placeholders only. `git grep` secret scan was run after implementation.

Secret scan command:

```powershell
git grep -n -I -E "(sk-|service_role|api[_-]?key|password|secret|token)" -- ':!BUILDLOG.md' ':!EVIDENCE.md' ':!README.md' ':!.env.example'
```

Observed result: no API keys, tokens, service-role keys, or private secrets were found. Matches were expected local development placeholders/references: `flyrank_dev_password` in config/Compose, `POSTGRES_PASSWORD` variable names, auth token parsing code, and test names.

Runtime AI cost tracking: no runtime AI APIs are used by this product, so AI inference cost does not apply.

## Acceptance Probes

Probe 1, valid second-origin submission stored and visible through dashboard: `test_cors_preflight_and_actual_post_headers` proves the second-origin POST succeeds; `test_dashboard_counts_and_tenant_isolation` proves stored leads are visible through owner dashboard JSON.

Probe 2, malformed and oversized payloads return clean 4xx: `test_submission_validation_cases`.

Probe 3, burst returns 429 and API remains functional: `test_submission_rate_limit_bursts_to_429`.

Probe 4, geo provider fallback: `test_geo_fallback_chain_cases` proves provider A success, A failure -> B success, and both fail -> submission can continue without geo.

Probe 5, notification failure still stores: `test_notification_failure_does_not_change_submission_success`.

Probe 6, honeypot submission blocked/dropped: `test_honeypot_submission_is_dropped`.

## Auth

`test_auth_rejects_missing_token_and_accepts_valid_token` proves missing auth is rejected and valid local bearer auth is accepted.

## Tenant Isolation

`test_tenant_isolation_for_widgets` proves tenant B cannot read, update, or delete tenant A widgets.

`test_dashboard_counts_and_tenant_isolation` proves tenant A cannot read tenant B dashboard submissions or analytics.

Tenant isolation is enforced in repository SQL:

- widgets: `WHERE tenant_id = %s AND id = %s`
- submissions: `WHERE tenant_id=%s`
- per-widget submissions: `WHERE tenant_id=%s AND widget_id=%s`

## Widget CRUD and Embed

`test_widget_crud_and_embed` covers create, list, read, update, delete, embed snippet generation, and correct public ID usage.

`test_invalid_widget_rejected` covers invalid widget input.

## Public Config and Cache

`test_public_config_is_limited_and_cached` proves public config omits internal `id` and `tenant_id` and returns `Cache-Control: public, max-age=60`.

## Widget JavaScript and Cache

`test_widget_js_accessible_and_long_cached` proves `/widget.v1.js` is accessible and returns an immutable cache header.

## CORS

`test_cors_preflight_and_actual_post_headers` proves OPTIONS preflight succeeds for `http://localhost:5500` and actual POST includes `access-control-allow-origin`.

## Dashboard

`test_dashboard_counts_and_tenant_isolation` proves total counts, per-widget stats, and country breakdown.

## Database Index Rationale

- `idx_widgets_tenant_id`: owner widget list/read/update/delete isolation.
- `idx_widgets_public_id`: public config and submission lookup by opaque ID.
- `idx_submissions_widget_id`: per-widget lead lists and analytics.
- `idx_submissions_tenant_id`: dashboard tenant filtering.
- `idx_submissions_created_at`: time-series dashboard queries.
- `UNIQUE (widget_id, idempotency_key)`: duplicate retry protection.

## Swagger

`test_openapi_generated` proves OpenAPI generation and key endpoint documentation.

## Customer Site

`test_customer_site_exists` proves `customer-site/index.html` includes the `localhost:8000/widget.v1.js` embed URL.

## Docker / Clean Start

Compose syntax validation command:

```powershell
docker compose config
```

Observed result: command succeeded and rendered valid `api`, `db`, network, and `postgres-data` volume configuration.

Attempted command:

```powershell
docker compose up -d db
```

Observed blocker:

```text
unable to get image 'postgres:16-alpine': failed to connect to the docker API at npipe:////./pipe/dockerDesktopLinuxEngine; check if the path is correct and if the daemon is running
```

Manual action required: start Docker Desktop / Docker Linux engine, then rerun `docker compose up --build`.
