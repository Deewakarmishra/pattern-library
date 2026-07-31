# Pattern 04 — Transactional Outbox (at-least-once side effects)

Atomically commit a business write and a "this side effect must happen" intent, and let a separate replayable process deliver it. Postgres-first (with `FOR UPDATE SKIP LOCKED`), portable to MySQL 8+ and every major cloud-hosted variant.

## What you get

- `src/outbox.py` — two classes: `OutboxWriter` (called inside your transaction) and `OutboxRelay` (the polling worker).
- `src/sql/postgres.sql` — one-table reference schema with the required partial index. Copy directly into your migration.
- `example/` — runnable demo: `docker compose up -d`, then `python example/run.py` walks through publish → deliver → retry → permanent-failure and prints the outbox state after each step.
- `tests/` — 8 pytest cases covering atomicity, writer idempotency, backoff, max-attempts promotion, permanent-failure, `SKIP LOCKED` no-double-delivery, and payload roundtrip.
- `ADR.md` — the full *why* including the three details that separate a working implementation from a subtly-wrong one.

## When to use this pattern

- Any time you write to your DB and *also* fire a webhook / enqueue on Kafka/SQS / send an email — and can't lose either half.
- Any time you've felt tempted to write "on commit, do X" — that's this pattern's job description.
- Any system that touches money, health data, or contract state.
- Any downstream consumer that can't be re-driven from source-of-truth (e.g. a partner webhook they'll never let you replay).

## When NOT to use this pattern

- **Sub-100ms latency SLA on the side effect.** Polling adds up-to-1s. Use CDC (Debezium / logical replication) instead — the outbox schema stays the same.
- **You already run a message broker with transactional guarantees end-to-end.** If your stack is fully event-sourced with an existing WAL-tailing setup, that IS your outbox.
- **The side effect is fire-and-forget with no correctness impact** (e.g. tracking pixels). Don't buy the pattern's overhead for a nice-to-have.

## How it works (30-second version)

```
BEGIN
    INSERT INTO invoices (...) VALUES (...);           -- business write
    INSERT INTO outbox (event_id, ..., status='pending') VALUES (...); -- side-effect intent
COMMIT

# elsewhere, a polling worker:
LOOP forever:
    BEGIN
        rows = SELECT ... FROM outbox
               WHERE status='pending' AND next_attempt_at <= now()
               ORDER BY created_at LIMIT N FOR UPDATE SKIP LOCKED
        for row in rows:
            result = deliver(row)
            if succeeded:  UPDATE ... SET status='sent', sent_at=now()
            if retryable:  UPDATE ... SET attempt+1, next_attempt_at=now()+backoff
            if permanent:  UPDATE ... SET status='failed'
    COMMIT
```

Every business retry safely re-enqueues (writer uses `ON CONFLICT DO NOTHING`). Every crashed relay resumes on reboot. Every partner outage recovers via backoff. See [`ADR.md`](ADR.md) for the *why* behind every clause — especially `FOR UPDATE SKIP LOCKED`, `ON CONFLICT DO NOTHING`, and the partial index.

## How to adapt it to your schema

Two things to wire up:

**1. In your write paths, call the Writer inside your existing transaction:**

```python
from src.outbox import OutboxWriter, OutboxConfig
import uuid

writer = OutboxWriter(OutboxConfig(table="outbox"))

with engine.begin() as conn:
    conn.execute(text("UPDATE invoices SET status='paid' WHERE id = :id"), {"id": inv_id})
    writer.enqueue(
        conn,
        event_id=str(uuid.uuid4()),
        aggregate_type="invoice",
        aggregate_id=inv_id,
        event_type="InvoicePaid",
        payload={"invoice_id": inv_id, "cents": inv.cents},
    )
```

**2. In your worker process, run the Relay:**

```python
from src.outbox import OutboxRelay, DeliveryResult
import httpx

def deliver(event):
    try:
        r = httpx.post(WEBHOOK_URL, json=event.payload, headers={"X-Event-Id": event.event_id}, timeout=10)
        if r.status_code < 300:
            return DeliveryResult.succeeded()
        if r.status_code >= 500:
            return DeliveryResult.retryable(f"{r.status_code}")
        return DeliveryResult.permanent(f"{r.status_code} {r.text[:200]}")
    except (httpx.TimeoutException, httpx.ConnectError) as e:
        return DeliveryResult.retryable(str(e))

OutboxRelay(OutboxConfig(table="outbox"), deliver).run(engine)  # forever loop
```

Send `event.event_id` as a header (`X-Event-Id` here) — the consumer uses it to dedupe. This is the load-bearing contract that turns at-least-once into exactly-once-observable.

## Tradeoffs

| For | Against |
|---|---|
| Atomicity by construction — no phantom or lost events | Adds up-to-1s polling latency |
| Replay-safe — crashed workers resume on next boot | Sent rows accumulate; needs nightly sweep |
| At-least-once, explicit permanent-failure escape hatch | Consumer must dedupe on `event_id` |
| Portable across every major DB with `SKIP LOCKED` | Single-worker relay is a bottleneck at >10K events/s |
| No message broker required for correctness | If you already have one, this is architectural duplication |

## Try it in 90 seconds

```
docker compose -f example/docker-compose.yml up -d
pip install -r requirements.txt
PYTHONPATH=. python example/run.py
```

You'll see five steps: publish → deliver → retryable failure with backoff → recovery → permanent failure → the outbox state after each.

To run the tests:

```
PYTHONPATH=. pytest tests/ -v
```

## Provenance

Distilled from `invoice-intelligence-hub/src/iih/outbox/`, which additionally handles per-tenant table sharding, Prometheus metrics per status transition, dashboards for the failed-bucket, and aged-pending alerts. Your ops team should add those; a pattern template deliberately doesn't.

See [`ADR.md`](ADR.md) for the correctness argument in detail, including the three details that separate a working outbox from a silently-broken one.

## License

Commercial per-buyer license. See [`../../LICENSE`](../../LICENSE) at the library root.
