# Design

## Problem

Customers need a small backend-first platform that lets them create embeddable lead-capture widgets and safely receive submissions from websites they do not host on the same origin as the API.

## Goals

- Provide authenticated widget CRUD for owners.
- Serve public widget configuration and a versioned JavaScript embed.
- Accept public submissions with validation, rate limiting, spam protection, geo fallback, idempotency, and failure-tolerant notification.
- Enforce tenant isolation in SQL query predicates.

## Data Model

`widgets` stores owner-controlled widget definitions with a private numeric `id`, public opaque `public_id`, `tenant_id`, type, copy, fields JSONB, display options JSONB, and timestamps.

`submissions` stores leads with `widget_id`, `tenant_id`, bounded payload JSONB, IP/user-agent metadata, optional geo fields, optional idempotency key, and timestamps. A unique `(widget_id, idempotency_key)` constraint prevents duplicate retries.

## Tenant Model

Protected requests authenticate to one `tenant_id`. Clients never supply a tenant ID. Owner and dashboard repositories include `tenant_id` directly in their SQL `WHERE` clauses. Public submissions derive the tenant from the widget row.

## API Surface

- `POST /widgets`, `GET /widgets`, `GET /widgets/{id}`, `PUT /widgets/{id}`, `DELETE /widgets/{id}`
- `POST /widgets/{id}/embed`
- `GET /public/widgets/{public_id}/config`
- `POST /public/widgets/{public_id}/submissions`
- `GET /dashboard/submissions`, `GET /dashboard/widgets/{id}/submissions`, `GET /dashboard/stats`, `GET /dashboard/widgets/{id}/stats`

## Architecture Sketch

HTTP routes -> services -> repositories -> PostgreSQL. Cross-cutting concerns are split into auth, config, rate limiting, spam detection, geo enrichment, notification, and widget delivery modules.

## Embed Flow

An owner creates a widget and receives a script tag containing the public ID. `widget.v1.js` discovers its own script URL, fetches public config, renders a minimal form plus hidden honeypot field, and posts submissions back to the public endpoint from the customer-site origin.

## Failure Boundaries

Bad client input returns clean JSON 4xx responses. Geo providers are best-effort and never fail the submission. Notification runs as a background task and logs final failure without changing the stored lead result.

## Non-Goal

Building a visual drag-and-drop form builder is outside the core capstone scope.

