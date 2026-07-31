# Acilox Pattern Library — Production Data Pipelines

> Production-grade data-pipeline patterns, extracted from nine
> shipped systems, refactored as drop-in starter templates with the
> tradeoffs and failure modes documented in-line.

**One-time $79.** Lifetime updates. Not a subscription.
Commercial use allowed on unlimited projects at your employer.

**Launch status:** v1.0 ships with **4 fully-worked patterns** — SCD-2
MERGE, transactional outbox, YAML VAT rules engine, and YAML workflow
DSL. **8 more patterns** are scheduled through the next 90 days and
ship to every v1.0 buyer as free lifetime updates. See
[Roadmap](#roadmap) below.

---

## Who this is for

You are a senior data / platform engineer being asked to build one
of these things at work this quarter:

- A slowly-changing dimension load that stops silently duplicating
  rows when the source system reorders IDs.
- An idempotent event-processing pipeline that survives replays and
  network partitions without double-charging customers.
- A YAML-configured workflow runner that non-engineers can safely
  edit.
- A cross-cloud connector plugin system that a new engineer can
  extend without touching core code.
- A country-specific tax-rules engine where the "just add a country"
  request doesn't take three days.
- A human-in-the-loop review queue that survives crashes without
  losing claimed items.

Every one of these is a solved problem *somewhere*. The problem is
finding a solved version that (a) matches the shape of your real
system, (b) is documented well enough that you can defend the
design in a code review, and (c) isn't buried inside a 40k-line
open-source project full of framework decisions you didn't make.

The Pattern Library exists to be that solved version.

---

## What you get

The catalog covers 12 patterns. Each pattern is a folder:

```
patterns-pro/01-scd2-merge/
├── README.md            ← what/why/when-not-to-use/tradeoffs, ~2000 words
├── src/                 ← minimal drop-in code (Python + SQL)
├── example/             ← a working end-to-end runnable demo
├── tests/               ← pytest suite that proves the pattern works
└── ADR.md               ← the architectural decision record from the
                           real production system it was extracted from
```

Every shipped pattern is:

- **Standalone** — copy the folder into your repo, adapt, ship.
  Nothing depends on the rest of the library.
- **Documented for a reviewer** — the README explains not just *what*
  the pattern does but *why this pattern and not the alternative*,
  and where it breaks down. Bring the README to your architecture
  review; it's designed to survive one.
- **Tested** — a pytest suite ships with each pattern. Runs locally
  against dockerized Postgres / SQLite / an in-memory fake — no
  cloud credentials required to verify the pattern works.
- **Extracted from real production systems**, not synthetic
  examples. The ADR points to the shipped system it came from,
  including the incidents that shaped it. Some of those incidents
  are described in [portfolio_projects memory](../../.claude/projects/-Users-dkumar191-Documents-Custom-Projects-portfolio/memory/portfolio_projects.md).

---

## The pattern catalog

Grouped by problem domain. `SHIPPED` = fully-worked pattern folder
(src, tests, example, README, ADR) available in v1.0 today. `PLANNED`
= scheduled for release before end of Q3 2026, delivered to all v1.0
buyers as free lifetime updates.

See [patterns-pro/README.md](patterns-pro/README.md) for the full catalog
with difficulty and time-to-adapt.

### Warehouse loading

- **[01 — SCD-2 MERGE with idempotent UPSERT](patterns-pro/01-scd2-merge/)** `SHIPPED` — a slowly-changing dimension loader that (a) handles late-arriving updates without duplicating history rows, (b) is idempotent under replay, (c) works on both Postgres 15+ and Snowflake with a two-line SQL diff.
- **02 — Kimball star + DAG-from-config factory** `PLANNED` — declare a star schema in YAML; get a compiled Airflow DAG with the fact/dim ordering, dependency graph, and retry policy correct by construction.
- **03 — Lambda-architecture speed layer + batch reconciler** `PLANNED` — Kafka speed layer + nightly Airflow batch, with the reconciliation logic that ensures the speed layer's approximations converge to the batch layer's ground truth.

### Event processing & idempotency

- **[04 — Transactional outbox with at-least-once semantics](patterns-pro/04-transactional-outbox/)** `SHIPPED` — the canonical outbox pattern with the three subtle correctness details most implementations get wrong: transactional isolation, SKIP LOCKED for concurrent relays, and idempotent consumer keys.
- **05 — HITL claim via `UPDATE ... RETURNING`** `PLANNED` — race-proof "human claims a work item" pattern that survives crashes without losing claimed items and survives concurrent workers without double-assigning.
- **06 — Webhook HMAC verify + idempotency in one transaction** `PLANNED` — receive a webhook, verify its HMAC, dedupe against a replay window, and mark it processed — all in a single Postgres transaction that either commits atomically or leaves no partial state.

### Extraction & connectors

- **07 — Cross-cloud connector plugin pattern** `PLANNED` — a plugin registry that lets new engineers add a new source (S3, BigQuery, Snowflake, Postgres, Oracle) without touching any existing code. Uses Python's `importlib.metadata` entry points.
- **08 — FHIR + EDI 837/835 MPI probabilistic matching** `PLANNED` — Jaro-Winkler probabilistic name matching for master patient index deduplication, with the ≥0.85 auto-merge threshold that survived a real HIPAA audit.

### Policy & configuration

- **[09 — Country VAT rules engine (YAML rules + fallback ladder)](patterns-pro/09-vat-engine/)** `SHIPPED` — a declarative country-specific tax rule engine with the "Norway problem" fix (`NO:` parses as bool False in YAML), rule versioning via SHA-256 content hash, and a specific-country → region → default fallback ladder. Demo ships with 8 countries; adding more is a YAML-only change.
- **[10 — YAML versioned workflow DSL](patterns-pro/10-yaml-workflow-dsl/)** `SHIPPED` — a workflow definition language that non-engineers can safely edit, with a SHA-256 content hash on every version so audit trails survive rename attacks. Load-time cycle detection with named cycles, injectable Clock for deterministic retry-backoff testing.

### Evidence & extraction

- **11 — Evidence-first PDF/DOCX extraction (page + bbox + offsets)** `PLANNED` — every extracted field carries pointer back to its source page, bounding box, and character offsets. When someone asks "where did this number come from," you have an answer.
- **12 — HIPAA Safe-Harbor 18-identifier masker** `PLANNED` — a pluggable masker that handles all 18 identifiers in the HIPAA Safe-Harbor de-identification standard, with detection heuristics tested against real medical records.

---

## Roadmap

**v1.0 (available now):** patterns 01, 04, 09, 10 — fully-worked
folders with src, tests, examples, ADRs, and 8-section READMEs.
61 pytest cases across the four patterns, all passing against real
Postgres and pure-Python fixtures.

**v1.1-v1.4 (through Q3 2026):** the remaining 8 patterns, released
in bundles of 2-3, delivered to every v1.0 buyer as free lifetime
updates. Roadmap detail in [docs/roadmap.md](docs/roadmap.md).

**Buyer promise:** every future release of the library, including
new patterns, dialect variants, and updates to shipped patterns,
ships to v1.0 buyers at no additional charge for the life of the
product. If the product is sunset (see kill criteria in
[docs/AGENTS.md](docs/AGENTS.md)), the repo stays public as reference
and buyers keep their lifetime-updates window for 24 months.

---

## Pricing

| Tier | Price | What you get |
|---|---|---|
| **Founding Buyer — v1.0** | **$79 one-time** | The 4 patterns shipped in v1.0 today (SCD-2 MERGE, transactional outbox, VAT engine, workflow DSL) plus every future pattern and update through the life of the product. Lifetime updates. Commercial use at unlimited projects for the buyer's employer. Support via email for 90 days. |
| **v1.0 + 30-min code review** | **$149 one-time** | Everything above, plus one 30-minute call to review how you've adapted a pattern to your specific system. |

No subscription. No user-limit tiers. No "enterprise" upsell. If
your team has 40 engineers, one buys it, everyone uses it.

**Why buy at v1.0 rather than wait for v1.4?** Every pattern added
after v1.0 ships to v1.0 buyers at no additional charge. The price
may increase as the library grows; v1.0 buyers are locked at $79 for
the full v1.x library.

Buy at [acilox.com/labs/pattern-library](https://acilox.com/labs/pattern-library).

---

## Licensing (plain English — the real license is in [LICENSE](LICENSE))

You may:
- Use every pattern in unlimited commercial projects at your
  employer (or your own company).
- Modify the code freely.
- Ship products that include the patterns as a small component of
  a larger system.
- Share the code with your teammates at your employer.

You may not:
- Redistribute the Pattern Library itself (or a substantial subset)
  as a competing product, open-source repository, or paid course.
- Sell "consulting services that include the Pattern Library" as
  the primary value — the Pattern Library is a per-buyer product.

Rule of thumb: **use it inside your work, don't repackage it as a
product.**

---

## Why this exists — the honest version

I spent the last two years shipping data pipelines across nine
production systems (see [Acilox Source](https://github.com/Deewakarmishra)
for the full portfolio). Every time I started a new project, I
found myself doing the same seven or eight things: extract-load
pattern, SCD-2 dimension load, outbox for exactly-once,
YAML-configured runner, probabilistic entity matching, cross-cloud
connector plugin, HIPAA masker.

Every time, I googled the pattern. Every time, what I found was
either:

- A blog post from 2016 with the outdated version.
- A framework that assumes you're greenfield and want their entire
  opinionated stack.
- A snippet in a StackOverflow answer with three subtle bugs.
- A Medium article that describes the pattern in the abstract but
  doesn't show working code.
- A dependency-heavy library that's a full solution when I just
  need the pattern.

So I extracted my own. The Pattern Library is the drop-in template
version of what I would have paid $79 to skip re-deriving every
time.

If it saves you one afternoon of googling, it's paid for itself.

---

## FAQ

**Q: Is this MIT / open source?**
No. It's a paid product with a commercial license. The
[Acilox Source portfolio](https://github.com/Deewakarmishra) is the MIT-
licensed reference implementations from which these patterns are
extracted; those repos are freely available and always will be. The
Pattern Library is the *distilled drop-in template* form of those
patterns, with the ADRs and the "here's how to defend this in a
code review" documentation that the reference repos don't provide.

**Q: How is this different from just reading the Acilox Source
repos?**
Source shows the pattern *embedded in a real system* (~2000-5000
lines each, with framework decisions, test scaffolding, and CLI
tools). The Pattern Library shows the pattern *as the smallest
independently-shippable unit* (~100-400 lines), with a written
justification of every design decision. Different artifact,
different job.

**Q: Do I need Python to use these?**
Yes. Every pattern is Python 3.11+. The SQL patterns are portable
(Postgres 15+ / Snowflake / DuckDB variants noted per pattern) but
the drivers and glue code assume Python.

**Q: What happens if I stop needing a pattern?**
Nothing. The code is on your machine forever. If the Pattern
Library ever disappears from the internet, your working code
doesn't stop working.

**Q: I found a bug / want a new pattern. Can I contribute?**
Email `labs@acilox.com`. Bug fixes are always welcome and buyers
get lifetime updates. New patterns are chosen by demand — if two
buyers ask for the same thing, it goes on the roadmap.

**Q: I want to use one pattern in an open-source project I
maintain. Can I?**
Email `labs@acilox.com` — case-by-case. Generally yes for small
components; no for "I want to re-license the whole library as MIT."

---

## Contact

- Buy: [acilox.com/labs/pattern-library](https://acilox.com/labs/pattern-library)
- Support: `labs@acilox.com`
- Source portfolio (MIT): [github.com/Deewakarmishra](https://github.com/Deewakarmishra)
- Deep-dive on individual case studies: [acilox.com](https://acilox.com)
