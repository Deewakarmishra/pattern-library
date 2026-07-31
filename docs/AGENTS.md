# Acilox Pattern Library — AGENTS.md

**Purpose:** cold-start handoff. A new agent should be able to pick
this up with zero context and know exactly what this product is,
what has shipped, what hasn't, and what the constraints are.

**Companion docs:**
- [README.md](../README.md) — public-facing product pitch
- [LICENSE](../LICENSE) — the actual commercial license
- [docs/roadmap.md](roadmap.md) — pattern release calendar
- [docs/launch-checklist.md](launch-checklist.md) — go-live sequence
- [patterns-pro/README.md](../patterns-pro/README.md) — pattern catalog

---

## Elevator pitch

Twelve production-grade data-pipeline patterns extracted from nine
shipped systems in the [Acilox Source portfolio](https://github.com/Deewakarmishra),
distilled as drop-in starter templates with the tradeoffs and failure
modes documented in-line. **v1.0 ships with 4 patterns (SCD-2 MERGE,
transactional outbox, VAT engine, workflow DSL); the remaining 8 are
delivered as free lifetime updates through Q3 2026.** One-time $79.
Commercial license, not MIT. Zero infra to run — pytest suites work
locally against dockerized Postgres / SQLite / in-memory fakes.

**One-line thesis:** every senior data engineer re-derives the same
seven patterns every job. Sell them the derivation, one time, and
save them a week.

---

## Where this fits in Acilox Labs

Third of four bets in the [Acilox Labs 12-week plan](../../.claude/projects/-Users-dkumar191-Documents-Custom-Projects-portfolio/memory/acilox_labs_plan.md).
Sequenced week 3-8. Shipped in parallel with Alembic Migration Guard
(Bet 1, weeks 3-6). The plan says:

> Bet 3 — Zero competition, zero infra, zero ongoing maintenance
> beyond email support. This is the highest-margin, lowest-risk bet
> in the portfolio.

It's a one-time digital product, sold via Polar with a downloadable
zip and lifetime updates. No hosting infrastructure. No SaaS. No
recurring revenue.

**Kill criteria:** <20 sales in 90 days post-launch → sunset the
product, patterns stay in the repo as reference.

---

## Status snapshot (2026-07-01, end of session)

**Shipped:**
- [README.md](../README.md) — product pitch, pattern catalog,
  pricing tiers, FAQ, licensing plain-English summary
- [LICENSE](../LICENSE) — 8-section commercial license
  (Buyer's Company scope, Internal Product carveout, redistribution
  restrictions, warranty disclaimer, termination clause)
- [docs/AGENTS.md](AGENTS.md) — this file
- [docs/roadmap.md](roadmap.md) — v1.0 ship order, v1.1/v2 gates,
  non-goals, 4-question filter for new pattern requests
- [patterns-pro/README.md](../patterns-pro/README.md) — 12-pattern catalog
  grouped by domain, with status / difficulty / time-to-adapt
- [patterns-pro/01-scd2-merge/](../patterns-pro/01-scd2-merge/) — first
  fully-worked pattern (SCD-2 MERGE, Postgres 15+ / Snowflake).
  Full folder-shape template: `src/loader.py` + `sql_templates.py`
  + `sql/{postgres,snowflake}.sql`, `example/` with docker-compose
  Postgres + runnable `run.py`, `tests/` with 9 pytest cases
  (idempotency, NULL-transition, mixed-batch classification),
  `ADR.md` with the "single most common correctness bug" callout,
  README.md following the 8-section template
- [patterns-pro/04-transactional-outbox/](../patterns-pro/04-transactional-outbox/)
  — second fully-worked pattern. `src/outbox.py` (Writer + Relay +
  DeliveryResult), `src/sql/postgres.sql` (schema + partial index),
  `example/` with docker-compose Postgres + 5-step demo, `tests/`
  with 8 pytest cases (atomicity via rollback, ON CONFLICT
  idempotency, backoff, max-attempts, permanent-failure, SKIP LOCKED
  no-double-delivery, payload roundtrip), `ADR.md` with the "three
  details that matter" section, 8-section README with pitch above.
- [patterns-pro/09-vat-engine/](../patterns-pro/09-vat-engine/) — third
  fully-worked pattern, and the marketing-hook one. Pure Python +
  YAML (no docker required). `src/loader.py` with Norway-problem
  guard + rate-range validation + unknown-region check + SHA-256
  content hash, `src/engine.py` with fallback-ladder resolver and
  `source` field on every result, `example/vat_rules.yaml` with 7
  countries and the Norway trap avoided, `example/run.py` demo,
  `tests/test_pattern.py` with **18 pytest cases (all passing
  locally, 0.1s)** covering trap-rejection, rate validation, every
  layer of the fallback ladder, and hash stability, `ADR.md` with
  the full Norway-problem incident write-up.
- [patterns-pro/10-yaml-workflow-dsl/](../patterns-pro/10-yaml-workflow-dsl/)
  — fourth fully-worked pattern, and the launch-trio-plus completion.
  Pure Python + YAML (no docker required). `src/loader.py` with the
  same reserved-word-trap guard applied to step ids (unquoted `on:` /
  `off:` / `no:` / `yes:` rejected with named error), regex-validated
  step ids, load-time cycle detection with a named example cycle,
  retry-policy validation, and SHA-256 content hash. `src/engine.py`
  walks topological order, invokes actions from a caller-supplied
  registry, applies exponential-backoff retry via an injectable
  `Clock` (so tests never sleep), honors `on_error: fail | continue
  | skip`, returns full per-step trace. `example/workflow.yaml` is
  a 5-step onboarding demo, `example/run.py` verified working,
  `tests/test_pattern.py` with **26 pytest cases (all passing
  locally, 0.04s)** covering reserved-word rejection, cycle
  detection, retry-with-backoff via FakeClock, `on_error` semantics,
  and hash stability. `ADR.md` full writeup.

- [docs/launch-copy.md](launch-copy.md) — Show HN main post + first-
  comment Q&A + r/dataengineering post + LinkedIn + Bluesky/X thread
  + response templates + day-1/7/30 recap templates + pre-launch
  checklist. Modeled on the Ledger launch-copy shape. No claim in it
  is aspirational — every claim traces to a shipped artifact.

**In progress (this session):**
- Post-launch-copy: no active in-progress artifact. Next unblocked
  work is patterns 02/03/05/06/07/08/11/12 in any order.

**Not yet started (post-session):**
- Patterns 02, 03, 05, 06, 07, 08, 11, 12 — each is 1-2 days of
  substantive work. Launch quality bar (3+ patterns) is now met by
  01/04/09/10 shipped, so these are for the launch-bundle expansion.
- Marketplace publishing (Polar product creation — blocked on Polar
  org signup, same blocker as Ledger + AMG)
- Distribution channel: `acilox.com/labs/pattern-library` product
  card (blocked on Polar checkout URL)

**End-to-end verification status (2026-07-01, post-audit):**
- **All 4 shipped patterns verified passing against real infrastructure:**
  - Pattern 01 (SCD-2): 9/9 pytest cases pass against Postgres 15.
    Note: the audit surfaced a `count_result` SQL bug where classification
    ran AFTER mutations and misclassified every row as 'unchanged'.
    Fixed by moving `count_result` to run BEFORE `close_stale` /
    `insert`. See loader.py `merge()` docstring.
  - Pattern 04 (Outbox): 8/8 pytest cases pass against Postgres 15.
  - Pattern 09 (VAT engine): 18/18 pytest cases pass, pure Python.
  - Pattern 10 (Workflow DSL): 26/26 pytest cases pass, pure Python.
  - Total: 61/61 tests green.
- **CI workflow** shipped at `.github/workflows/ci.yml` — matrix over
  patterns 01/04 (Postgres services container) and 09/10 (pure Python
  across 3.10/3.11/3.12). YAML validated locally.
- **Bundling script** at `scripts/bundle.sh` — produces
  `dist/pattern-library-<version>.zip` for the Polar download.
  Verified: builds a clean 108KB, 70-file archive with README/LICENSE/
  patterns-pro/docs and stamped VERSION file, no junk files leaked.

---

## Architecture — how a pattern is structured

Every pattern folder under `patterns-pro/NN-slug/` follows this exact
shape. Consistency across the 12 patterns is the load-bearing
"polish" that justifies the $79 vs. free portfolio-repo alternative.

```
patterns-pro/01-scd2-merge/
├── README.md            ← what/why/when-not-to/tradeoffs (~2000 words)
├── ADR.md               ← the architectural decision record from the
                           production system it was extracted from
├── src/                 ← minimal drop-in code
│   ├── __init__.py
│   ├── pattern.py       ← the reusable class/function
│   └── sql/             ← SQL fragments (Postgres + Snowflake variants
                           called out separately with a diff)
├── example/             ← a working end-to-end runnable demo
│   ├── run.py           ← `python example/run.py` should work with docker-compose up
│   ├── docker-compose.yml
│   └── seed.sql
├── tests/               ← pytest suite that runs against local Postgres or SQLite
│   ├── conftest.py
│   └── test_pattern.py
└── requirements.txt     ← minimal deps (SQLAlchemy, psycopg[binary], pytest)
```

**Rules the shape enforces:**
1. `src/` is the *only* thing the buyer copies into their project.
   Everything else (example, tests, ADR) stays in the pattern folder
   as reference. If a buyer needs `example/` to make the pattern
   work, we've failed to isolate `src/`.
2. `tests/` never depends on the buyer's infra. It brings its own
   Postgres via docker-compose OR runs against SQLite/in-memory
   where the pattern permits.
3. `ADR.md` names the production system the pattern was extracted
   from (linked to the Acilox Source repo) and any incidents that
   shaped the design. This is the "defend it in a code review"
   material that differentiates $79 from "reading the free
   portfolio repo."

---

## Core writing conventions

Applies to every pattern's README.md.

**Voice:** engineer-to-engineer. Direct. No breathless "revolutionary
paradigm" phrasing. If a pattern has a real tradeoff or a real
failure mode, name it.

**Structure of each pattern README:**
1. **What it does** (2-3 sentences, one code snippet in the shape of
   the drop-in API).
2. **When to use it** (bullet list of ~3-5 concrete triggers).
3. **When NOT to use it** (bullet list of ~2-4 alternatives that
   are better in adjacent situations — this is *load-bearing*: if
   the README doesn't tell you when the pattern is wrong, buyers
   don't trust the rest).
4. **How it works** (walkthrough of the code, with the 2-3 subtle
   correctness details called out — the ones that separate a
   working implementation from a broken-under-load implementation).
5. **Tradeoffs** (explicit table: axis → this pattern → alternative).
6. **How to adapt it to your system** (checklist of 4-6 things a
   buyer typically has to change: table names, column names, error
   handler, logging integration, metrics integration).
7. **Real-world provenance** (link to the ADR, link to the Acilox
   Source repo it came from).
8. **License note** (one-line reminder that this pattern is
   commercial-licensed — see root LICENSE).

**No emojis anywhere.** Consistent with rest of Acilox docs.

**No "Getting Started" / "Installation" boilerplate.** The pattern's
`src/` folder IS the getting-started — the README explains it.

---

## The pattern-to-portfolio-project map

Each pattern extracts a specific piece from a specific production
system. This map is the source-of-truth for "what came from where."
Refresh this section when adding new patterns.

| # | Pattern | Extracted from | Src reference |
|---|---|---|---|
| 01 | SCD-2 MERGE with idempotent UPSERT | multi-source-finance-etl | src/finance_etl/load/snowflake_loader.py |
| 02 | Kimball star + DAG-from-config factory | supply-chain-warehouse | src/warehouse/orchestration/ |
| 03 | Lambda-arch speed + batch reconciler | realtime-commerce-analytics | src/analytics/speed/, src/analytics/batch/ |
| 04 | Transactional outbox exactly-once | invoice-intelligence-hub | src/iih/outbox/ |
| 05 | HITL claim UPDATE...RETURNING | invoice-intelligence-hub | src/iih/queue/claim.py |
| 06 | Webhook HMAC + idempotency in txn | revenue-ops-automation-hub | src/revops/webhooks/ |
| 07 | Cross-cloud connector plugin | cross-cloud-data-sync | src/xcloud/connectors/, plugin registry |
| 08 | FHIR + EDI MPI matching | healthcare-data-integration | src/hdi/mpi/matcher.py |
| 09 | Country VAT rules engine (YAML, demo ships 8 countries) | invoice-intelligence-hub | src/iih/vat/ |
| 10 | YAML versioned workflow DSL | revenue-ops-automation-hub | src/revops/workflow/loader.py |
| 11 | Evidence-first PDF/DOCX extraction | vendor-contract-intel-hub | src/vci/extract/, src/vci/evidence/ |
| 12 | HIPAA Safe-Harbor 18-identifier mask | healthcare-data-integration | src/hdi/safe_harbor/ |

**Load-bearing rule:** we *lift* the pattern, we do NOT re-export
the portfolio code. Every pattern is written fresh in the smallest
independently-shippable form. That freshness is the value-add
buyers pay for.

---

## Cross-repo dependencies

**None.** Deliberately. The whole point is zero-infra.

- No dependency on `_shared/license-worker/` — this is a one-time
  digital download, not a licensed extension.
- No dependency on the `_shared/landing-template/` — the marketing
  page lives on `acilox.com/labs/pattern-library`, edited via
  [acilox-com-labs-changes.md](acilox-com-labs-changes.md).
- No dependency on Polar's license-key benefit — Polar's digital-
  product benefit (a downloadable file) is sufficient.

If a future decision adds a license check (e.g. to gate ADR access
to buyers), that's a v2 concern. v1 sells on trust + the license
text.

---

## Locked constraints (inherit from parent plan)

- **Commit email** always `acidb062@gmail.com`, never `dkumar191`
  (see [[commit-email]] memory).
- **Push method** for the `acilox/pattern-library` repo when created:
  gh CLI if authenticated as acilox; else PAT-in-URL never saved to
  disk per [[github-pat-handling]] memory.
- **Marketing surface** is `acilox.com/labs`, NOT `acilox.github.io`.
  Source repos stay untouched.
- **Build first → ship live → THEN launch.** No landing-page email
  waitlists. Once live on Polar + acilox.com/labs, the marketplace
  IS the demand signal.
- **$0-100 cash for next 90 days.** Organic only. No paid ads.
- **No enterprise chase.** Sell to individual engineers at $79.
  Their employers can reimburse.

---

## Pending work checklist (for the next agent)

Ordered by leverage. Each is a well-scoped chunk of ~2-4 hours.

### High leverage (do first)

- [x] **Complete pattern 01 (SCD-2 MERGE).** DONE (2026-07-01) —
      full folder shape shipped: loader, dialect-aware SQL builder,
      Postgres + Snowflake reference SQL, docker-compose Postgres
      example, 9-test pytest suite (idempotency, NULL transitions,
      mixed batch), ADR, and 8-section README.
- [x] **Write the pattern-catalog index** at [patterns-pro/README.md](../patterns-pro/README.md). DONE.
- [x] **Author 1 more pattern** to complete the initial trio-plus
      recommended for launch. DONE — pattern 10 (YAML workflow DSL)
      shipped 2026-07-01 with 26 tests all passing locally.
- [x] **Launch-copy.md** — Show HN + r/dataengineering + LinkedIn +
      Bluesky drafts. DONE 2026-07-01 at [docs/launch-copy.md](launch-copy.md).

### Medium leverage (do second)

- [ ] **Author patterns 02-08, 11, 12.** In batches of 3. Each is
      1-2 hours if you follow pattern-01's template.
- [x] **CI workflow** at `.github/workflows/ci.yml` — DONE 2026-07-01.
      Matrix over each pattern folder: patterns 01/04 run against a
      Postgres 15 services container; patterns 09/10 run pure Python
      across 3.10/3.11/3.12. Conftest reads DB URL from
      `PATTERN01_DB_URL` / `PATTERN04_DB_URL` env vars so the same
      tests work locally (against `brew services postgres`) and in CI.
- [ ] **Dependabot config** — same as Ledger.
- [ ] **CODEOWNERS** — pointing to @acilox.
- [ ] **Root package structure** — top-level `pyproject.toml` OR keep
      patterns fully independent. Decision: keep them independent —
      easier for buyers who only want one.

### Low leverage (do last / defer)

- [x] **Bundling script** — DONE 2026-07-01 at `scripts/bundle.sh`.
      Usage: `./scripts/bundle.sh 1.0.0` → produces
      `dist/pattern-library-1.0.0.zip`. Excludes __pycache__,
      .pytest_cache, .venv, .DS_Store, .git, .github/, scripts/.
      Verified 108KB clean archive with README/LICENSE/patterns-pro/docs
      and stamped VERSION file.
- [ ] **Marketplace assets** — hero image, screenshot of a pattern
      README rendered on GitHub, a 30-second gif of running one
      pattern's tests.
- [ ] **Cross-linking between patterns.** Some patterns compose well
      (outbox + HITL claim, YAML workflow + HMAC webhook). Cross-link
      in each README's "when to use" section once the second-half is
      written.

---

## Kill criteria (public, per [Acilox Labs plan](../../.claude/projects/-Users-dkumar191-Documents-Custom-Projects-portfolio/memory/acilox_labs_plan.md))

Post the number publicly whichever way it goes. Founders who kill
transparently earn trust for the next bet.

**Sunset the product if:**
- <20 sales in 90 days post-launch → the channel is wrong OR the
  product isn't a real need. Sunset means: leave the repo public as
  reference, remove the buy button, honor existing lifetime updates
  for 24 months, don't add new patterns.

**Double down if:**
- >100 sales in 90 days → build pattern-library-vol-2 with 8-12
  additional patterns (e.g. streaming, ML feature stores,
  reverse-ETL, CDC).
- >50 sales in 90 days AND >5 requests for a specific bundled
  add-on → build that add-on as $29 upgrade.

**Hold if:**
- 20-100 sales in 90 days → maintain, respond to bug reports, add
  patterns only when buyers request the same thing twice.

---

## What NOT to do

- **Don't re-export code from the portfolio verbatim.** Every pattern
  is *distilled* — smaller, cleaner, more opinionated. If a pattern
  is more than ~400 lines of Python, it's too much; the buyer wants
  a starter, not a framework.
- **Don't add a licensing / DRM layer to the patterns themselves.**
  We sell on trust + license text. If someone pirates the zip,
  chasing them is a worse use of time than writing pattern 13.
- **Don't add hosted services** (a "run your pattern in the cloud"
  offering). Violates the "no hosted SaaS" locked constraint. If a
  buyer wants that, direct them to consulting.
- **Don't chase enterprise.** A $299/yr "team" tier is not the
  answer — the license already permits unlimited use inside the
  Buyer's Company for the one-time $79. If a 200-person team buys
  once and shares, that's the pricing working correctly, not a bug.
- **Don't spam the portfolio repos with cross-links to the Pattern
  Library.** Source stays clean. One README line pointing to
  `acilox.com/labs` is enough.
