-- Example business schema for the outbox demo.
--
-- A tiny invoices table stands in for whatever your real business
-- table is. The point is that the outbox INSERT happens in the same
-- transaction as the business INSERT — see example/run.py.

DROP TABLE IF EXISTS invoices;
CREATE TABLE invoices (
    invoice_id  TEXT PRIMARY KEY,
    customer    TEXT NOT NULL,
    cents       INTEGER NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Then create the outbox itself. Kept in the same file so
-- `run.py` and `conftest.py` can bootstrap with one seed step.

DROP TABLE IF EXISTS outbox;

CREATE TABLE outbox (
    event_id         TEXT        PRIMARY KEY,
    aggregate_type   TEXT        NOT NULL,
    aggregate_id     TEXT        NOT NULL,
    event_type       TEXT        NOT NULL,
    payload          JSONB       NOT NULL,
    status           TEXT        NOT NULL DEFAULT 'pending'
                     CHECK (status IN ('pending', 'sent', 'failed')),
    attempt          INTEGER     NOT NULL DEFAULT 0,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    next_attempt_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    sent_at          TIMESTAMPTZ,
    last_error       TEXT
);

CREATE INDEX outbox_pending_ready_idx
    ON outbox (next_attempt_at) WHERE status = 'pending';

CREATE INDEX outbox_aggregate_idx
    ON outbox (aggregate_type, aggregate_id);
