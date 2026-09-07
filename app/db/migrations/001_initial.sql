CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE TABLE IF NOT EXISTS schema_migrations (
    version TEXT PRIMARY KEY,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE widgets (
    id BIGSERIAL PRIMARY KEY,
    public_id TEXT NOT NULL UNIQUE DEFAULT encode(gen_random_bytes(12), 'hex'),
    tenant_id TEXT NOT NULL,
    type TEXT NOT NULL CHECK (type IN ('signup', 'contact')),
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    button_text TEXT NOT NULL,
    fields JSONB NOT NULL,
    display_options JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE submissions (
    id BIGSERIAL PRIMARY KEY,
    widget_id BIGINT NOT NULL REFERENCES widgets(id) ON DELETE CASCADE,
    tenant_id TEXT NOT NULL,
    payload JSONB NOT NULL,
    ip_address TEXT,
    country TEXT,
    city TEXT,
    user_agent TEXT,
    idempotency_key TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (widget_id, idempotency_key)
);

CREATE INDEX idx_widgets_tenant_id ON widgets(tenant_id);
CREATE INDEX idx_widgets_public_id ON widgets(public_id);
CREATE INDEX idx_submissions_widget_id ON submissions(widget_id);
CREATE INDEX idx_submissions_tenant_id ON submissions(tenant_id);
CREATE INDEX idx_submissions_created_at ON submissions(created_at);

