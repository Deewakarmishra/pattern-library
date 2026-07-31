# ADR — SCD-2 MERGE (idempotent UPSERT)

**Status:** Adopted (pattern-01, v1.0).
**Extracted from:** [multi-source-finance-etl](https://github.com/Deewakarmishra/multi-source-finance-etl) — `src/finance_etl/load/snowflake_loader.py`.

## Context

Analytics-grade dimensions (`dim_customer`, `dim_account`, `dim_product`) need to preserve history: when a business attribute changes, both the *before* and *after* state must remain queryable at their respective points in time. This is Kimball's Slowly-Changing Dimension Type 2.

The batch loader runs on a schedule (often hourly or daily) and re-processes overlapping windows on retry. It must therefore be idempotent: replaying the same source rows must not produce duplicate history rows.

The dominant, cross-dialect way to implement this on modern warehouses is a **staging table + MERGE**. Every serious warehouse (Postgres 15+, Snowflake, BigQuery, Redshift, Databricks) supports either `MERGE` directly or the `UPDATE ... FROM` + `INSERT ... WHERE NOT EXISTS` decomposition of it.

## Decision

Implement SCD-2 as **exactly three statements** run in one transaction:

1. **Close currently-active rows whose tracked columns differ from staging.**
   Set `effective_to = CURRENT_TIMESTAMP` and `is_current = FALSE`.
2. **Insert one row per staged row that has no currently-active dim row.**
   Since statement 1 just closed the rows that changed, this correctly inserts *both* brand-new entities *and* new-versions-of-changed entities.
3. **Classify each staged row for the return value** (new / changed / unchanged), so callers get observable counts without a second scan.

Comparisons use `IS DISTINCT FROM` (Postgres) / `EQUAL_NULL` (Snowflake). Not `=`. See tradeoffs below.

Only *tracked* columns can trigger a new dim row. *Passthrough* columns (like `source_system`, `ingested_at`) are copied on insert but ignored on comparison.

The staging table is truncated and reloaded per batch. This is deliberately dumb — no incremental CDC state to manage, no watermarks to persist. If the batch is too large to fit in one MERGE, the caller pages it into multiple batches; the pattern remains the same.

## Why not the alternatives

- **`MERGE ... WHEN MATCHED THEN UPDATE / WHEN NOT MATCHED THEN INSERT`** in one statement. Cleaner-looking, but you cannot both *update the old row* AND *insert the new row* for the same source row from one MERGE — MERGE matches each source row against at most one action. So SCD-2 always requires either two statements, or a WHEN MATCHED that only closes + a follow-up INSERT. The three-statement version is easier to reason about and is what the finance-etl portfolio project shipped after two rewrites.
- **App-side diff, then targeted `UPDATE` / `INSERT`.** Requires reading the current dim into memory. Fine for small dimensions; falls over at millions of rows. The MERGE version pushes the work to the warehouse where it belongs.
- **ORM `session.merge()`.** Not the same operation. ORM `merge` is single-row upsert-by-primary-key; it has no concept of "close prior row, open new row." Trying to use it here is a common misdiagnosis.
- **`ON CONFLICT DO UPDATE`.** Overwrites in place. Destroys history. That is SCD Type 1, not Type 2 — a legitimate pattern but a different one.

## The single most common correctness bug

Using `=` instead of `IS DISTINCT FROM` for the change comparison. On Postgres and Snowflake, `NULL = NULL` is `NULL` (not `TRUE`), and `NULL != anything` is `NULL` (not `TRUE`). So the naive:

```sql
WHERE tgt.email != src.email  -- WRONG
```

fails to detect `NULL → 'ada@x.io'`, and also fails to detect `'ada@x.io' → NULL`. Real production data has NULLs. The pattern must use NULL-safe equality (`IS DISTINCT FROM` / `EQUAL_NULL`) everywhere — the finance-etl project shipped this bug in v0.1, caught it two weeks in via a customer report, and rewrote the loader as v0.2 with the current comparison operators. That rewrite is the ADR you are reading.

The test suite in `tests/test_pattern.py` has explicit `test_null_to_value_is_a_change` / `test_value_to_null_is_a_change` / `test_null_to_null_is_unchanged` cases. If you fork the loader, keep those tests. They are the guard rail.

## Consequences

**Positive.**
- Idempotent by construction — replaying is a no-op signalled clearly in the returned counts.
- Dialect-portable — the same Python loader emits Postgres 15+ or Snowflake SQL via a dialect switch. Both dialects are tested; BigQuery and Redshift adapt in <20 LOC.
- Observable — the third statement returns row-level counts, so operators can graph new/changed/unchanged over time and alert on anomalies (e.g., a huge changed-count spike usually means an upstream ID re-hash).
- No app-side state — the loader is a pure function of `(dim_state, staging_state)`.

**Negative.**
- All staged rows are compared against dim on every run. Cheap enough at millions of rows; if you need billions, partition by natural-key hash and MERGE partition-at-a-time.
- The three statements run inside one transaction. Long transactions on hot dims can cause vacuum bloat on Postgres. Mitigation: batch the staging load into windows of ≤100K rows and commit between windows.
- The partial index `(natural_key) WHERE is_current` is required to keep statements 1 and 2 fast at scale. Adding it retroactively on a large table takes minutes and needs `CREATE INDEX CONCURRENTLY`.

## What NOT to change if you fork this

- The comparison operator. See "single most common correctness bug" above.
- The three-statement structure. Collapsing to a single MERGE either loses idempotency observability, or breaks on dialects without full MERGE semantics.
- The rule that passthrough columns cannot trigger new dim rows. If you want a column to trigger new rows, add it to `tracked_columns`; do not sneak it into a metadata bucket.

## Provenance

Original implementation: `multi-source-finance-etl/src/finance_etl/load/snowflake_loader.py`, distilled here into a schema-agnostic template driven by `Scd2Config`. The finance-etl version handles additional concerns (audit table, per-batch metrics emission, retry-on-lock) that a pattern-library template deliberately omits — a buyer's app is the right place for those.
