-- Transactional Outbox — Postgres reference schema.
--
-- One row per event ever published. Grows monotonically; run
-- `DELETE FROM outbox WHERE status = 'sent' AND sent_at < now() - interval '30 days'`
-- on a nightly cron if size becomes an issue. Do NOT delete failed
-- rows automatically — those are your production incident audit.
--
-- Columns explained:
--   event_id           Client-generated UUID. UNIQUE — the writer
--                      is idempotent via ON CONFLICT DO NOTHING.
--   aggregate_type,
--   aggregate_id       Business identifiers so you can query "what
--                      events did we publish for invoice X?" without
--                      parsing payload JSON.
--   event_type         Discriminator (e.g. "InvoicePaid", "OrderShipped").
--   payload            JSONB. Consumers deserialize.
--   status             pending → sent | failed. No other states.
--   attempt            Incremented on each delivery try (success or fail).
--   created_at         When the transaction that inserted this event committed.
--   next_attempt_at    When the relay is allowed to retry. On insert,
--                      = created_at (deliver immediately on first poll).
--                      On retryable failure, = now() + backoff.
--   sent_at            When delivery succeeded. NULL until then.
--   last_error         Truncated error string from the last failed attempt.

CREATE TABLE IF NOT EXISTS outbox (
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

-- The relay's polling query does:
--   WHERE status = 'pending' AND next_attempt_at <= now()
--   ORDER BY created_at LIMIT N FOR UPDATE SKIP LOCKED
-- This partial index makes the polling query O(claimed batch size)
-- regardless of how many sent/failed rows are in the table.

CREATE INDEX IF NOT EXISTS outbox_pending_ready_idx
    ON outbox (next_attempt_at)
    WHERE status = 'pending';

-- Optional lookup index for "what did we publish for aggregate X?"
CREATE INDEX IF NOT EXISTS outbox_aggregate_idx
    ON outbox (aggregate_type, aggregate_id);
