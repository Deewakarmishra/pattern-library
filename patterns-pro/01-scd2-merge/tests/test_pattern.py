"""Behavior tests for the SCD-2 loader.

The important properties, in the order they matter for production:

    1. Idempotent replay — the SAME source data twice produces zero
       new/changed rows on the second run.
    2. Late-arriving updates — a change on an existing entity closes
       the prior row and opens a new one.
    3. New entities — a customer_id never seen becomes one new row.
    4. NULL handling — NULL → non-NULL, non-NULL → NULL, and NULL →
       NULL are all classified correctly (`IS DISTINCT FROM`, not `=`).
    5. Zero-row source — empty staging is a no-op, not a crash.
    6. Passthrough columns don't trigger updates.
"""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.engine import Engine

from src.loader import Scd2Config, Scd2Loader


CFG = Scd2Config(
    dimension_table="dim_customer",
    staging_table="staging_customer",
    natural_key="customer_id",
    tracked_columns=("first_name", "last_name", "email", "risk_tier"),
    passthrough_columns=("source_system",),
    dialect="postgres",
)

ROW_A = {"customer_id": "C001", "first_name": "Ada", "last_name": "Lovelace", "email": "ada@analytical.eng", "risk_tier": "low", "source_system": "crm"}
ROW_B = {"customer_id": "C002", "first_name": "Alan", "last_name": "Turing", "email": "alan@bletchley.uk", "risk_tier": "medium", "source_system": "crm"}


def _row_count(engine: Engine, where: str = "TRUE") -> int:
    with engine.begin() as conn:
        return conn.execute(text(f"SELECT COUNT(*) FROM dim_customer WHERE {where}")).scalar_one()


def _run(engine: Engine, rows) -> "Scd2Result":
    loader = Scd2Loader(CFG)
    with engine.begin() as conn:
        loader.stage(conn, rows)
        return loader.merge(conn)


def test_first_load_inserts_new_entities(engine: Engine) -> None:
    r = _run(engine, [ROW_A, ROW_B])
    assert r.rows_inserted_new_entity == 2
    assert r.rows_updated_existing_entity == 0
    assert r.rows_unchanged == 0
    assert _row_count(engine, "is_current") == 2


def test_replay_is_idempotent(engine: Engine) -> None:
    _run(engine, [ROW_A, ROW_B])
    r = _run(engine, [ROW_A, ROW_B])
    assert r.rows_inserted_new_entity == 0
    assert r.rows_updated_existing_entity == 0
    assert r.rows_unchanged == 2
    assert _row_count(engine, "TRUE") == 2, "no extra rows on replay"


def test_changed_tracked_column_closes_and_opens(engine: Engine) -> None:
    _run(engine, [ROW_A])
    changed = {**ROW_A, "email": "ada.lovelace@new-domain.io"}
    r = _run(engine, [changed])
    assert r.rows_inserted_new_entity == 0
    assert r.rows_updated_existing_entity == 1
    assert _row_count(engine, "customer_id = 'C001'") == 2
    assert _row_count(engine, "customer_id = 'C001' AND is_current") == 1


def test_null_to_value_is_a_change(engine: Engine) -> None:
    baseline = {**ROW_A, "risk_tier": None}
    _run(engine, [baseline])
    filled = {**ROW_A, "risk_tier": "low"}
    r = _run(engine, [filled])
    assert r.rows_updated_existing_entity == 1, "NULL → 'low' must be a change"


def test_value_to_null_is_a_change(engine: Engine) -> None:
    _run(engine, [ROW_A])
    nulled = {**ROW_A, "risk_tier": None}
    r = _run(engine, [nulled])
    assert r.rows_updated_existing_entity == 1, "'low' → NULL must be a change"


def test_null_to_null_is_unchanged(engine: Engine) -> None:
    baseline = {**ROW_A, "risk_tier": None}
    _run(engine, [baseline])
    r = _run(engine, [baseline])
    assert r.rows_unchanged == 1, "NULL → NULL must NOT be a change"


def test_passthrough_column_change_does_not_trigger_update(engine: Engine) -> None:
    _run(engine, [ROW_A])
    diff_passthrough = {**ROW_A, "source_system": "warehouse"}
    r = _run(engine, [diff_passthrough])
    assert r.rows_updated_existing_entity == 0
    assert r.rows_unchanged == 1


def test_empty_source_is_noop(engine: Engine) -> None:
    _run(engine, [ROW_A])
    r = _run(engine, [])
    assert r.total_source_rows == 0
    assert _row_count(engine, "TRUE") == 1


def test_mixed_new_changed_unchanged(engine: Engine) -> None:
    _run(engine, [ROW_A, ROW_B])
    changed_a = {**ROW_A, "email": "ada@new.io"}
    new_c = {"customer_id": "C003", "first_name": "Grace", "last_name": "Hopper", "email": "grace@cobol.us", "risk_tier": "low", "source_system": "crm"}
    r = _run(engine, [changed_a, ROW_B, new_c])
    assert r.rows_inserted_new_entity == 1
    assert r.rows_updated_existing_entity == 1
    assert r.rows_unchanged == 1
