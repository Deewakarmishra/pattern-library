-- SCD-2 MERGE — Postgres 15+ reference SQL for the example schema.
--
-- These are the inlined-for-the-example-schema versions of what
-- src/sql_templates.py generates at runtime. Kept as a separate
-- file so sqlfluff / pgAdmin / any SQL-first tool can inspect them.
--
-- Schema assumption (see example/seed.sql):
--   dim_customer (customer_id, first_name, last_name, email,
--                 risk_tier, effective_from, effective_to, is_current)
--   staging_customer — same non-metadata columns as dim_customer.
--
-- Statement 1 — Close currently-active rows whose tracked columns
-- differ from what's in staging. Using IS DISTINCT FROM so NULL
-- transitions are detected.

UPDATE dim_customer AS tgt
SET effective_to = CURRENT_TIMESTAMP,
    is_current = FALSE
FROM staging_customer AS src
WHERE tgt.customer_id = src.customer_id
  AND tgt.is_current = TRUE
  AND (
        tgt.first_name IS DISTINCT FROM src.first_name
     OR tgt.last_name  IS DISTINCT FROM src.last_name
     OR tgt.email      IS DISTINCT FROM src.email
     OR tgt.risk_tier  IS DISTINCT FROM src.risk_tier
  );

-- Statement 2 — Insert one row per staged row that does NOT have a
-- currently-active dim row. Because statement 1 just closed the rows
-- that changed, this correctly inserts both new entities AND
-- new-versions-of-changed entities.

INSERT INTO dim_customer
    (customer_id, first_name, last_name, email, risk_tier,
     effective_from, effective_to, is_current)
SELECT
    src.customer_id, src.first_name, src.last_name, src.email, src.risk_tier,
    CURRENT_TIMESTAMP, NULL, TRUE
FROM staging_customer AS src
WHERE NOT EXISTS (
    SELECT 1 FROM dim_customer AS tgt
    WHERE tgt.customer_id = src.customer_id
      AND tgt.is_current = TRUE
);

-- Statement 3 — Classify each staged row for the return value. This
-- runs against the POST-merge state, so:
--   'new_entity' — no dim row at all (never happens if statement 2
--                  ran — this classification is for the "first-time
--                  load OR a bug" case where you want to see it).
--   'unchanged'  — a currently-active row matches all tracked cols
--                  (the idempotent-replay signal).
--   'changed'    — a currently-active row exists with different tracked
--                  cols (should NOT happen post-merge if statements 1+2
--                  ran correctly — this classification is a debugging
--                  hook: a nonzero count here means merge is broken).
--
-- If you're calling this from the Python loader, use the WITH-CTE
-- version emitted by src/sql_templates.py — it wraps this same logic
-- and returns one row with three columns.

WITH classified AS (
    SELECT
        CASE
            WHEN NOT EXISTS (
                SELECT 1 FROM dim_customer AS tgt
                WHERE tgt.customer_id = src.customer_id
            ) THEN 'new_entity'
            WHEN EXISTS (
                SELECT 1 FROM dim_customer AS tgt
                WHERE tgt.customer_id = src.customer_id
                  AND tgt.is_current = TRUE
                  AND tgt.first_name IS NOT DISTINCT FROM src.first_name
                  AND tgt.last_name  IS NOT DISTINCT FROM src.last_name
                  AND tgt.email      IS NOT DISTINCT FROM src.email
                  AND tgt.risk_tier  IS NOT DISTINCT FROM src.risk_tier
            ) THEN 'unchanged'
            ELSE 'changed'
        END AS classification
    FROM staging_customer AS src
)
SELECT
    COUNT(*) FILTER (WHERE classification = 'new_entity') AS rows_inserted_new_entity,
    COUNT(*) FILTER (WHERE classification = 'changed')    AS rows_updated_existing_entity,
    COUNT(*) FILTER (WHERE classification = 'unchanged')  AS rows_unchanged
FROM classified;
