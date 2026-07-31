# Pattern Library — Roadmap

Everything the Pattern Library will and won't include, in the order
it will land. Grouped by release train.

Live status → [AGENTS.md § Status snapshot](AGENTS.md).

## v1.0 — 12 patterns (launch train)

The launch product. Twelve patterns, all extracted from shipped
Acilox Source portfolio systems. Each pattern is a self-contained
folder under `patterns-pro/`, following the shape documented in
[AGENTS.md § Architecture](AGENTS.md).

**Ship order** (chosen to maximize the diversity of value in the
first 4 patterns, so a buyer who samples anything gets a
representative slice):

- **01 — SCD-2 MERGE with idempotent UPSERT** (warehouse loading)
- **04 — Transactional outbox exactly-once** (event correctness)
- **09 — Country VAT rules engine (YAML, demo ships 8 countries)** (policy DSL)
- **10 — YAML versioned workflow DSL** (config-as-code)
- **06 — Webhook HMAC + idempotency in txn** (integrations)
- **05 — HITL claim UPDATE...RETURNING** (concurrency)
- **02 — Kimball star + DAG-from-config factory** (warehouse)
- **07 — Cross-cloud connector plugin** (extensibility)
- **08 — FHIR + EDI MPI matching** (probabilistic entity resolution)
- **11 — Evidence-first PDF/DOCX extraction** (audit-grade extraction)
- **12 — HIPAA Safe-Harbor 18-identifier masker** (privacy)
- **03 — Lambda speed layer + batch reconciler** (streaming/batch)

Cadence: 1-2 patterns per week at the shape-established quality
bar. Total ship time from pattern-01 landed to v1.0-complete:
~8-10 weeks.

## v1.1 — Companion patterns (post-launch, first 90 days)

Patterns that buyers ask for. Each is added only when:
- Two or more buyers request the same thing, OR
- A pattern in v1.0 has a clear companion piece and buyers ask
  "how do I combine these."

Candidate patterns already on the buyer-request-radar:
- **CDC pattern** — Debezium-style change capture from a Postgres
  source to a Kafka topic, with the schema-registry integration
  that most tutorials leave out.
- **Reverse-ETL** — dbt models → Salesforce/HubSpot with an
  idempotency key that survives connector restarts.
- **Feature store minimum** — the smallest useful feature store
  built on Postgres + a Python API, without inheriting Feast's
  operational complexity.
- **dbt-agnostic dimensional model tests** — the assertion pack
  every SCD-2 / Kimball dimension needs, portable across dbt-core,
  dbt-cloud, and hand-written SQL.

## v2.0 — Volume 2 (if v1 clears >100 sales in 90 days)

Only if v1 hits the "double down" gate. The framing is:
"Vol 2 — Streaming, ML, and reverse-ETL patterns." Sold as a
separate $79 SKU, with a $99 upgrade bundle for v1 buyers.

Candidate v2 patterns (12, same shape):
- **Streaming exactly-once with Kafka Streams + idempotent sinks**
- **Watermarking + late-arriving events**
- **ML feature online/offline consistency (train-serve skew guard)**
- **Vector search + metadata filter (pgvector production shape)**
- **RAG retrieval with citation-preserving chunking**
- **Backfill orchestration for a versioned pipeline**
- **Dbt custom materialization for slowly-changing snapshots**
- **Data contract enforcement between producer + consumer teams**
- **Multi-region write with conflict resolution**
- **Cross-account IAM broker for cloud data pipelines**
- **Pipeline observability minimum (OpenTelemetry + SQL logging)**
- **Cost-attribution model for cloud warehouse spend**

## v2.1 — Sector-specific packs (if v2 sells)

Bundles priced at $149:
- **Healthcare pack** — FHIR/HL7/EDI/HIPAA-heavy adaptations of the
  core patterns.
- **FinServ pack** — SOX + AML + fraud-rule adaptations, PII masking
  variants.
- **AdTech pack** — high-volume ingestion + attribution logic.

These are gated on Vol 2's traction. If Vol 2 flatlines, sector
packs don't ship — the market isn't there.

## Explicit non-goals (do NOT ship, ever)

- **A framework.** The Pattern Library is a *collection of drop-in
  templates*, not a Python library that buyers `pip install`. If
  buyers wanted a framework they'd use Airflow, dbt, or Prefect —
  the value here is that patterns don't force framework decisions
  on you.
- **A hosted service.** No "run your pattern on our infrastructure"
  offering. Violates the [locked no-hosted-SaaS constraint](../../.claude/projects/-Users-dkumar191-Documents-Custom-Projects-portfolio/memory/acilox_labs_plan.md).
  Also: it defeats the whole point of buyers owning their code.
- **Video course version.** The value is the code + ADR + tradeoff
  writeup. A video-only version would be a lower-fidelity, higher-
  maintenance product for a different audience.
- **A community forum.** Support is email, 90 days from purchase.
  Discourse/Discord/Slack all become full-time jobs at $79/sale.
- **A team tier.** The license already permits unlimited use inside
  the Buyer's Company for the one-time $79. Adding a "team pricing"
  tier just adds friction to a purchase that already works.
- **AGENTS.md / Claude-Code-specific patterns.** Those live in
  [Spec Kit](../../spec-kit/), Bet 4 of the Labs plan. Keeping the
  two products separate keeps each one's positioning clean.

## How to prioritize new patterns (post-launch)

If a buyer requests a new pattern, apply this filter in order:

1. **Do we already have a pattern that solves 80% of the problem?**
   If yes — improve that pattern's README with a "how to adapt for
   the buyer's case" section. Don't add a new pattern.
2. **Is this a pattern I've shipped in production in the Acilox
   Source portfolio?** If no — decline. The Pattern Library sells
   on "extracted from real systems," and inventing a new pattern
   from scratch violates that thesis.
3. **Would a second buyer plausibly want it?** If it's a one-off
   quirk of the requester's system, decline politely and offer 30
   minutes of paid consulting instead.
4. **Can it be shipped in the standard folder shape (README + src +
   example + tests + ADR)?** If no, decline — the polish is
   load-bearing.

Reject-with-grace for anything that fails these. Better to have 12
sharp patterns than 30 uneven ones.
