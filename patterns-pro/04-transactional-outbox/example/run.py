"""End-to-end demo of the transactional outbox.

Run with:
    docker compose -f example/docker-compose.yml up -d
    pip install -r requirements.txt
    PYTHONPATH=. python example/run.py

Walks through:
    Step 1 — Publish two invoice events in-transaction (writer).
    Step 2 — First relay poll delivers both to a fake HTTP consumer.
    Step 3 — Simulate a partner outage: consumer returns retryable.
             Relay applies backoff.
    Step 4 — Partner recovers; retry succeeds.
    Step 5 — Publish an event with a payload the consumer rejects
             (permanent failure) — parked as `failed`, never retried.

Prints the outbox table state after each step so you can see what
the pattern does.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

from sqlalchemy import create_engine, text

from src.outbox import (
    DeliveryResult,
    OutboxConfig,
    OutboxEvent,
    OutboxRelay,
    OutboxWriter,
)


DB_URL = "postgresql+psycopg://outbox:outbox@localhost:55433/outbox"
CFG = OutboxConfig(table="outbox", poll_batch_size=100, max_attempts=8, initial_backoff_seconds=1.0)


def _seed(conn) -> None:
    sql = (Path(__file__).parent / "seed.sql").read_text()
    for stmt in filter(None, (s.strip() for s in sql.split(";"))):
        conn.execute(text(stmt))


def _snapshot(engine) -> None:
    with engine.begin() as conn:
        rows = conn.execute(
            text(
                "SELECT event_id, event_type, status, attempt, "
                "COALESCE(last_error, '') AS last_error "
                "FROM outbox ORDER BY created_at"
            )
        ).mappings().all()
    for r in rows:
        err = f"  err='{r['last_error']}'" if r["last_error"] else ""
        print(f"  {r['event_id']:<12} {r['event_type']:<18} {r['status']:<8} attempt={r['attempt']}{err}")


def _make_consumer(bad_events: set[str], flaky_events: set[str]) -> Callable[[OutboxEvent], DeliveryResult]:
    call_counts: dict[str, int] = {}

    def deliver(event: OutboxEvent) -> DeliveryResult:
        call_counts[event.event_id] = call_counts.get(event.event_id, 0) + 1
        if event.event_id in bad_events:
            return DeliveryResult.permanent("payload rejected by consumer")
        if event.event_id in flaky_events and call_counts[event.event_id] == 1:
            return DeliveryResult.retryable("HTTP 503 from partner")
        return DeliveryResult.succeeded()

    return deliver


def main() -> None:
    engine = create_engine(DB_URL, future=True)
    with engine.begin() as conn:
        _seed(conn)

    writer = OutboxWriter(CFG)

    print("\n--- Step 1: publish two events transactionally ---")
    with engine.begin() as conn:
        conn.execute(
            text("INSERT INTO invoices (invoice_id, customer, cents) VALUES (:id, :c, :a)"),
            {"id": "INV001", "c": "Acme Co", "a": 12000},
        )
        writer.enqueue(
            conn,
            event_id="evt-INV001-paid",
            aggregate_type="invoice",
            aggregate_id="INV001",
            event_type="InvoicePaid",
            payload={"invoice_id": "INV001", "cents": 12000},
        )
        conn.execute(
            text("INSERT INTO invoices (invoice_id, customer, cents) VALUES (:id, :c, :a)"),
            {"id": "INV002", "c": "Beta LLC", "a": 8000},
        )
        writer.enqueue(
            conn,
            event_id="evt-INV002-paid",
            aggregate_type="invoice",
            aggregate_id="INV002",
            event_type="InvoicePaid",
            payload={"invoice_id": "INV002", "cents": 8000},
        )
    _snapshot(engine)

    print("\n--- Step 2: relay polls once, both delivered ---")
    happy_consumer = _make_consumer(bad_events=set(), flaky_events=set())
    processed = OutboxRelay(CFG, happy_consumer).poll_once(engine)
    print(f"  processed={processed}")
    _snapshot(engine)

    print("\n--- Step 3: publish a flaky event, first delivery fails-retryable ---")
    with engine.begin() as conn:
        writer.enqueue(
            conn,
            event_id="evt-INV003-paid",
            aggregate_type="invoice",
            aggregate_id="INV003",
            event_type="InvoicePaid",
            payload={"invoice_id": "INV003", "cents": 4200},
        )

    flaky_consumer = _make_consumer(bad_events=set(), flaky_events={"evt-INV003-paid"})
    processed = OutboxRelay(CFG, flaky_consumer).poll_once(engine)
    print(f"  processed={processed}  (should be 1, but marked pending w/ backoff)")
    _snapshot(engine)

    print("\n--- Step 4: relay polls again after backoff elapses ---")
    with engine.begin() as conn:
        conn.execute(text("UPDATE outbox SET next_attempt_at = CURRENT_TIMESTAMP WHERE status = 'pending'"))
    processed = OutboxRelay(CFG, flaky_consumer).poll_once(engine)
    print(f"  processed={processed}  (should be 1, now sent)")
    _snapshot(engine)

    print("\n--- Step 5: publish an event with a rejected payload ---")
    with engine.begin() as conn:
        writer.enqueue(
            conn,
            event_id="evt-INV004-paid",
            aggregate_type="invoice",
            aggregate_id="INV004",
            event_type="InvoicePaid",
            payload={"invoice_id": "INV004", "cents": -1},  # negative — consumer rejects
        )
    bad_consumer = _make_consumer(bad_events={"evt-INV004-paid"}, flaky_events=set())
    processed = OutboxRelay(CFG, bad_consumer).poll_once(engine)
    print(f"  processed={processed}  (parked as failed, never retries)")
    _snapshot(engine)


if __name__ == "__main__":
    main()
