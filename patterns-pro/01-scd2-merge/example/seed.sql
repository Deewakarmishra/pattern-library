-- Reference schema for the example. Also used by tests/conftest.py.
--
-- The tracked columns are: first_name, last_name, email, risk_tier.
-- If any of these change on a source row for an existing customer_id,
-- the loader closes the prior row and inserts a new one.
--
-- The passthrough column is: source_system. It's copied through on
-- insert but does NOT trigger a new SCD-2 row.

DROP TABLE IF EXISTS dim_customer;
DROP TABLE IF EXISTS staging_customer;

CREATE TABLE dim_customer (
    customer_sk    BIGSERIAL PRIMARY KEY,
    customer_id    TEXT        NOT NULL,
    first_name     TEXT,
    last_name      TEXT,
    email          TEXT,
    risk_tier      TEXT,
    source_system  TEXT,
    effective_from TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    effective_to   TIMESTAMPTZ,
    is_current     BOOLEAN     NOT NULL DEFAULT TRUE
);

CREATE INDEX dim_customer_natural_key_current_idx
    ON dim_customer (customer_id) WHERE is_current;

CREATE TABLE staging_customer (
    customer_id    TEXT NOT NULL,
    first_name     TEXT,
    last_name      TEXT,
    email          TEXT,
    risk_tier      TEXT,
    source_system  TEXT
);
