# Pattern 01 — SCD-2 MERGE (idempotent UPSERT)

Preserve history on a dimension table when business attributes change, using a staging table + three-statement MERGE. Postgres 15+ and Snowflake supported out of the box; adapts to BigQuery, Redshift, and Databricks in under 20 lines.

## What you get

- `src/loader.py` — a small, dependency-light Python class (`Scd2Loader`) that stages rows, executes the three-statement MERGE, and returns observable counts.
- `src/sql_templates.py` — dialect-aware SQL builder. Emits Postgres or Snowflake at construction time.
- `src/sql/postgres.sql`, `src/sql/snowflake.sql` — inlined reference SQL for the example schema, kept human-readable so `sqlfluff` / `pgAdmin` / any SQL-first tool can inspect them.
- `example/` — runnable demo: `docker compose up -d`, then `python example/run.py`, and you'll see history accumulate across five steps (first load → replay → change → add → replay).
- `tests/` — 9 pytest cases pinning down the load-bearing properties (idempotency, NULL handling, mixed-batch classification).
- `ADR.md` — the *why* of every non-obvious choice, including the single most common correctness bug in this pattern and how the tests guard against it.

## When to use this pattern

- You have a dimension table (`dim_customer`, `dim_account`, `dim_product`, `dim_practitioner`, whatever your business is) where consumers need to query "what did this row look like at time T."
- Your source system is a batch pull or a periodic export — not an event stream. If it *is* an event stream and you already have a CDC pipeline, that's a different pattern (queued: `patterns/09-cdc-dimension-hydration/`).
- Retries and re-runs are a fact of life and must not corrupt history.
- You control the dimension schema (or can add `effective_from` / `effective_to` / `is_current` to it).

## When NOT to use this pattern

- You want SCD Type 1 (overwrite in place). Use `INSERT ... ON CONFLICT DO UPDATE` instead. Simpler, no `is_current` bookkeeping.
- You want SCD Type 6 (hybrid — current + prior + history). This pattern is the foundation, but you'll need to add a `current_*` mirror-column set that's kept up to date on every close. Ask us via email if you need help extending.
- You're at billions of rows per batch on a single dim. This pattern works up to ~100M dim rows without special care; beyond that, partition by natural-key hash and MERGE partition-at-a-time.

## How it works (30-second version)

Three statements, one transaction:

```
1. UPDATE  dim_current_rows  SET effective_to = now, is_current = false
   WHERE   any tracked column differs from staging
           (using IS DISTINCT FROM — NULL-safe)

2. INSERT  every staged row that has no currently-active dim row
           (which includes both new entities and new versions of changed ones)

3. SELECT  classification counts (new / changed / unchanged)
```

That's it. See [`ADR.md`](ADR.md) for the *why* of every piece, including the single correctness bug that will bite you if you use `=` instead of `IS DISTINCT FROM`.

## How to adapt it to your schema

Three inputs to `Scd2Config`:

```python
from src.loader import Scd2Config, Scd2Loader

cfg = Scd2Config(
    dimension_table="dim_practitioner",
    staging_table="staging_practitioner",
    natural_key="npi",
    tracked_columns=("first_name", "last_name", "specialty", "practice_id"),
    passthrough_columns=("source_system", "ingested_at"),
    dialect="postgres",  # or "snowflake"
)
loader = Scd2Loader(cfg)
```

Then in your ETL:

```python
with engine.begin() as conn:
    loader.stage(conn, source_rows)  # iterable of dicts
    result = loader.merge(conn)
    metrics.gauge("scd2.new",       result.rows_inserted_new_entity)
    metrics.gauge("scd2.changed",   result.rows_updated_existing_entity)
    metrics.gauge("scd2.unchanged", result.rows_unchanged)
```

Your dim table must have `effective_from TIMESTAMPTZ`, `effective_to TIMESTAMPTZ NULL`, `is_current BOOLEAN`. Everything else — column names, primary key type, additional metadata columns — is yours.

## Tradeoffs

| For | Against |
|---|---|
| Idempotent by construction; replay is safe | All staged rows are compared against dim on every run |
| Dialect-portable via one config switch | Requires a `(natural_key) WHERE is_current` partial index for scale |
| Returns row-level counts for observability | Three-statement transaction can bloat vacuum on hot Postgres dims |
| No app-side state; pure function of `(dim, staging)` | Assumes you can truncate + rewrite staging each batch |

## Try it in 90 seconds

```
docker compose -f example/docker-compose.yml up -d
pip install -r requirements.txt
PYTHONPATH=. python example/run.py
```

You'll see five steps of a customer dimension evolve, with counts after each.

To run the tests:

```
PYTHONPATH=. pytest tests/ -v
```

## Provenance

Distilled from `multi-source-finance-etl/src/finance_etl/load/snowflake_loader.py` (portfolio repo). That version handles additional production concerns — audit-table writes, per-batch metrics emission, retry-on-lock, DBT integration — that a template deliberately omits. Your app is the right place for those.

See [`ADR.md`](ADR.md) for the full extraction rationale and the correctness bug that motivated v0.2 of the original.

## License

Commercial per-buyer license. See [`../../LICENSE`](../../LICENSE) at the library root. TL;DR: you may use, modify, and embed this in your company's internal products. You may not redistribute the pattern folder itself as a standalone product.
