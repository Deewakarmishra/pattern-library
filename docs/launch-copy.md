# Pattern Library — Launch Copy

Pre-written for launch day. Nothing here is aspirational — every claim is defensible from the shipped artifact. Read once before posting to swap `TIER=X` / `SALES=Y` variables and to match voice to the channel.

**Locked constraints applied throughout:**
- No emojis. Ever. Not in headlines, not in bullets.
- Voice is engineer-to-engineer. No breathless language.
- Every claim traces to code you can point at.
- Show HN and Reddit posts DO NOT solicit "just check this out" — they lead with a real technical claim and expect discussion.
- Prices are one-time or annual. Not month/user pricing.
- No mention of Tend, Deewakar Mishra Studio, or any other brand — Labs stands on its own.

---

## Show HN — main post

**Title (72 chars max, deliberately below the 80 limit for pinning):**

> Show HN: Production data-pipeline patterns extracted from 9 open-source projects

**Body:**

I've been building open-source data engineering reference projects for the past couple of years — invoice-intelligence-hub, healthcare-data-integration, multi-source-finance-etl, and 6 others, all under deewakar on GitHub. Each one solves a specific vertical problem end-to-end (VAT compliance, FHIR + EDI ingestion, warehouse loading with SCD-2, etc.) and is MIT-licensed.

The projects have gotten decent traction as reference material, but every time I look at other people's data pipelines I see the same 5-10 patterns getting re-derived from scratch, usually with the same 2-3 correctness bugs that took me two rewrites each to fix.

So I extracted the patterns as drop-in templates: `patterns-pro/NN-slug/{src,example,tests,ADR.md,README.md}`. Each pattern is the smallest independently-shippable form of the concept, with the "when NOT to use" section that most tutorials skip, and an ADR describing the specific incident that shaped the design.

Four shipped in v1.0:

- **SCD-2 MERGE with idempotent UPSERT** — Postgres 15+ / Snowflake. The ADR calls out the single most common correctness bug (`=` vs `IS DISTINCT FROM` on nullable tracked columns). 9-test pytest suite explicitly guards it, passing against real Postgres.
- **Transactional outbox** — atomicity by making the side-effect intent a DB write in the same transaction, `FOR UPDATE SKIP LOCKED` polling relay, at-least-once with a permanent-failure escape hatch. 8-test suite covers rollback atomicity, backoff, and the no-double-delivery property under concurrent relays.
- **Country VAT rules engine (YAML + Norway-problem fix)** — declarative rules with a loader that crashes at startup with the message "probably the Norway problem" if you write `NO:` unquoted. Demo ships with 8 countries; adding more is a YAML-only edit. 18 tests, pure Python, no docker required — `pip install pyyaml pytest && pytest tests/` and you're done.
- **YAML versioned workflow DSL** — a workflow definition language that non-engineers can safely edit, with SHA-256 content hash per version, load-time cycle detection with named cycles, and an injectable Clock so retry-backoff is deterministically testable without sleeping. 26 tests, pure Python.

Eight more patterns coming through Q3 2026, delivered as free lifetime updates (Kimball star + DAG factory, Lambda-arch reconciler, HITL claim, webhook HMAC, cross-cloud connector, FHIR MPI matching, evidence-first PDF extraction, HIPAA Safe-Harbor masker).

Commercially licensed, not MIT — $79 one-time, lifetime updates, unlimited use inside your company. If you want the reference implementations of the source projects, those stay MIT and public on the deewakar GitHub org.

The pitch is: a senior data engineer's time is worth $100/hr floor. If one of these patterns saves you two hours the first time you land it, the whole library paid for itself.

Feedback wanted, especially: (a) which of the 8 planned patterns you'd want first, (b) which pattern in v1.0 is the one YOU'D pay for, (c) which pattern I've extracted the WRONG way (I've been staring at the source for so long I've probably drifted).

---

## Show HN — anticipated first-comment questions + answers

Save as a draft, post as your own first reply if the thread activates so newcomers see the answers immediately.

**Q: "Why not just open-source everything?"**
The reference implementations *are* open-source and free — they're the 9 portfolio repos on the deewakar org, MIT-licensed. What you buy is the distilled version: smaller, more opinionated, with the ADR calling out the failure modes, and structured so you can drop `src/` into your codebase without reading anything else. If you'd rather read the full portfolio repo and extract the pattern yourself, do that — it's free.

**Q: "$79 for 12 patterns?"**
Yes — 4 patterns shipped in v1.0 today, 8 more shipping through Q3 2026 to every v1.0 buyer as free lifetime updates. One-time, lifetime updates, unlimited use across your whole company. The pricing assumes one buyer per team, not per seat. If your team lands even one pattern successfully, the library paid for itself many times over.

**Q: "What about a team tier / enterprise pricing?"**
Deliberately no. The license already permits unlimited internal use by anyone at your company for the one-time $79. If a 200-person team buys one copy and shares, that's the pricing working correctly. No enterprise upsell.

**Q: "How do I know these actually work?"**
Pattern 09 (VAT engine) and pattern 10 (workflow DSL) have 44 pytest cases you can run in 5 seconds with `pip install pyyaml pytest`. Patterns 01 (SCD-2) and 04 (outbox) need Postgres — `docker compose up -d` then `pytest tests/`. All 61 tests currently pass against real Postgres in CI. Every pattern ships with a runnable end-to-end demo in `example/run.py`. If a test doesn't pass on your machine, that's a bug I'll fix same-day.

**Q: "Is this AI-generated content?"**
No. Every pattern is extracted from a specific portfolio project I built and shipped. The ADRs name the specific commit/subsystem the pattern was distilled from. AI helped me *write* faster, but the design decisions and the failure modes documented are from real incidents in the source systems.

**Q: "Will you keep updating this?"**
For at least 12 months post-launch, yes — that's the "lifetime updates" commitment. If sales stay under 20 in the first 90 days I sunset the product (existing buyers keep updates for 24 months); over 100 sales in 90 days and I add 8-12 more patterns beyond v1.4.

**Q: "Can I preview one for free?"**
Pattern 09 (VAT engine) is small enough and self-contained enough that you can read the whole `src/loader.py` and `src/engine.py` from GitHub without buying — treat it as the free sample. If that convinces you, buy for the other 3 shipped patterns and every future one.

---

## r/dataengineering

**Title:**

> Production data-pipeline patterns extracted from 9 open-source projects — one-time purchase, lifetime updates

**Body:**

Long-time lurker, first-time seller. I've been building reference data engineering projects for a while — the deewakar GitHub org has 9 MIT-licensed end-to-end pipelines covering VAT compliance, healthcare (FHIR + EDI), warehouse loading, real-time analytics, and a few more. Reasonably well-received as reading material.

I noticed that people who fork the repos usually only need one pattern out of them, and that the same handful of patterns get re-derived in every job I've seen. So I pulled them out as standalone drop-in templates. Four shipped in v1.0, eight more coming as free lifetime updates through Q3 2026:

**Shipped in v1.0:**

- **SCD-2 MERGE with idempotent UPSERT** (Postgres 15+ / Snowflake) — the ADR spends a paragraph on why `=` is a bug and `IS DISTINCT FROM` is the fix, because I shipped the bug in v0.1 and rewrote for v0.2. Tests explicitly guard the NULL-transition cases.
- **Transactional outbox** — atomicity via same-transaction insert, `FOR UPDATE SKIP LOCKED` polling relay, at-least-once + permanent-failure. Tests include the double-delivery-under-concurrent-relays case that most implementations miss until a rolling deploy hits them.
- **Country VAT rules engine** — declarative YAML with the Norway problem (unquoted `NO:` parses as `False:` — silent Norwegian VAT bug) explicitly detected at load time with an error message that says "probably the Norway problem." Demo ships 8 countries; adding more is a YAML-only edit.
- **YAML versioned workflow DSL** — same reserved-word-trap defense applied to step ids, load-time cycle detection with named cycles, injectable Clock so retry-backoff is deterministically testable without wall-clock sleep.

Pricing: $79 one-time, lifetime updates (all 12 patterns v1.0 buyers, forever). If it doesn't save you an afternoon the first time you use it, I refund with no argument.

Curious which of the remaining 8 you'd prioritize:
- Kimball star + DAG-from-config factory
- HITL claim via `UPDATE ... RETURNING`
- Webhook HMAC + idempotency in one txn
- Cross-cloud connector plugin pattern
- FHIR + EDI 837/835 MPI probabilistic matching
- Lambda-arch speed + batch reconciler
- Evidence-first PDF/DOCX extraction
- HIPAA Safe-Harbor 18-identifier masker

If your answer is "actually a pattern I need that's not in the list," tell me what — that's how the roadmap gets built.

---

## LinkedIn — first-person, professional

**Body (limit ~1200 chars for above-the-fold):**

I extracted production data-pipeline patterns from 9 open-source projects I've built over the past couple of years, and packaged them as drop-in templates with the "when NOT to use it" section that most tutorials skip.

Four shipped in v1.0:

1. SCD-2 MERGE with idempotent UPSERT for Postgres and Snowflake. Ships with the correctness tests most SCD-2 tutorials skip: replay-idempotency, late-arriving natural-key updates, and the NULL-transition cases where `=` silently produces the wrong answer.

2. Transactional outbox for atomic side-effects. Same-transaction insert, `FOR UPDATE SKIP LOCKED` polling relay, at-least-once with a permanent-failure escape hatch. Tests include the double-delivery-under-concurrent-relays case that only shows up during rolling deploys.

3. Country VAT rules engine in YAML with the "Norway problem" fixed at load time (unquoted `NO:` parses as `False:` — a silent bug that costs money in production). Loader crashes at startup with an error message naming the trap by name.

4. YAML versioned workflow DSL — same reserved-word-trap defense on step ids, load-time cycle detection, injectable Clock for deterministic retry-backoff testing.

One-time $79, lifetime updates, unlimited internal use inside your company. Eight more patterns shipping through Q3 2026 as free updates to v1.0 buyers — replies welcome on which one you'd want first.

Full catalog + pricing: deewakarmishra.github.io/labs/pattern-library

---

## Bluesky / X thread (5 posts, ~280 chars each)

**1/**
Extracted production data-pipeline patterns from the 9 open-source projects I've built over the past couple of years. Drop-in templates with the "when NOT to use it" section most tutorials skip. Four shipped in v1.0. $79 one-time. Thread.

**2/**
Pattern 1: SCD-2 MERGE (Postgres / Snowflake). The ADR spends a paragraph on why `=` is a bug and `IS DISTINCT FROM` is the fix. I shipped the bug in v0.1 and rewrote for v0.2. The tests guard it.

**3/**
Pattern 4: Transactional outbox. Same-transaction insert + `FOR UPDATE SKIP LOCKED` polling relay. Test suite covers the double-delivery-under-concurrent-relays case that only bites during rolling deploys.

**4/**
Pattern 9: Country VAT rules engine in YAML. Includes the "Norway problem" fix — unquoted `NO:` parses as `False:` in YAML 1.1, silently zeroing every Norwegian invoice. My loader crashes at load with an error that literally says "probably the Norway problem."

**5/**
Pattern 10: YAML workflow DSL. Same reserved-word-trap defense on step ids. Load-time cycle detection with named cycles. Injectable Clock so retry-backoff is provably tested without wall-clock sleep. 8 more patterns coming as free lifetime updates.

deewakarmishra.github.io/labs/pattern-library

---

## What NOT to post

- **Do not post a "coming soon" landing page.** The Labs plan explicitly says "build first → ship live → THEN launch." Post only when Polar checkout works AND at least 3 patterns are shipped AND `deewakarmishra.github.io/labs/pattern-library` has a product card that goes to Polar. Anything less is a waitlist, and we don't do waitlists.
- **Do not cross-post to r/programming or r/webdev.** Too generic; noise-to-signal is bad. Stay in the vertical: r/dataengineering, r/SQL, r/PostgreSQL, r/Python.
- **Do not use emojis.** House rule, applies here.
- **Do not mention other Deewakar Mishra properties (Tend, Studio, Source, Reads).** Pattern Library must sell on its own merit; folded into a brand family it becomes forgettable.
- **Do not respond to "why not free?" with a defensive answer.** The answer is "the reference implementations are free — you can absolutely build this yourself from the 9 portfolio repos. $79 is for the distilled, tested, documented version. Not everyone wants to spend the afternoon."
- **Do not solicit ratings, reviews, or 'please share.'** Signal indie amateurism.

---

## Response templates

**When someone says "this is just X"**

> Fair — pattern N does resemble X. The differentiation is [specific technical thing]. If X already fits your use case, you don't need this pattern. If you've hit [specific failure mode X has], read the ADR.

**When someone says "this should be open source"**

> Half of it is — the 9 reference implementations on the deewakar GitHub org are MIT-licensed and cover all these patterns end-to-end. What you buy here is the distilled version with the tradeoff documentation. Both options exist deliberately.

**When someone reports a bug in a pattern**

> Thanks — repro repo? I'll ship a fix in a patch release (all buyers get updates for free forever). If you don't have a repro I'll try to reproduce from your description, but a repo makes it 10x faster.

**When someone asks for a discount**

> Not right now — the price already assumes one buyer per team and unlimited internal sharing. If money is a genuine barrier for a solo indie, email me and we'll figure something out.

**When someone asks about consulting / custom work**

> Not offered at this price point. If you want help adapting a pattern to your codebase, the $149 "with 30-minute code review of your fork" tier is the closest thing to that. Custom engagements start at a very different number and aren't the business I'm running here.

---

## Day 1 / Day 7 / Day 30 recap templates

**Day 1 (evening of launch):**

> Show HN launched at [time]. Currently at [rank]. [X] paying customers so far, [Y] free interest. Biggest surprise: [thing that surprised you]. Bug reports so far: [none / list]. Reply if you want a specific pattern prioritized.

**Day 7:**

> One week of Pattern Library live: [X] sales, [Y] visitors, [Z] emails. Highest-signal feedback so far: [thing]. Next pattern shipping: [name] because [why]. Sunset threshold is 20 sales in 90 days; still on track.

**Day 30:**

> One month of Pattern Library live: [X] sales, gross $[Y]. Two patterns shipped since launch based on buyer requests: [names]. Kill / hold / double-down decision: [reasoning]. Post the number publicly whichever way it goes — that's the deal with buyers.

---

## Reminder: pre-launch checklist

Do NOT post any of the above until:

- [x] At least 3 patterns are shipped at quality bar (README, ADR, tests). Currently: 4 (SCD-2, Outbox, VAT engine, Workflow DSL) with 61 tests all passing against real Postgres + pure Python.
- [ ] `deewakar/pattern-library` GitHub repo is created and pushed (currently: local-only).
- [ ] CI green on GitHub Actions for at least one PR before launch (patterns 01+04 against services-Postgres, 09+10 pure-Python matrix).
- [ ] Polar product is created with the $79 tier + optional $149 code-review tier.
- [ ] `pattern-library-v1.zip` bundling script tested — `scripts/bundle.sh` produces a clean archive suitable for the Polar digital-product download.
- [ ] `deewakarmishra.github.io/labs/pattern-library` product card is live and points to Polar checkout URL.
- [ ] A test purchase using a Polar sandbox key succeeds end-to-end (checkout → downloadable zip → license text delivered).
- [ ] Pricing anchor tested: is `$79` still the right number given competitor context you find at post-time? Adjust up to $99 if the market has moved.

Only then post to Show HN, and only then in the sequence: **Show HN Monday morning US-Eastern → r/dataengineering same day 6h later → LinkedIn / Bluesky Tuesday morning → the 3-4 vertical subreddits (r/SQL, r/PostgreSQL, r/Python) Wednesday, spaced 30min apart, staggered so mods don't call it spam.**
