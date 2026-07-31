"""SQL templates for the SCD-2 loader, one variant per dialect.

The three SQL statements the loader emits, generated from a Scd2Config.
Kept as string builders (not raw SQL files) because the column list is
config-driven — inlining an f-string is safer than a runtime
find-and-replace on a .sql file.

If you prefer raw .sql files (for use with tools like sqlfluff), see
../sql/postgres.sql and ../sql/snowflake.sql — they're the same SQL
with the config values inlined for the example schema.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .loader import Scd2Config


@dataclass(frozen=True)
class Scd2Sqls:
    """Three SQL statements the loader emits.

    Execution order is load-bearing: `count_result` MUST run first,
    against the pre-mutation dim state. After `close_stale_current_rows`
    and `insert_new_and_changed_rows` run, every source row has a
    matching current dim row whose tracked columns equal the source,
    and every row would misclassify as 'unchanged'. See loader.merge()."""

    close_stale_current_rows: str
    insert_new_and_changed_rows: str
    count_result: str


def merge_sql_for_dialect(cfg: "Scd2Config") -> Scd2Sqls:
    if cfg.dialect == "postgres":
        return _postgres_sql(cfg)
    if cfg.dialect == "snowflake":
        return _snowflake_sql(cfg)
    raise ValueError(f"Unsupported dialect: {cfg.dialect}")


def _distinct_predicate(tgt_alias: str, src_alias: str, columns: list[str]) -> str:
    """Build a predicate that's true when any tracked column differs.

    Uses IS DISTINCT FROM (Postgres) or its equivalent to handle NULLs
    correctly. Without this, `col_a <> col_b` returns NULL when either
    side is NULL, and a WHERE clause treating NULL as false silently
    misses updates from NULL → value transitions.

    This is the single most common correctness bug in SCD-2
    implementations. See ../README.md § "The NULL problem"."""
    parts = [
        f"{tgt_alias}.{c} IS DISTINCT FROM {src_alias}.{c}" for c in columns
    ]
    return " OR ".join(parts)


def _postgres_sql(cfg: "Scd2Config") -> Scd2Sqls:
    tracked = list(cfg.tracked_columns)
    passthrough = list(cfg.passthrough_columns)
    all_cols = [cfg.natural_key, *tracked, *passthrough]
    all_cols_csv = ", ".join(all_cols)
    src_cols_csv = ", ".join(f"src.{c}" for c in all_cols)

    tracked_distinct = _distinct_predicate("tgt", "src", tracked)

    close_stale_current_rows = f"""
        UPDATE {cfg.dimension_table} AS tgt
        SET effective_to = CURRENT_TIMESTAMP,
            is_current = FALSE
        FROM {cfg.staging_table} AS src
        WHERE tgt.{cfg.natural_key} = src.{cfg.natural_key}
          AND tgt.is_current = TRUE
          AND ({tracked_distinct})
    """.strip()

    insert_new_and_changed_rows = f"""
        INSERT INTO {cfg.dimension_table}
            ({all_cols_csv}, effective_from, effective_to, is_current)
        SELECT {src_cols_csv}, CURRENT_TIMESTAMP, NULL, TRUE
        FROM {cfg.staging_table} AS src
        WHERE NOT EXISTS (
            SELECT 1 FROM {cfg.dimension_table} AS tgt
            WHERE tgt.{cfg.natural_key} = src.{cfg.natural_key}
              AND tgt.is_current = TRUE
        )
    """.strip()

    tracked_equal = " AND ".join(
        f"tgt.{c} IS NOT DISTINCT FROM src.{c}" for c in tracked
    )
    count_result = f"""
        WITH classified AS (
            SELECT
                CASE
                    WHEN NOT EXISTS (
                        SELECT 1 FROM {cfg.dimension_table} AS tgt
                        WHERE tgt.{cfg.natural_key} = src.{cfg.natural_key}
                    ) THEN 'new_entity'
                    WHEN EXISTS (
                        SELECT 1 FROM {cfg.dimension_table} AS tgt
                        WHERE tgt.{cfg.natural_key} = src.{cfg.natural_key}
                          AND tgt.is_current = TRUE
                          AND ({tracked_equal})
                    ) THEN 'unchanged'
                    ELSE 'changed'
                END AS classification
            FROM {cfg.staging_table} AS src
        )
        SELECT
            COUNT(*) FILTER (WHERE classification = 'new_entity') AS rows_inserted_new_entity,
            COUNT(*) FILTER (WHERE classification = 'changed')    AS rows_updated_existing_entity,
            COUNT(*) FILTER (WHERE classification = 'unchanged')  AS rows_unchanged
        FROM classified
    """.strip()

    return Scd2Sqls(
        close_stale_current_rows=close_stale_current_rows,
        insert_new_and_changed_rows=insert_new_and_changed_rows,
        count_result=count_result,
    )


def _snowflake_sql(cfg: "Scd2Config") -> Scd2Sqls:
    tracked = list(cfg.tracked_columns)
    passthrough = list(cfg.passthrough_columns)
    all_cols = [cfg.natural_key, *tracked, *passthrough]
    all_cols_csv = ", ".join(all_cols)
    src_cols_csv = ", ".join(f"src.{c}" for c in all_cols)

    tracked_distinct = " OR ".join(
        f"NOT EQUAL_NULL(tgt.{c}, src.{c})" for c in tracked
    )

    close_stale_current_rows = f"""
        UPDATE {cfg.dimension_table} AS tgt
        SET effective_to = CURRENT_TIMESTAMP(),
            is_current = FALSE
        FROM {cfg.staging_table} AS src
        WHERE tgt.{cfg.natural_key} = src.{cfg.natural_key}
          AND tgt.is_current = TRUE
          AND ({tracked_distinct})
    """.strip()

    insert_new_and_changed_rows = f"""
        INSERT INTO {cfg.dimension_table}
            ({all_cols_csv}, effective_from, effective_to, is_current)
        SELECT {src_cols_csv}, CURRENT_TIMESTAMP(), NULL, TRUE
        FROM {cfg.staging_table} AS src
        WHERE NOT EXISTS (
            SELECT 1 FROM {cfg.dimension_table} AS tgt
            WHERE tgt.{cfg.natural_key} = src.{cfg.natural_key}
              AND tgt.is_current = TRUE
        )
    """.strip()

    tracked_equal = " AND ".join(
        f"EQUAL_NULL(tgt.{c}, src.{c})" for c in tracked
    )
    count_result = f"""
        WITH classified AS (
            SELECT
                CASE
                    WHEN NOT EXISTS (
                        SELECT 1 FROM {cfg.dimension_table} AS tgt
                        WHERE tgt.{cfg.natural_key} = src.{cfg.natural_key}
                    ) THEN 'new_entity'
                    WHEN EXISTS (
                        SELECT 1 FROM {cfg.dimension_table} AS tgt
                        WHERE tgt.{cfg.natural_key} = src.{cfg.natural_key}
                          AND tgt.is_current = TRUE
                          AND ({tracked_equal})
                    ) THEN 'unchanged'
                    ELSE 'changed'
                END AS classification
            FROM {cfg.staging_table} AS src
        )
        SELECT
            COUNT_IF(classification = 'new_entity') AS rows_inserted_new_entity,
            COUNT_IF(classification = 'changed')    AS rows_updated_existing_entity,
            COUNT_IF(classification = 'unchanged')  AS rows_unchanged
        FROM classified
    """.strip()

    return Scd2Sqls(
        close_stale_current_rows=close_stale_current_rows,
        insert_new_and_changed_rows=insert_new_and_changed_rows,
        count_result=count_result,
    )
