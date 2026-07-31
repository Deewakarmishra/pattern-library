"""Transactional outbox — Writer + Relay.

The pattern in one paragraph: to publish a side-effect (webhook,
Kafka message, email) atomically with a database write, insert both
into the same transaction — the business row into its table, an
"event" row into an `outbox` table. A separate polling process
(the Relay) reads unsent outbox rows and delivers them. If the
transaction rolls back, both writes vanish — no phantom events.
If the process crashes between commit and delivery, the Relay
picks it up on the next poll. At-least-once delivery is guaranteed;
exactly-once is achieved by having the *consumer* deduplicate on
`event_id` (which is why we send that ID with every delivery).

See ../README.md for when to use / not-use, and ../ADR.md for
the design decisions.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Mapping, Optional

from sqlalchemy import Connection, text
from sqlalchemy.engine import Engine


# ------------------------------------------------------------------ types


@dataclass(frozen=True)
class OutboxConfig:
    """Where the outbox table lives and how the relay behaves."""

    table: str = "outbox"
    """Fully-qualified table name. Simple table name works too."""

    poll_batch_size: int = 100
    """Max rows read per poll cycle. Larger = higher throughput per
    poll but longer transaction and larger blast radius on retry."""

    max_attempts: int = 8
    """Delivery attempts before the row is parked as 'failed' and
    stops being retried. 8 attempts with the default backoff covers
    roughly 4 minutes of outage — long enough for most transient
    partner incidents, short enough that a genuinely broken consumer
    doesn't keep re-firing forever."""

    initial_backoff_seconds: float = 1.0
    """First retry delay. Backoff doubles each attempt."""

    poll_interval_seconds: float = 1.0
    """Sleep between polls when the last poll returned zero rows.
    Non-zero polls loop immediately."""


@dataclass(frozen=True)
class OutboxEvent:
    """One event as it appears to the delivery function."""

    event_id: str
    aggregate_type: str
    aggregate_id: str
    event_type: str
    payload: Mapping[str, Any]
    attempt: int
    """1 for first delivery, incremented on each retry."""


@dataclass(frozen=True)
class DeliveryResult:
    """What the delivery function must return.

    `succeeded` — mark row as sent, never retry.
    `retryable` — expected transient failure (5xx, network),
                  will retry with backoff up to max_attempts.
    `permanent` — will never succeed (4xx like a rejected payload),
                  mark as failed immediately, do not retry.
    """

    outcome: str
    detail: str = ""

    @classmethod
    def succeeded(cls) -> "DeliveryResult":
        return cls(outcome="succeeded")

    @classmethod
    def retryable(cls, detail: str = "") -> "DeliveryResult":
        return cls(outcome="retryable", detail=detail)

    @classmethod
    def permanent(cls, detail: str = "") -> "DeliveryResult":
        return cls(outcome="permanent", detail=detail)


DeliverFn = Callable[[OutboxEvent], DeliveryResult]


# ------------------------------------------------------------------ writer


class OutboxWriter:
    """Enqueue an event *inside your existing transaction*.

    Wrong usage — a separate connection defeats the whole pattern:
        with engine.begin() as conn:
            insert_invoice(conn, invoice)
        with engine.begin() as conn2:
            OutboxWriter(cfg).enqueue(conn2, event)   # WRONG

    Right usage — same conn, same transaction:
        with engine.begin() as conn:
            insert_invoice(conn, invoice)
            OutboxWriter(cfg).enqueue(conn, event)
    """

    def __init__(self, config: OutboxConfig) -> None:
        self._cfg = config

    def enqueue(
        self,
        conn: Connection,
        *,
        event_id: str,
        aggregate_type: str,
        aggregate_id: str,
        event_type: str,
        payload: Mapping[str, Any],
    ) -> None:
        conn.execute(
            text(
                f"""
                INSERT INTO {self._cfg.table}
                    (event_id, aggregate_type, aggregate_id, event_type,
                     payload, status, attempt, created_at, next_attempt_at)
                VALUES
                    (:event_id, :aggregate_type, :aggregate_id, :event_type,
                     :payload, 'pending', 0, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                ON CONFLICT (event_id) DO NOTHING
                """
            ),
            {
                "event_id": event_id,
                "aggregate_type": aggregate_type,
                "aggregate_id": aggregate_id,
                "event_type": event_type,
                "payload": json.dumps(dict(payload)),
            },
        )


# ------------------------------------------------------------------ relay


class OutboxRelay:
    """Polling worker. Runs `poll_once` in a loop, or once, or in a test.

    Uses `SELECT ... FOR UPDATE SKIP LOCKED` to make it safe to run
    multiple relay workers against the same outbox — each worker
    claims a disjoint batch of rows. On a single-writer setup you
    can ignore that, but the SQL is the same."""

    def __init__(self, config: OutboxConfig, deliver: DeliverFn) -> None:
        self._cfg = config
        self._deliver = deliver

    def poll_once(self, engine: Engine) -> int:
        """Claim up to `poll_batch_size` due rows, deliver each,
        mark result. Returns the number of rows processed."""
        with engine.begin() as conn:
            rows = conn.execute(
                text(
                    f"""
                    SELECT event_id, aggregate_type, aggregate_id, event_type,
                           payload, attempt
                    FROM {self._cfg.table}
                    WHERE status = 'pending'
                      AND next_attempt_at <= CURRENT_TIMESTAMP
                    ORDER BY created_at
                    LIMIT :n
                    FOR UPDATE SKIP LOCKED
                    """
                ),
                {"n": self._cfg.poll_batch_size},
            ).mappings().all()

            if not rows:
                return 0

            for row in rows:
                event = OutboxEvent(
                    event_id=row["event_id"],
                    aggregate_type=row["aggregate_type"],
                    aggregate_id=row["aggregate_id"],
                    event_type=row["event_type"],
                    payload=json.loads(row["payload"]) if isinstance(row["payload"], str) else dict(row["payload"]),
                    attempt=row["attempt"] + 1,
                )
                self._apply_delivery(conn, event, self._deliver(event))

            return len(rows)

    def run(self, engine: Engine, *, stop_after: Optional[float] = None) -> None:
        """Long-running loop. `stop_after` is a wall-clock deadline
        in seconds; None runs forever (for production use)."""
        started = time.monotonic()
        while True:
            processed = self.poll_once(engine)
            if processed == 0:
                time.sleep(self._cfg.poll_interval_seconds)
            if stop_after is not None and time.monotonic() - started > stop_after:
                return

    def _apply_delivery(
        self,
        conn: Connection,
        event: OutboxEvent,
        result: DeliveryResult,
    ) -> None:
        if result.outcome == "succeeded":
            conn.execute(
                text(
                    f"""
                    UPDATE {self._cfg.table}
                    SET status = 'sent',
                        attempt = :attempt,
                        sent_at = CURRENT_TIMESTAMP,
                        last_error = NULL
                    WHERE event_id = :event_id
                    """
                ),
                {"event_id": event.event_id, "attempt": event.attempt},
            )
            return

        if result.outcome == "permanent":
            conn.execute(
                text(
                    f"""
                    UPDATE {self._cfg.table}
                    SET status = 'failed',
                        attempt = :attempt,
                        last_error = :err
                    WHERE event_id = :event_id
                    """
                ),
                {
                    "event_id": event.event_id,
                    "attempt": event.attempt,
                    "err": result.detail or "permanent failure",
                },
            )
            return

        # retryable
        if event.attempt >= self._cfg.max_attempts:
            conn.execute(
                text(
                    f"""
                    UPDATE {self._cfg.table}
                    SET status = 'failed',
                        attempt = :attempt,
                        last_error = :err
                    WHERE event_id = :event_id
                    """
                ),
                {
                    "event_id": event.event_id,
                    "attempt": event.attempt,
                    "err": f"max attempts exceeded: {result.detail}",
                },
            )
            return

        backoff = self._cfg.initial_backoff_seconds * (2 ** (event.attempt - 1))
        conn.execute(
            text(
                f"""
                UPDATE {self._cfg.table}
                SET attempt = :attempt,
                    last_error = :err,
                    next_attempt_at = CURRENT_TIMESTAMP + make_interval(secs => :backoff)
                WHERE event_id = :event_id
                """
            ),
            {
                "event_id": event.event_id,
                "attempt": event.attempt,
                "err": result.detail or "retryable failure",
                "backoff": backoff,
            },
        )
