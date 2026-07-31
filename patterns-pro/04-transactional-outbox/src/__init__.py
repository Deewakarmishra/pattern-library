"""Pattern 04 — Transactional Outbox.

Exports the two collaborators that make the pattern work:

    OutboxWriter — call `.enqueue(conn, event)` INSIDE the same
                   SQLAlchemy transaction as your business write.
                   No separate connection. No `.commit()` here.

    OutboxRelay  — the polling worker that reads pending outbox
                   rows, hands them to your delivery function,
                   marks results, and retries with backoff.

You import Writer everywhere in your app that publishes an event.
You run Relay in exactly one process (or use per-shard leases if
you need to scale beyond one worker).
"""

from .outbox import OutboxWriter, OutboxRelay, OutboxConfig, DeliveryResult, OutboxEvent

__all__ = [
    "OutboxWriter",
    "OutboxRelay",
    "OutboxConfig",
    "DeliveryResult",
    "OutboxEvent",
]
