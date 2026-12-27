# Project evidence

Where to check each claim. Everything here was run locally or in CI. The project has no
public deployment and no real users.

| Claim | Evidence | Type |
|---|---|---|
| Tenant isolation is enforced in SQL | `test_tenant_isolation_enforced_by_sql`, `test_submission_stored_under_widget_owner_and_hidden_from_other_tenants` in [tests/integration/test_postgres.py](tests/integration/test_postgres.py) | integration test (PostgreSQL 16) |
| Idempotent lead submission, including concurrent retries | `test_concurrent_retries_with_one_key_create_one_row` (8 threads → 1 row), `test_idempotency_key_dedupes_through_the_unique_constraint` | integration test |
| Widget double-click no longer duplicates leads | [app/static/widget.v1.js](app/static/widget.v1.js); browser check on 2026-12-27: before the fix a double-click stored 2 rows, after it a triple-click stored 1, and a lost response followed by a retry stored 1 | manual browser verification |
| Rate limit returns 429 and stores nothing extra | `test_rate_limit_returns_429_and_stores_nothing_extra`, `test_submission_rate_limit_bursts_to_429` | integration + unit test |
| Validation and honeypot never reach the database | `test_invalid_payload_and_honeypot_never_reach_the_table`, `test_submission_validation_cases` | integration + unit test |
| Unsafe auth configuration refuses to start | [tests/test_hardening.py](tests/test_hardening.py) | unit test |
| Oversized and chunked bodies rejected | `test_chunked_body_over_limit_is_rejected_without_content_length` | unit test |
| Docker stack works end to end | [scripts/smoke.py](scripts/smoke.py): 10/10 checks passed locally on 2026-12-27; `compose` job in [CI](https://github.com/Ahmad-Joker/flyrank-capstone-widget-platform/actions/workflows/ci.yml) | local run + CI |
| No known vulnerable dependencies | `pip-audit -r requirements.txt` after upgrading Starlette 0.47.3 (12 advisories) → 1.11.2 | CI + local run |
| Original capstone verification | [EVIDENCE.md](EVIDENCE.md), [BUILDLOG.md](BUILDLOG.md) | 2026-09 build log |

**Pull request:** [#1](https://github.com/Ahmad-Joker/flyrank-capstone-widget-platform/pull/1) (integration tests, widget idempotency fix, dependency upgrade, CI, docs).

**Not demonstrated:** real authentication, a public deployment, multi-instance rate limiting,
or use by real site owners.
