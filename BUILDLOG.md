# Build Log

## 2026-09-07 - Phase 0 Repository Foundation

- Implemented: dedicated repository foundation with README skeleton, `.gitignore`, `.dockerignore`, `BUILDLOG.md`, `EVIDENCE.md`, `capstone.yaml`, `.env.example`, MIT license, Dockerfile, Compose file, and requirements.
- AI/Codex assistance: Codex read the capstone brief and generated the initial repository foundation.
- Mistakes or corrections: first Git commit command used `&&`, which this PowerShell version rejected; reran as separate commands.
- Manual review: confirmed the workspace was an empty dedicated Git repository with no prior commits.
- Decision: keep the project backend-focused with plain HTML for the customer-site demo.

## 2026-09-07 - Phase 1 Design

- Implemented: concise one-page `DESIGN.md` covering problem, goals, data model, tenant model, API surface, architecture sketch, embed flow, failure boundaries, and a non-goal.
- AI/Codex assistance: Codex drafted the design document from the capstone requirements.
- Mistakes or corrections: none.
- Manual review: checked that the design matched the requested layered architecture and avoided React/overbuilt UI scope.
- Decision: use local bearer tenant tokens for deterministic development auth, with auth isolated for future Supabase integration.

## 2026-09-07 - Phases 2-5 Backend, Submission Path, Widget Delivery, Dashboard

- Implemented: FastAPI routes, Pydantic schemas, PostgreSQL repositories using parameterized SQL, migration runner, widget CRUD, embed snippets, public config, public submission path, CORS, request-size limit, deterministic rate limiter, honeypot spam handling, geo fallback service, background notification wrapper, idempotency, dashboard JSON, widget JavaScript, and customer-site HTML.
- AI/Codex assistance: Codex wrote the initial modules and tests, then ran them locally.
- Mistakes or corrections: added `email-validator` after noticing Pydantic `EmailStr` requires it; added a safe background notification wrapper so forced notification failures cannot bubble through TestClient or the HTTP result; patched Dockerfile so migrations run before Uvicorn in the API container.
- Manual review: verified module separation and that tenant IDs are sourced from auth rather than client payloads.
- Decision: implement a small in-memory rate limiter instead of wiring SlowAPI decorators, because deterministic resettable behavior is easier to prove in tests for this capstone.

## 2026-09-07 - Phase 6 Evidence and Hardening

- Implemented: expanded README and EVIDENCE with test names, cache strategy, index rationale, acceptance-probe mapping, setup commands, and limitations.
- AI/Codex assistance: Codex organized the documentation and evidence from actual command output.
- Mistakes or corrections: Docker startup could not proceed because Docker Desktop's Linux engine was not running; recorded this as a blocker instead of claiming success.
- Manual review: ran pytest successfully and checked that Docker was installed but daemon access failed.
- Decision: keep evidence honest by distinguishing deterministic pytest coverage from the blocked Docker/PostgreSQL clean-start probe.

## 2026-09-07 - Docker Verification Follow-Up

- Implemented: added `pytest.ini` with `pythonpath = .` so the advertised `pytest` command works inside the Docker API container as well as locally.
- AI/Codex assistance: Codex rechecked Docker after the engine was started, built the API image, started the full Compose stack, ran live HTTP probes, checked PostgreSQL migrations/indexes/counts, verified persistence across `docker compose down` and `up`, and updated evidence.
- Mistakes or corrections: the initial `docker compose up --build -d` timed out during slow image/dependency downloads; reran `docker compose build api` with a longer timeout successfully. Plain `pytest` initially failed in the container due to import path behavior; fixed with `pytest.ini`.
- Manual review: verified `curl` health returned `200 OK`, Dockerized pytest passed, and persisted database counts survived restart without removing the volume.
- Decision: keep Compose using named volume persistence and document the real build timing issue rather than hiding it.
