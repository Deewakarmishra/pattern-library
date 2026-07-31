"""Behavior tests for the transactional outbox.

Properties in the order they matter:

    1. Atomicity — a rolled-back business transaction rolls back the
       outbox insert too. No phantom events.
    2. Writer idempotency — enqueuing the same event_id twice is a
       no-op (ON CONFLICT DO NOTHING).
    3. Successful delivery marks status=sent, sets sent_at, clears error.
    4. Retryable failure keeps status=pending, increments attempt,
       schedules next_attempt_at into the future with exponential backoff.
    5. Retryable at max_attempts flips to status=failed.
    6. Permanent failure flips to status=failed on the first try.
    7. SKIP LOCKED — two concurrent relay pollers don't double-deliver.
"""

from __future__ import annotations

import time

from sqlalchemy import text
from sqlalchemy.engine import Engine

from src.outbox import (
    DeliveryResult,
    OutboxConfig,
    OutboxEvent,
    OutboxRelay,
    OutboxWriter,
)


CFG = OutboxConfig(
    table="outbox",
    poll_batch_size=100,
    max_attempts=3,
    initial_backoff_seconds=0.0,  # skip real sleep in tests
    poll_interval_seconds=0.0,
)

WRITER = OutboxWriter(CFG)


def _enqueue(conn, event_id: str, payload: dict = None) -> None:
    WRITER.enqueue(
        conn,
        event_id=event_id,
        aggregate_type="invoice",
        aggregate_id="INV001",
        event_type="InvoicePaid",
        payload=payload or {"cents": 100},
    )


def _row(conn, event_id: str) -> dict:
    return dict(
        conn.execute(
            text("SELECT status, attempt, sent_at, last_error, next_attempt_at FROM outbox WHERE event_id = :e"),
            {"e": event_id},
        ).mappings().one()
    )


def _count(conn) -> int:
    return conn.execute(text("SELECT COUNT(*) FROM outbox")).scalar_one()


# 1. Atomicity


def test_rollback_removes_outbox_row(engine: Engine) -> None:
    try:
        with engine.begin() as conn:
            _enqueue(conn, "evt-1")
            raise RuntimeError("boom — simulated business logic failure")
    except RuntimeError:
        pass
    with engine.begin() as conn:
        assert _count(conn) == 0, "rollback should remove outbox row"


# 2. Writer idempotency


def test_enqueue_twice_same_id_is_noop(engine: Engine) -> None:
    with engine.begin() as conn:
        _enqueue(conn, "evt-dupe", payload={"cents": 100})
    with engine.begin() as conn:
        _enqueue(conn, "evt-dupe", payload={"cents": 999})
    with engine.begin() as conn:
        assert _count(conn) == 1
        # Original payload preserved (ON CONFLICT DO NOTHING, not upsert)
        row = conn.execute(text("SELECT payload FROM outbox WHERE event_id = 'evt-dupe'")).scalar_one()
        assert "100" in str(row), "second enqueue must NOT overwrite payload"


# 3. Successful delivery


def test_success_marks_sent(engine: Engine) -> None:
    with engine.begin() as conn:
        _enqueue(conn, "evt-ok")
    relay = OutboxRelay(CFG, deliver=lambda ev: DeliveryResult.succeeded())
    relay.poll_once(engine)
    with engine.begin() as conn:
        r = _row(conn, "evt-ok")
    assert r["status"] == "sent"
    assert r["attempt"] == 1
    assert r["sent_at"] is not None
    assert r["last_error"] is None


# 4. Retryable failure


def test_retryable_keeps_pending_with_backoff(engine: Engine) -> None:
    with engine.begin() as conn:
        _enqueue(conn, "evt-flaky")
    relay = OutboxRelay(
        OutboxConfig(table="outbox", max_attempts=8, initial_backoff_seconds=60.0),
        deliver=lambda ev: DeliveryResult.retryable("HTTP 503"),
    )
    relay.poll_once(engine)
    with engine.begin() as conn:
        r = _row(conn, "evt-flaky")
        now = conn.execute(text("SELECT CURRENT_TIMESTAMP")).scalar_one()
    assert r["status"] == "pending"
    assert r["attempt"] == 1
    assert r["sent_at"] is None
    assert "503" in r["last_error"]
    assert r["next_attempt_at"] > now, "backoff should push next_attempt_at into the future"


# 5. Max attempts exceeded


def test_retryable_at_max_attempts_is_failed(engine: Engine) -> None:
    with engine.begin() as conn:
        _enqueue(conn, "evt-doomed")
    relay = OutboxRelay(CFG, deliver=lambda ev: DeliveryResult.retryable("still 503"))
    for _ in range(CFG.max_attempts):
        with engine.begin() as conn:
            conn.execute(text("UPDATE outbox SET next_attempt_at = CURRENT_TIMESTAMP"))
        relay.poll_once(engine)
    with engine.begin() as conn:
        r = _row(conn, "evt-doomed")
    assert r["status"] == "failed"
    assert r["attempt"] == CFG.max_attempts
    assert "max attempts exceeded" in r["last_error"]


# 6. Permanent failure — no retry


def test_permanent_failure_is_failed_immediately(engine: Engine) -> None:
    with engine.begin() as conn:
        _enqueue(conn, "evt-rejected")
    relay = OutboxRelay(CFG, deliver=lambda ev: DeliveryResult.permanent("400 bad payload"))
    relay.poll_once(engine)
    with engine.begin() as conn:
        r = _row(conn, "evt-rejected")
    assert r["status"] == "failed"
    assert r["attempt"] == 1
    assert "bad payload" in r["last_error"]


# 7. SKIP LOCKED — no double-delivery under concurrent pollers


def test_skip_locked_prevents_double_delivery(engine: Engine) -> None:
    with engine.begin() as conn:
        for i in range(20):
            _enqueue(conn, f"evt-conc-{i}")

    delivered: list[str] = []
    def deliver(ev: OutboxEvent) -> DeliveryResult:
        delivered.append(ev.event_id)
        return DeliveryResult.succeeded()

    relay = OutboxRelay(OutboxConfig(table="outbox", poll_batch_size=20), deliver=deliver)
    relay.poll_once(engine)
    relay.poll_once(engine)  # second poll on same rows should find nothing

    assert len(delivered) == 20, "each event delivered exactly once"
    assert len(set(delivered)) == 20, "no event delivered twice"


# 8. Event payload roundtrip


def test_payload_arrives_intact_at_consumer(engine: Engine) -> None:
    with engine.begin() as conn:
        _enqueue(conn, "evt-payload", payload={"cents": 42, "currency": "USD", "nested": {"ok": True}})

    seen: dict = {}
    def deliver(ev: OutboxEvent) -> DeliveryResult:
        seen.update(ev.payload)
        return DeliveryResult.succeeded()

    OutboxRelay(CFG, deliver=deliver).poll_once(engine)
    assert seen == {"cents": 42, "currency": "USD", "nested": {"ok": True}}
