# Pattern Library v2 — Restructure & Expansion Todos

**Status:** planning committed, execution not yet started.
**Origin:** feedback session 2026-07-02 — v1.0 verified production-ready
but scope too narrow (senior-only) and feature set too thin to defend
$79 against Udemy/Educative alternatives.
**Objective:** 2-3x expected revenue by widening TAM (three tiers) and
deepening value at zero additional infra cost, without breaking the
current shipped v1.0 artifact.
**Revision history:** v2 draft trimmed 2026-07-02 per user feedback —
no videos (can't produce), SEO deferred, all prices capped at $99,
Team tier reframed as executable CLI toolkit not static docs, feature
bloat cut.

---

## Locked decisions (revised)

- **Zero additional infra cost.** Every new feature ships as content in
  the zip, a static asset on `deewakarmishra.github.io/labs`, or a pure-Python CLI.
  No servers, no databases, no hosted anything.
- **All pricing ≤ $99.** No founding/regular split. Flat pricing per
  tier is cleaner for a first launch.
- **No video content.** Cannot be produced reliably. Substitute with
  animated GIFs (asciinema → gif) and rich static screenshots.
- **Team tier is executable, not documentation.** The team assets ship
  as interactive CLI tools that run on the buyer's machine. Static
  markdown is a supporting artifact only.
- **Ship in vertical slices.** One tier fully polished → launched →
  then next. Do NOT ship all three tiers half-done.
- **No feature bloat.** Every addition must earn its place; the trim
  list at the end of this doc captures what we deliberately chose NOT
  to build.
- **SEO deferred to post-launch.** Free-content SEO surface is
  captured in the "Deferred" section, not the execution path.
- **Marketing surface stays `deewakarmishra.github.io/labs/pattern-library`.**
  Source repos untouched. No paid ads.

---

## Product architecture

| Tier | Persona | Price | Core promise |
|---|---|---|---|
| **Learn** | Junior / bootcamp / career-switcher / student | $39 | "Understand these 12 patterns well enough to build them yourself and pass a senior data-engineer interview." |
| **Pro** | Senior data / backend engineer | $79 | "Drop-in production code + ADR-quality tradeoff analysis for your code review." |
| **Team** | Engineering manager, tech co-founder, freelance consultant | $99 | "Onboard, quiz, and code-review your team on these patterns from your terminal — no docs to organize." |

Cross-tier revenue math:
- Mid-case: 100 Learn + 200 Pro + 100 Team = $29.5K net
- Good-case: 250 + 400 + 200 = $61K net
- Bust: <30 total sales in 90d across all tiers = sunset

---

## Phase 0 — Restructure the existing v1.0 (2-3 sessions)

Before adding tiers, restructure the current repo so it can host three
tiers cleanly.

### 0.1 Repo restructure

- [ ] Rename `patterns/` → `patterns-pro/`
- [ ] Create `patterns-learn/` — will hold Learn tier tutorials
- [ ] Create `team-toolkit/` — will hold Team tier executable CLIs
- [ ] Create `shared/` — glossary, decision-tree, anti-patterns
      catalog. Used by all tiers, ships with every zip.
- [ ] Update `scripts/bundle.sh` to accept `--tier learn|pro|team|all`
      flag. Each tier produces a separate zip; `all` produces a
      backup bundle.
- [ ] Update `.github/workflows/ci.yml` matrix to still test
      `patterns-pro/*` plus new `patterns-learn/*` (tutorial code)
      and `team-toolkit/*` (CLI tools).

### 0.2 Universal quality lifts (apply to every existing pattern)

Apply to all 4 shipped patterns (01, 04, 09, 10). Same for the 8
still to ship.

- [ ] **One-command setup script** per pattern (`bin/setup.sh`) —
      checks prereqs, creates venv, installs requirements, seeds DB,
      runs example.
- [ ] **`.env.example`** for every pattern — buyers configure via env
      vars, not by editing code.
- [ ] **"Common mistakes" section** in each README — 3-5 mistakes
      seen in code reviews when engineers implement this pattern from
      scratch. Absorbs what would otherwise be a separate incident-
      runbook document.
- [ ] **"Interview question you'll be asked"** section — 2-3
      questions a senior interviewer would ask. Doubles as
      cross-sell to Learn tier.
- [ ] **"Before you start" block** at the top of every README —
      required tools, versions, install commands per OS, and how to
      verify. No "obviously you have Docker installed."
- [ ] **Pattern-selector decision tree** at `shared/which-pattern.md`
      — a series of Y/N questions leading to the right pattern.

### 0.3 Documentation rendering

- [ ] Set up MkDocs Material (free, static) to render docs as a
      website. Deploy to `deewakarmishra.github.io/labs/pattern-library/docs/` via
      GitHub Pages or Cloudflare Pages.
- [ ] Free-tier content (glossary, decision tree, one full sample
      pattern) is publicly readable. Paid content lives in the zip
      only — not on the web.

---

## Phase 1 — Learn tier ($39) (4-5 sessions)

**Persona:** self-taught / bootcamp grad / junior engineer 0-3 YOE.
Wants to understand these patterns from first principles and pass
their next interview.

**Format:** tutorial-first. Each pattern is taught in three layers.

### 1.1 Tutorial content (per pattern × 12)

- [ ] **`patterns-learn/NN-slug/README.md`** — the story: what breaks
      without this pattern, a real incident narrative (300-500 words).
- [ ] **`patterns-learn/NN-slug/build-it/`** — 5 numbered checkpoints
      (`step-01.md`, `step-01-solution/`, etc.). Buyer works through
      each, comparing to the solution.
- [ ] **`patterns-learn/NN-slug/quiz.md`** — 10 conceptual questions
      with answers hidden behind `<details>` tags.
- [ ] **`patterns-learn/NN-slug/glossary.md`** — 5-10 terms this
      pattern introduces, defined in plain English.
- [ ] **`patterns-learn/NN-slug/animated-demo.gif`** — asciinema
      recording of the pattern running, converted to gif. Embedded in
      README.

### 1.2 Learn-tier bonus content

- [ ] **`patterns-learn/interview-prep/`** — 60 real-world data
      engineer interview questions across the 12 patterns, with
      model answers. This is the piece that makes juniors buy.
- [ ] **`patterns-learn/portfolio-projects/`** — 3 mini-project
      ideas that combine 2-3 patterns each, so the buyer has resume
      material.

### 1.3 Learn-tier packaging

- [ ] Learn zip: `patterns-learn/` + `shared/` + simplified reference
      code (~40% of Pro's code volume). Excludes Pro's ADRs, Snowflake
      variants, advanced tests.
- [ ] `scripts/bundle.sh --tier learn` produces
      `dist/pattern-library-learn-<v>.zip`.

### 1.4 Learn-tier landing page & Polar product

- [ ] Product card at `deewakarmishra.github.io/labs/pattern-library-learn`
- [ ] Copy angle: "Learn the 12 data pipeline patterns senior
      engineers derive at every job. Interview-ready in a weekend."
- [ ] Free preview: full pattern-01 tutorial publicly viewable — the
      lead magnet.
- [ ] Polar product: $39, digital-download benefit.

---

## Phase 2 — Pro tier ($79) (5-7 sessions)

**Persona:** unchanged from v1.0 — senior data/backend engineer.

**Current state:** 4 patterns shipped, 8 planned. Phase 0 quality
lifts apply. This tier is being deepened, not restructured.

### 2.1 Ship the 8 remaining Pro patterns

Same shape / quality bar as 01, 04, 09, 10. Cadence: 1 per session.

- [ ] Pattern 02 — Kimball star + DAG-from-config factory
- [ ] Pattern 03 — Lambda-arch speed + batch reconciler
- [ ] Pattern 05 — HITL claim UPDATE...RETURNING
- [ ] Pattern 06 — Webhook HMAC + idempotency in txn
- [ ] Pattern 07 — Cross-cloud connector plugin
- [ ] Pattern 08 — FHIR + EDI MPI matching
- [ ] Pattern 11 — Evidence-first PDF/DOCX extraction
- [ ] Pattern 12 — HIPAA Safe-Harbor 18-identifier mask

### 2.2 Pro-tier cross-pattern integration guides

Two, not five. Focus on the compositions buyers will actually build.

- [ ] **Outbox + HITL Claim** (04 + 05) — resilient work queue.
- [ ] **VAT Engine + Webhook HMAC** (09 + 06) — compliance-integrated
      billing.

### 2.3 Pro-tier packaging & pricing

- [ ] `scripts/bundle.sh --tier pro` → `dist/pattern-library-pro-<v>.zip`.
- [ ] Polar product: $79 flat, one-time. No founding coupon —
      cleaner launch story.

---

## Phase 3 — Team tier ($99, executable toolkit) (4-5 sessions)

**Persona:** engineering manager, tech co-founder, freelance data
consultant. Has $99 discretionary budget without approval.

**Core promise:** "Onboard, quiz, and code-review your team on these
patterns without me writing curriculum from scratch — all from the
terminal, no docs to organize."

**Key twist per user feedback:** Team assets ship as **executable CLI
tools**, not static PDFs. Managers run them on their machines; each
tool operates on the buyer's team roster / progress state stored
locally.

### 3.1 The Team toolkit CLIs

All Python 3.10+, single-file where possible, packaged in
`team-toolkit/`.

- [ ] **`bin/onboard`** — interactive 30-day new-hire onboarding
      walker. Manager creates a "trainee profile" (name, start date,
      seniority level), then each day the trainee runs `onboard today`
      and gets that day's reading + exercise + code-review focus.
      Progress persists to a local JSON file. Manager can run
      `onboard status --trainee alice` for a progress dashboard.
- [ ] **`bin/quiz`** — interactive quiz CLI running the 120-question
      interview bank. Modes: `quiz random`, `quiz pattern NN`,
      `quiz difficulty senior`, `quiz mock-interview` (5 random,
      timed, scored).
- [ ] **`bin/review`** — code-review checklist prompt. `review NN`
      prints the per-pattern review checklist as a fillable form;
      `review save` saves the completed review to a local file the
      reviewer can paste into the PR.
- [ ] **`bin/adr`** — ADR generator. `adr new NN` fills in a
      pre-templated ADR for the pattern with placeholders for local
      decisions.
- [ ] **`bin/plan`** — team ramp planner. Given team size + timeline,
      generates a Gantt-like markdown schedule for who reads which
      pattern in what week.

Each CLI is intentionally small (< 500 lines) and self-contained. All
share a common tiny `team_toolkit/` Python package for JSON
persistence + CLI-argument parsing.

### 3.2 Static Team-tier content (supporting the CLIs)

- [ ] **`team-toolkit/interview-bank.json`** — 120 questions with
      answers, tags (junior/mid/senior, pattern-N). Consumed by
      `bin/quiz`. Also viewable as `interview-bank.md` for browsers.
- [ ] **`team-toolkit/onboarding-curriculum.json`** — 30-day schedule
      with per-day readings/exercises. Consumed by `bin/onboard`.
- [ ] **`team-toolkit/review-checklists.json`** — per-pattern review
      checklists. Consumed by `bin/review`.
- [ ] **`team-toolkit/adr-templates/`** — 12 fill-in-the-blank ADR
      Markdown files. Consumed by `bin/adr`.
- [ ] **`team-toolkit/mentor-guide.md`** — one-page guide for
      mentors: what to discuss during 1:1s, common misconceptions,
      review focus areas.

### 3.3 Team-tier packaging & pricing

- [ ] `scripts/bundle.sh --tier team` → `dist/pattern-library-team-<v>.zip`
      — contains everything in Pro + all of `team-toolkit/`.
- [ ] Polar product: $99 flat, one-time. No founding coupon.
- [ ] Landing copy angle: "Everything in Pro, plus the terminal
      toolkit that onboards, quizzes, and reviews your team without
      you writing a single doc."

### 3.4 Team-tier support model (bounded)

- [ ] Include: 90 days of email support at 3-business-day SLA.
- [ ] Include: invite to a private GitHub Discussions space (free,
      part of the repo).
- [ ] Do NOT include: sync consulting calls, Slack, Discord,
      real-time chat. Async only. Set expectation explicitly on the
      landing page.

---

## Phase 4 — Ease-of-use lifts (universal) (2-3 sessions)

Apply to all tiers. Non-techy buyers should hit zero friction.

### 4.1 One-command install experience

- [ ] Top-level `install.sh` (macOS + Linux) that: checks Python
      version, offers to install missing tools (Docker via Homebrew /
      apt), sets up venv, installs all pattern requirements at once.
- [ ] Top-level `install.ps1` for Windows PowerShell parity.
- [ ] `TROUBLESHOOTING.md` with the 20 most common install errors
      and copy-pasteable fixes.

### 4.2 Docker Compose "everything runs" mode

- [ ] Top-level `docker-compose.yml` that spins up Postgres, seeds
      it for every pattern, and exposes a `make run-example NN`
      target. Buyer runs `docker compose up` then
      `make run-example 01` — sees the pattern execute. No Python
      setup, no psycopg install.

### 4.3 Verification script

- [ ] `bin/verify` — health-checks the whole library, reports which
      patterns are runnable in the current environment and what's
      missing.

### 4.4 Web-based reading

- [ ] MkDocs site (from Phase 0.3) is the primary reading surface.
      Zip is for code and offline reference.

---

## Phase 5 — Sales infrastructure & Polar setup (1-2 sessions)

Same effort as v1, three products instead of one.

### 5.1 Three Polar products

- [ ] Learn — $39, digital download, `pattern-library-learn-<v>.zip`
- [ ] Pro — $79, digital download, `pattern-library-pro-<v>.zip`
- [ ] Team — $99, digital download, `pattern-library-team-<v>.zip`

### 5.2 Cross-sell configuration

- [ ] Learn checkout: "Ready for the production version? Upgrade to
      Pro for $50" (bumps Learn → Pro at $89 combined).
- [ ] Pro checkout: "Buying for your team? Team tier adds the
      terminal toolkit for $99."
- [ ] Post-purchase email (Buttondown-triggered): pattern-of-the-week
      digest, upsells next tier at day 14 and day 45.

### 5.3 deewakarmishra.github.io/labs product cards

- [ ] Three separate product cards. Each with hero, feature list,
      FAQ, checkout button.
- [ ] Comparison table: what's in Learn vs Pro vs Team.
- [ ] "Bundle all three for $199" pricing card appears only after 50
      Pro sales (avoid confusing initial buyers).

### 5.4 Verification

- [ ] Test purchase on each of the three products (refund each after).
- [ ] Verify zip downloads correctly for each.
- [ ] Verify Buttondown auto-tags buyers with their tier.

---

## Phase 6 — Launch sequence (4-5 weeks)

Sequence tiers for maximum discovery + minimum overwhelm.

- [ ] **Week 1:** Ship Phase 0 restructure. Ship Phase 4 ease-of-use
      lifts.
- [ ] **Week 2:** Learn tier goes live (broadest audience, lowest-
      friction purchase). Launch on Reddit + Show HN + dev.to.
- [ ] **Week 3:** Pro tier v2 goes live. Show HN "here's the
      production version" post. Submit to Data Engineering Weekly,
      Postgres Weekly, Python Bytes.
- [ ] **Week 4:** Team tier goes live. LinkedIn + Show HN post
      leading with the terminal-toolkit angle (novelty).
- [ ] **Week 5+:** Continue shipping remaining Pro patterns weekly.
      Each new pattern = fresh launch shot for whichever tier gets
      the new pattern.

---

## Phase 7 — Metrics & kill criteria

Track weekly. Post publicly at the 90-day mark whichever way it goes.

### 7.1 Per-tier kill criteria (90 days post-launch)

- [ ] **Learn:** <30 sales → sunset (Udemy/Educative competition too
      strong).
- [ ] **Pro:** <20 sales → sunset (unchanged from v1.0 plan).
- [ ] **Team:** <10 sales → sunset (CLI toolkit angle didn't land).

### 7.2 Portfolio-level gates

- [ ] **<$3K total net 90 days** → sunset all three, keep repo as
      credibility asset.
- [ ] **$3K-$15K total net 90 days** → maintain, don't add tiers.
- [ ] **>$15K total net 90 days** → build Volume 2 across all three
      tiers.
- [ ] **>$40K total net 90 days** → revisit "AGENTS.md-style"
      adjacent products and consider bundle SKUs.

### 7.3 Attribution tracking

- [ ] Every landing page carries a UTM. Every Polar sale tags source.
- [ ] Weekly dashboard: sales by tier, by source (HN / Reddit /
      Google / newsletter / direct).

---

## What we're NOT building (explicitly cut, not deferred)

- **No videos.** I can't produce them reliably.
- **No Snowflake / BigQuery variants beyond what pattern 01 already
  has.** Postgres primary. Buyers on other warehouses adapt.
- **No load-test harness / failure-injection tests / chaos mode.**
  Current unit + integration tests are the correctness bar.
- **No Terraform snippets, multi-CI-provider templates, Kubernetes
  manifests.** Single GitHub Actions example is enough.
- **No take-home assignments / system-design interview prompts.**
  The 60/120 question interview bank is the ceiling.
- **No incident runbooks as separate documents.** Folded into each
  pattern's "Common mistakes" section.
- **No 5 cross-pattern integration guides.** Two, focused.
- **No sync consulting calls, Discord, Slack.** Email + GitHub
  Discussions only.
- **No affiliate program.** Support / accounting burden not worth it
  at $99 max price point.
- **No enterprise sales motion.** $99 max, self-serve only.
- **No changing the license text.** Current commercial license
  covers all three tiers.

---

## Deferred to post-launch (not in critical path)

These are good ideas that DON'T ship in v2. Revisit only after
launch data comes in.

- **Free SEO surface** — anti-patterns page, decision-tree web page,
  glossary, per-pattern SEO tutorials. High-leverage but requires
  writing 8+ long-form pages and doesn't gate launch.
- **Newsletter (Buttondown)** — set up basic list at launch for
  post-purchase emails; skip weekly cadence until we have subscribers.
- **Serialized dev.to articles** — one per pattern. Do organically as
  each Pro pattern ships, not as a launch requirement.
- **Bundle SKU pricing** — "get all three for $199." Wait for 50 Pro
  sales first.
- **Volume 2** — streaming, ML, reverse-ETL patterns. Only if
  90-day total > $15K.

---

## Execution order (for me when we start)

1. **Phase 0** — repo restructure + universal quality lifts
2. **Phase 4** — ease-of-use lifts (do BEFORE Learn so Learn ships polished)
3. **Phase 1** — Learn tier build
4. **Phase 3** — Team tier CLIs (parallel with Phase 2 shipping)
5. **Phase 2** — Pro tier expansion (8 remaining patterns, one per session)
6. **Phase 5** — Polar setup (waits on your Polar account signup)
7. **Phase 6** — launch sequence
8. **Phase 7** — measure & iterate

Estimated total: ~20-25 focused sessions. Cadence entirely under your
control.

---

## Confirmed decisions (from 2026-07-02 feedback)

- Videos: dropped, cannot be produced reliably
- SEO pages: deferred to post-launch
- Team tier: $99 flat, fully executable CLI toolkit
- All pricing capped at $99, no founding/regular splits
- No feature bloat — trim list above is final

## What's already done from v1.0 (carries into v2 as-is)

- 4 patterns shipped and tested (01, 04, 09, 10) — 61/61 tests green
- CI workflow (matrix over patterns + Python versions + Postgres)
- Bundling script (needs `--tier` flag added in Phase 0)
- Commercial license text
- Launch-copy templates (need per-tier variants added at Phase 5)
- Cold-start handoff (`docs/AGENTS.md`)
