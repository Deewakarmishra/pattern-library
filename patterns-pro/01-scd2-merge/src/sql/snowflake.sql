-- SCD-2 MERGE — Snowflake reference SQL for the example schema.
--
-- Two differences from Postgres:
--   1. IS DISTINCT FROM → NOT EQUAL_NULL(a, b). Snowflake supports
--      IS [ NOT ] DISTINCT FROM as of 2023, but EQUAL_NULL is
--      what the finance-etl portfolio uses and is more portable
--      backwards.
--   2. CURRENT_TIMESTAMP() has parens in Snowflake; without them
--      it works but generates a warning under some connectors.
--   3. COUNT(*) FILTER (...) → COUNT_IF(...). Same semantics.

UPDATE dim_customer AS tgt
SET effective_to = CURRENT_TIMESTAMP(),
    is_current = FALSE
FROM staging_customer AS src
WHERE tgt.customer_id = src.customer_id
  AND tgt.is_current = TRUE
  AND (
        NOT EQUAL_NULL(tgt.first_name, src.first_name)
     OR NOT EQUAL_NULL(tgt.last_name,  src.last_name)
     OR NOT EQUAL_NULL(tgt.email,      src.email)
     OR NOT EQUAL_NULL(tgt.risk_tier,  src.risk_tier)
  );

INSERT INTO dim_customer
    (customer_id, first_name, last_name, email, risk_tier,
     effective_from, effective_to, is_current)
SELECT
    src.customer_id, src.first_name, src.last_name, src.email, src.risk_tier,
    CURRENT_TIMESTAMP(), NULL, TRUE
FROM staging_customer AS src
WHERE NOT EXISTS (
    SELECT 1 FROM dim_customer AS tgt
    WHERE tgt.customer_id = src.customer_id
      AND tgt.is_current = TRUE
);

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
                  AND EQUAL_NULL(tgt.first_name, src.first_name)
                  AND EQUAL_NULL(tgt.last_name,  src.last_name)
                  AND EQUAL_NULL(tgt.email,      src.email)
                  AND EQUAL_NULL(tgt.risk_tier,  src.risk_tier)
            ) THEN 'unchanged'
            ELSE 'changed'
        END AS classification
    FROM staging_customer AS src
)
SELECT
    COUNT_IF(classification = 'new_entity') AS rows_inserted_new_entity,
    COUNT_IF(classification = 'changed')    AS rows_updated_existing_entity,
    COUNT_IF(classification = 'unchanged')  AS rows_unchanged
FROM classified;
