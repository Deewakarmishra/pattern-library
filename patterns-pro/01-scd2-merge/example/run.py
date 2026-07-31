"""End-to-end demo of the SCD-2 loader.

Run with:
    docker compose -f example/docker-compose.yml up -d
    pip install -r requirements.txt
    PYTHONPATH=. python example/run.py

Walks through five scenarios:
    1. First-time load of three customers.
    2. Re-run with the SAME data — proves idempotency.
    3. One customer's email changed — one row updated.
    4. A new customer added — one row inserted.
    5. Re-run everything from step 4 — proves stability.

Prints the Scd2Result after each step so you can see the counts.
"""

from __future__ import annotations

from pathlib import Path
from typing import Mapping

from sqlalchemy import create_engine, text

from src.loader import Scd2Config, Scd2Loader


DB_URL = "postgresql+psycopg://scd2:scd2@localhost:55432/scd2"

CFG = Scd2Config(
    dimension_table="dim_customer",
    staging_table="staging_customer",
    natural_key="customer_id",
    tracked_columns=("first_name", "last_name", "email", "risk_tier"),
    passthrough_columns=("source_system",),
    dialect="postgres",
)


def _seed(conn) -> None:
    seed_sql = (Path(__file__).parent / "seed.sql").read_text()
    for stmt in filter(None, (s.strip() for s in seed_sql.split(";"))):
        conn.execute(text(stmt))


def _dim_snapshot(conn) -> list[Mapping[str, object]]:
    rows = conn.execute(
        text(
            "SELECT customer_id, first_name, last_name, email, risk_tier, "
            "is_current, effective_from, effective_to "
            "FROM dim_customer ORDER BY customer_id, effective_from"
        )
    ).mappings().all()
    return [dict(r) for r in rows]


def _step(label: str, conn, loader: Scd2Loader, rows) -> None:
    print(f"\n--- {label} ---")
    loader.stage(conn, rows)
    result = loader.merge(conn)
    print(
        f"  new={result.rows_inserted_new_entity}  "
        f"changed={result.rows_updated_existing_entity}  "
        f"unchanged={result.rows_unchanged}  "
        f"total_source={result.total_source_rows}"
    )
    print("  dim_customer:")
    for r in _dim_snapshot(conn):
        marker = "*" if r["is_current"] else " "
        print(
            f"    {marker} {r['customer_id']:<8} {r['first_name']:<10} "
            f"{r['email']:<25} tier={r['risk_tier']:<8} "
            f"from={r['effective_from'].isoformat(timespec='seconds')}"
        )


def main() -> None:
    engine = create_engine(DB_URL, future=True)
    loader = Scd2Loader(CFG)

    with engine.begin() as conn:
        _seed(conn)

    v1 = [
        {"customer_id": "C001", "first_name": "Ada",   "last_name": "Lovelace",  "email": "ada@analytical.eng",  "risk_tier": "low",    "source_system": "crm"},
        {"customer_id": "C002", "first_name": "Alan",  "last_name": "Turing",    "email": "alan@bletchley.uk",   "risk_tier": "medium", "source_system": "crm"},
        {"customer_id": "C003", "first_name": "Grace", "last_name": "Hopper",    "email": "grace@cobol.us",      "risk_tier": "low",    "source_system": "crm"},
    ]

    with engine.begin() as conn:
        _step("Step 1: first-time load", conn, loader, v1)

    with engine.begin() as conn:
        _step("Step 2: replay same data (idempotent)", conn, loader, v1)

    v3 = [
        {"customer_id": "C001", "first_name": "Ada",   "last_name": "Lovelace",  "email": "ada@analytical.eng",  "risk_tier": "low",    "source_system": "crm"},
        {"customer_id": "C002", "first_name": "Alan",  "last_name": "Turing",    "email": "alan.turing@gov.uk",  "risk_tier": "medium", "source_system": "crm"},
        {"customer_id": "C003", "first_name": "Grace", "last_name": "Hopper",    "email": "grace@cobol.us",      "risk_tier": "low",    "source_system": "crm"},
    ]
    with engine.begin() as conn:
        _step("Step 3: C002 email changed", conn, loader, v3)

    v4 = v3 + [
        {"customer_id": "C004", "first_name": "Katherine", "last_name": "Johnson", "email": "katherine@nasa.gov", "risk_tier": "low", "source_system": "crm"},
    ]
    with engine.begin() as conn:
        _step("Step 4: added C004", conn, loader, v4)

    with engine.begin() as conn:
        _step("Step 5: replay step-4 data (idempotent again)", conn, loader, v4)


if __name__ == "__main__":
    main()
