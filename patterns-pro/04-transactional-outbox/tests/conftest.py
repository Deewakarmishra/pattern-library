"""Test fixtures: ephemeral Postgres via docker-compose, schema per test.

Default DB is docker-compose Postgres from example/docker-compose.yml
(`docker compose up -d` first, then `pytest`). Override with
`PATTERN04_DB_URL` for CI or a locally-running Postgres.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine


DB_URL = os.environ.get(
    "PATTERN04_DB_URL",
    "postgresql+psycopg://outbox:outbox@localhost:55433/outbox",
)
SEED_SQL = Path(__file__).resolve().parent.parent / "example" / "seed.sql"


@pytest.fixture(scope="session")
def engine() -> Engine:
    return create_engine(DB_URL, future=True)


@pytest.fixture(autouse=True)
def _fresh_schema(engine: Engine) -> None:
    seed_sql = SEED_SQL.read_text()
    with engine.begin() as conn:
        for stmt in filter(None, (s.strip() for s in seed_sql.split(";"))):
            conn.execute(text(stmt))
