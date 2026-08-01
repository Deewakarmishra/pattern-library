# Pattern Library — Catalog

Every pattern, one entry per folder. Difficulty and time-to-adapt
are honest estimates for a mid-senior engineer landing the pattern
in a real system for the first time.

**Status legend:**
- `ready` — src/example/tests/README/ADR all landed at quality bar
- `in progress` — folder scaffolded, work ongoing
- `queued` — not yet started; scoped in [../docs/roadmap.md](../docs/roadmap.md)

---

## Warehouse loading

### [01 — SCD-2 MERGE with idempotent UPSERT](01-scd2-merge/)
`ready` · Difficulty: medium · Time to adapt: 2-4 hours

A slowly-changing dimension loader that (a) handles late-arriving
updates without duplicating history rows, (b) is idempotent under
replay (same source row → same target state), (c) works on both
Postgres 15+ and Snowflake with a two-line SQL diff. Ships with the
correctness tests most SCD-2 tutorials skip: replay-idempotency,
late-arriving natural-key updates, no-op updates on unchanged
source rows.

Extracted from `multi-source-finance-etl/src/finance_etl/load/snowflake_loader.py`.

### 02 — Kimball star + DAG-from-config factory
`queued` · Difficulty: high · Time to adapt: 1-2 days

Declare a star schema in YAML; get a compiled Airflow DAG with the
fact/dim ordering, dependency graph, and retry policy correct by
construction. Solves the "we accidentally loaded facts before
their dimensions and now have unresolvable FKs" incident that
every warehouse team eventually has.

Extracted from `supply-chain-warehouse/src/warehouse/orchestration/`.

### 03 — Lambda-architecture speed + batch reconciler
`queued` · Difficulty: high · Time to adapt: 2-3 days

Kafka speed layer + nightly Airflow batch, with the reconciliation
logic that ensures the speed layer's approximations converge to
the batch layer's ground truth. Includes the "how to design your
speed-layer aggregations so they're actually reconcilable"
tradeoff writeup that most Lambda-arch tutorials skip.

Extracted from `realtime-commerce-analytics/`.

---

## Event processing & idempotency

### [04 — Transactional outbox with at-least-once semantics](04-transactional-outbox/)
`ready` · Difficulty: medium · Time to adapt: 3-6 hours

The canonical outbox pattern with the three subtle correctness
details most implementations get wrong:
- **Transactional isolation** — outbox insert and business insert
  MUST be in the same DB transaction, or you lose events on crash
  between them. The Writer accepts your existing `Connection` —
  the moment it opens its own, the pattern is broken.
- **SKIP LOCKED for concurrent relays** — without it, rolling
  restarts double-deliver during the deploy window.
- **Idempotent consumer key** — `event_id` is sent as a header with
  every delivery so consumers dedupe. At-least-once at the wire,
  exactly-once-observable at the consumer.

Extracted from `invoice-intelligence-hub/src/iih/outbox/`.

### 05 — HITL claim via `UPDATE ... RETURNING`
`queued` · Difficulty: low · Time to adapt: 1-2 hours

Race-proof "human claims a work item" pattern that survives
crashes without losing claimed items and survives concurrent
workers without double-assigning. The full pattern is ~40 lines of
Postgres SQL wrapped in ~30 lines of Python; the README is 4x
longer than the code because the ~30 lines are the entire
correctness argument.

Extracted from `invoice-intelligence-hub/src/iih/queue/claim.py`.

### 06 — Webhook HMAC verify + idempotency in one transaction
`queued` · Difficulty: medium · Time to adapt: 2-3 hours

Receive a webhook, verify its HMAC, dedupe against a replay window,
and mark it processed — all in a single Postgres transaction that
either commits atomically or leaves no partial state. Includes the
"why you can't use `INSERT ... ON CONFLICT DO NOTHING` for
idempotency here" writeup (spoiler: read-your-write ordering).

Extracted from `revenue-ops-automation-hub/src/revops/webhooks/`.

---

## Extraction & connectors

### 07 — Cross-cloud connector plugin pattern
`queued` · Difficulty: medium · Time to adapt: 4-6 hours

A plugin registry that lets new engineers add a new source (S3,
BigQuery, Snowflake, Postgres, Oracle) without touching any
existing code. Uses Python's `importlib.metadata` entry points —
the same mechanism `pip`, `pytest`, and `click` use internally.
Ships with an entry-point registration example and a test that
proves plugins load without the core package importing them.

Extracted from `cross-cloud-data-sync/src/xcloud/connectors/`.

### 08 — FHIR + EDI 837/835 MPI probabilistic matching
`queued` · Difficulty: high · Time to adapt: 1-2 days

Jaro-Winkler probabilistic name matching for master patient index
deduplication, with the ≥0.85 auto-merge threshold that survived a
real HIPAA audit. Includes the audit-friendly logging format that
lets a compliance officer answer "why did these two records
merge?" a year later.

Extracted from `healthcare-data-integration/src/hdi/mpi/matcher.py`.

---

## Policy & configuration

### [09 — Country VAT rules engine (YAML rules + fallback)](09-vat-engine/)
`ready` · Difficulty: medium · Time to adapt: 4-8 hours

A declarative country-specific tax rule engine with:
- The **Norway problem** fix (`NO:` parses as bool `False` in YAML
  unless quoted — an incident every rules-in-YAML system eventually
  hits). Loader crashes at startup with a message that names the
  trap by name.
- Rule versioning with a SHA-256 content hash per version.
- A fallback ladder (specific country → region → default).
- Runtime validation of loaded rules so a mistyped rate doesn't
  silently cost you $$$$ in incorrect invoices.

Pure Python + YAML. No docker required — `python example/run.py`
and `pytest tests/` both work with just `pip install PyYAML pytest`.

Extracted from `invoice-intelligence-hub/src/iih/vat/`.

### [10 — YAML versioned workflow DSL](10-yaml-workflow-dsl/)
`ready` · Difficulty: medium · Time to adapt: 1-2 days

A workflow definition language that non-engineers can safely edit,
with a SHA-256 content hash on every version so audit trails
survive rename attacks. Steps are declarative, retry policies are
per-step, and the loader rejects semantically-invalid workflows
(cycle detection, missing step refs, reserved-word step ids like
unquoted `on:` / `off:` / `no:` — same class of trap Pattern 09
catches for country codes) at load time — not runtime.

Executor walks the topological order with exponential-backoff
retry via an injectable Clock so retry policy is deterministically
testable. Pure Python + YAML — 26 tests, no docker required.

Extracted from `revenue-ops-automation-hub/src/revops/workflow/loader.py`.

---

## Evidence & extraction

### 11 — Evidence-first PDF/DOCX extraction (page + bbox + offsets)
`queued` · Difficulty: high · Time to adapt: 1-3 days

Every extracted field carries a pointer back to its source page,
bounding box, and character offsets. When someone asks "where did
this number come from," you have an answer that survives PDF
reflow, OCR re-run, and format changes. Ships with a
JSON-serializable evidence envelope and a viewer HTML file that
overlays the bounding boxes on the source PDF.

Extracted from `vendor-contract-intel-hub/src/vci/extract/` +
`vci/evidence/`.

### 12 — HIPAA Safe-Harbor 18-identifier masker
`queued` · Difficulty: medium · Time to adapt: 4-6 hours

A pluggable masker that handles all 18 identifiers in the HIPAA
Safe-Harbor de-identification standard (§164.514(b)(2)):
- Names, geographic subdivisions smaller than state, dates
  (except year), telephone/fax/email/SSN/MRN/health-plan/account/
  cert/vehicle/device IDs, URLs, IPs, biometric identifiers,
  full-face photos, "any other unique identifying number".
- Detection heuristics tested against a synthetic-but-realistic
  medical-record corpus.
- A configurable masking strategy per identifier type (redact vs.
  hash vs. tokenize).

Extracted from `healthcare-data-integration/src/hdi/safe_harbor/`.

---

## How to use this catalog

1. **Skim the section for your problem domain.** Read the "when to
   use" line at the top of each candidate pattern.
2. **Open the pattern folder's README.** The "When NOT to use it"
   section is load-bearing — if a competing pattern in an adjacent
   section is a better fit, the README will say so.
3. **Read the ADR.** It names the incident that shaped the pattern.
   If your system has that same failure mode, this pattern is
   right for you.
4. **Copy the `src/` folder into your project.** The `example/` and
   `tests/` stay in the pattern folder as your reference.
5. **Adapt using the "How to adapt it to your system" checklist**
   at the bottom of the pattern README.

If a pattern doesn't fit your system, email `labs@deewakarmishra.github.io` —
sometimes the answer is "here's the adaptation for your case,"
sometimes it's "you don't want that pattern, you want this other
one," sometimes it's "you're right, we should add a new pattern."
