# ADR — Transactional Outbox (at-least-once side effects)

**Status:** Adopted (pattern-04, v1.0).
**Extracted from:** [invoice-intelligence-hub](https://github.com/Deewakarmishra/invoice-intelligence-hub) — `src/iih/outbox/`.

## Context

Every non-trivial backend eventually needs to do two things atomically:

1. Write a business row (`invoice.status = 'paid'`).
2. Trigger a side effect (webhook to the customer, message on a Kafka topic, email to accounting).

If the side effect and the DB write are separate operations, four failure modes are always waiting:

- **DB commits, side effect never fires** → customer paid, no webhook, silent break in downstream systems. This is the incident that gets you paged at 3am and takes a week to reconcile.
- **Side effect fires, DB rolls back** → phantom webhook. Customer sees "paid" confirmation for a payment that didn't happen. Worse than the first case because the state is *actively wrong* elsewhere.
- **Side effect succeeds, then DB write fails, then retry sees the row missing** → cascading manual reconciliation.
- **Multiple retries fire the side effect multiple times** → duplicate webhooks, duplicate emails, duplicate Kafka messages. Consumer must dedupe or you get double-charges.

The transactional outbox pattern solves 1 and 2 by making the side-effect intent *itself* a database write in the same transaction. It solves 3 by making delivery a separate, replayable process. It exposes 4 as a *chosen* property (at-least-once) instead of a hidden bug, and pushes deduplication to the consumer where it belongs.

This pattern is a hard requirement for any system that touches money or that has downstream consumers who can't be re-driven from source-of-truth on demand.

## Decision

**Two collaborators, one contract.**

The **Writer** (`OutboxWriter.enqueue`) is called *inside* the caller's existing SQLAlchemy transaction, alongside the business write. It inserts one row into `outbox` with `status='pending'` and `next_attempt_at=now`. The caller does not manage a separate transaction; if the business transaction rolls back, the outbox row rolls back with it. This is the load-bearing atomicity guarantee — the whole pattern is worthless if the enqueue is on its own connection.

The **Relay** (`OutboxRelay`) is a polling loop that runs in exactly one process (or with per-shard leases if you scale beyond one). Each poll cycle:

1. `SELECT ... WHERE status='pending' AND next_attempt_at <= now() ORDER BY created_at LIMIT N FOR UPDATE SKIP LOCKED` — claims a batch of due rows without blocking peer relays.
2. For each claimed row, calls the caller-supplied `deliver(event) -> DeliveryResult`.
3. On `succeeded`, `UPDATE ... SET status='sent', sent_at=now()`.
4. On `retryable`, `UPDATE ... SET attempt=attempt+1, next_attempt_at=now() + backoff` where backoff doubles per attempt.
5. On `permanent`, `UPDATE ... SET status='failed'` — never retried.
6. If `attempt >= max_attempts` on a retryable, promote to `failed`.

`event_id` is client-generated (typically a UUID) and unique. Writer uses `ON CONFLICT (event_id) DO NOTHING` so enqueuing the same event twice — which happens on business-logic retries — is a no-op instead of a duplicate.

## Why not the alternatives

- **Fire the side effect after commit, from application code.** The DB commits, the app process dies before the HTTP call — event lost. This is the failure mode the entire pattern exists to solve. Do not do this.
- **Two-phase commit / XA across DB and message broker.** Works in theory. In practice: not supported by every message broker, imposes latency, deadlock-prone under load, and most cloud DBs disable prepared transactions. Outbox is the industry consensus alternative.
- **Change Data Capture (Debezium / logical replication) reading the outbox WAL directly.** Also correct and used by many teams at scale. It eliminates the poll but requires operating a Debezium cluster. Overkill until you're at tens-of-thousands of events per second. When you get there, the outbox schema stays the same — you just swap the Relay for the CDC reader.
- **CDC on the *business table itself*.** Works for pure "row-changed" fan-out but not for "row-changed with computed side-effect metadata" (e.g. "InvoicePaid with reason=X and receipt=Y"). Outbox lets the domain layer choose what the event carries; CDC does not.

## Three details that matter

**One — the FOR UPDATE SKIP LOCKED clause.** Without it, running two relays double-delivers everything. With it, each relay claims a disjoint set of rows and the total system throughput scales linearly with worker count. This is important even at single-worker scale because deploys briefly run *two* copies of the relay during rolling restart.

**Two — the `(next_attempt_at) WHERE status='pending'` partial index.** The polling query filters to a tiny subset of the table (rows that are actually ready to deliver). Without a partial index, a table with millions of sent-and-forgotten rows makes every poll a table scan.

**Three — the writer's `ON CONFLICT (event_id) DO NOTHING`.** Business-logic retries are the rule not the exception. Making the enqueue idempotent means callers can safely retry an entire business transaction — including the enqueue — without producing duplicate events.

## What NOT to change if you fork this

- The Writer must accept and use the caller's `Connection`. If your framework hides connections, expose it. The moment the Writer opens its own connection, the atomicity guarantee is dead and you have subtly wrong software.
- The `status` transitions. `pending → sent | failed`, one-way, no `sent → pending` under any condition. If you find yourself wanting to reopen a sent event, insert a new event with a new `event_id` instead.
- `event_id` uniqueness. The dedupe contract with both writer and consumer depends on it.
- `FOR UPDATE SKIP LOCKED`. Removing it is a silent double-delivery bug that only shows up under concurrent load.

## Consequences

**Positive.**
- Atomicity — business write and event-intent commit together, or not at all.
- Replay-safe — a crashed relay resumes on next boot. A crashed consumer just sees the event again on next retry.
- At-least-once with an explicit permanent-failure escape hatch.
- Simple mental model — no message brokers required to reason about correctness (the DB is the message broker until you scale past its throughput).
- Portable — same pattern works on Postgres, MySQL, SQL Server, and every cloud-hosted variant with `SKIP LOCKED` support (which is all of them, in current major versions).

**Negative.**
- Polling latency. Default 1-second poll adds up-to-1s to end-to-end delivery. Fine for webhooks; not fine for sub-100ms trading systems (use CDC instead).
- Table growth. Sent rows accumulate forever unless you sweep them. Run a nightly `DELETE FROM outbox WHERE status='sent' AND sent_at < now() - interval '30 days'`. Never sweep failed rows — those are your incident audit.
- Consumer must dedupe. This is a *feature* (the pattern makes at-least-once an explicit contract) but consumers who assume exactly-once will produce duplicates on rare retry paths.

## Provenance

Extracted from `invoice-intelligence-hub/src/iih/outbox/` where the production version adds: per-tenant sharding of the outbox table, Prometheus metrics per status transition, integration with an operator-facing dashboard for the `failed` bucket, and a companion cron job that generates alerts on aged-pending rows. A pattern-library template deliberately omits all of that — buyers add what their operations team needs.
