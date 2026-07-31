"""SCD Type 2 loader — the reusable class you import in your pipeline.

The pattern in one paragraph: for each source row, if a currently-active
row in the target dimension exists AND any tracked column differs,
close the active row (set effective_to = now, is_current = false) AND
insert a new active row (effective_from = now, is_current = true). If
no active row exists, insert one. If an active row exists and no
tracked column differs, do nothing (this is the load-bearing
idempotency property).

The full correctness argument, including why staging + MERGE is
better than row-by-row UPDATE + INSERT, lives in ../README.md.

Portable across Postgres 15+ and Snowflake with a one-line dialect
switch. Uses SQLAlchemy Core for connection handling; no ORM. The
SQL itself is passed through as text so you can inspect the exact
statement issued (which you'll want in your EXPLAIN plan).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, Literal, Mapping, Sequence

from sqlalchemy import Connection, text

from .sql_templates import merge_sql_for_dialect

Dialect = Literal["postgres", "snowflake"]


@dataclass(frozen=True)
class Scd2Config:
    """The full description of one dimension load.

    Every field is intentional. Don't guess — if you're unsure what
    tracked_columns should be, read ../README.md § "How to adapt".
    """

    dimension_table: str
    """Target dimension table name, e.g. 'dim_customer'."""

    staging_table: str
    """Staging table name, e.g. 'staging_customer'. Truncated and
    reloaded on every run. Must have the same columns as the
    dimension table's non-metadata columns."""

    natural_key: str
    """Column identifying the same real-world entity across loads.
    Not the surrogate key. For a customer dim, this is 'customer_id'
    (the business ID), NOT 'customer_sk' (the surrogate)."""

    tracked_columns: Sequence[str]
    """Columns whose changes create a new SCD-2 row. Do NOT include
    the natural_key, the surrogate key, or the metadata columns
    (effective_from, effective_to, is_current). If a tracked column
    is nullable, the pattern handles NULL correctly — NULL is
    'different from' any non-NULL value AND 'equal to' another NULL."""

    passthrough_columns: Sequence[str] = field(default_factory=list)
    """Columns copied through on INSERT but NOT compared for change
    detection. Use for columns like 'source_system' or
    'source_row_hash' where you want the value in the dim but a
    change alone shouldn't create a new SCD-2 row."""

    dialect: Dialect = "postgres"
    """Which SQL dialect to emit. Postgres 15+ has MERGE; Snowflake
    always has. If you're on Postgres < 15, use the
    ../sql/postgres_pre15_fallback.sql variant (see README)."""


@dataclass(frozen=True)
class Scd2Result:
    """What the loader tells you happened.

    All three counts are load-bearing: pipeline observability wants
    all of them separately, not just a total. If total == 0 and
    the source had rows, that's the successful idempotent-replay
    case, not a bug."""

    rows_inserted_new_entity: int
    """Source rows that didn't exist in the dim before. New SCD-2 chain started."""

    rows_updated_existing_entity: int
    """Source rows whose entity existed but where a tracked column changed.
    The prior row was closed AND a new row was inserted. Counted once."""

    rows_unchanged: int
    """Source rows whose entity existed and no tracked column changed.
    No writes to the dim table. This is the idempotent-replay signal."""

    @property
    def total_source_rows(self) -> int:
        return (
            self.rows_inserted_new_entity
            + self.rows_updated_existing_entity
            + self.rows_unchanged
        )


class Scd2Loader:
    """Loads an SCD-2 dimension via staging + MERGE.

    Usage:
        cfg = Scd2Config(
            dimension_table="dim_customer",
            staging_table="staging_customer",
            natural_key="customer_id",
            tracked_columns=["first_name", "last_name", "email", "risk_tier"],
        )
        loader = Scd2Loader(cfg)
        with engine.begin() as conn:
            loader.stage(conn, source_rows)
            result = loader.merge(conn)
        print(result.rows_updated_existing_entity)

    The whole load is one transaction. If the MERGE fails midway,
    the staging table is left populated but no dim rows have changed
    — you can inspect the staging table to diagnose."""

    def __init__(self, config: Scd2Config) -> None:
        self._cfg = config

    def stage(
        self,
        conn: Connection,
        rows: Iterable[Mapping[str, object]],
    ) -> int:
        """Truncate-and-load the staging table.

        Truncate-and-load (not append) is deliberate: staging is a
        working table, not a history. Appending to it would silently
        double-count on re-run. See ../README.md § "Why truncate the
        staging table" for the full argument."""

        rows_list = list(rows)

        conn.execute(text(f"TRUNCATE TABLE {self._cfg.staging_table}"))

        if not rows_list:
            return 0

        columns = list(rows_list[0].keys())
        placeholders = ", ".join(f":{c}" for c in columns)
        col_list = ", ".join(columns)
        stmt = text(
            f"INSERT INTO {self._cfg.staging_table} ({col_list}) VALUES ({placeholders})"
        )
        conn.execute(stmt, rows_list)
        return len(rows_list)

    def merge(self, conn: Connection) -> Scd2Result:
        """Apply the staged rows to the dimension using SCD-2 semantics.

        Emits three separate SQL statements in order:
          1. Classify each source row against the *current* dim state
             (new_entity / changed / unchanged). Runs FIRST — after any
             mutation, every source row would have a matching current
             dim row and misclassify as 'unchanged'.
          2. Detect + close prior rows (UPDATE ... WHERE any tracked column differs)
          3. Insert new rows for changed entities AND new entities

        Each statement is idempotent on its own AND the sequence is
        idempotent as a whole: re-running immediately after a successful
        run produces rows_unchanged = total_source_rows and zero writes."""

        sqls = merge_sql_for_dialect(self._cfg)

        counts_row = conn.execute(text(sqls.count_result)).one()
        conn.execute(text(sqls.close_stale_current_rows))
        conn.execute(text(sqls.insert_new_and_changed_rows))

        return Scd2Result(
            rows_inserted_new_entity=counts_row.rows_inserted_new_entity,
            rows_updated_existing_entity=counts_row.rows_updated_existing_entity,
            rows_unchanged=counts_row.rows_unchanged,
        )
