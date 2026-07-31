# ADR — YAML versioned workflow DSL

**Status:** Adopted (pattern-10, v1.0).
**Extracted from:** [revenue-ops-automation-hub](https://github.com/Deewakarmishra/revenue-ops-automation-hub) — `src/revops/workflow/loader.py`.

## Context

Operations, marketing, and customer-success teams inside a growing SaaS end up owning a lot of *workflows*: a signup triggers a welcome flow; a trial ending triggers a renewal outreach flow; a payment failing triggers a dunning flow; a support ticket closes and triggers a CSAT survey flow. Each of these is a small step graph — a handful of side effects with dependencies between them, per-step retry policies, and per-step error handling.

Two failure modes recur when engineers own these workflows in code:

- Every workflow tweak is a code deploy. That's fine at first and painful by month six.
- The failure modes discovered in production (a step that needs one more retry, a step that should be skipped-not-failed if a specific downstream API is down) are hard-coded into if-statements that non-engineers can't read or change.

The rescue is a small, deliberately-limited DSL. The workflow becomes a declarative YAML file that non-engineers can read and cautiously edit; engineers own the *actions* the workflow references. The loader validates every semantically-meaningful property up front so bad workflows die at load time, not at 3am. Every workflow file gets a stable content hash so an audit log can prove which workflow version ran a given execution.

This is the smallest correct thing that lets ops iterate on step graphs without a deploy while preserving the correctness properties (topological ordering, retry policy, replayability) engineers actually care about.

## Decision

**Three files, one contract.**

**A YAML workflow file** with a required `id`, `version`, `steps` map, and an optional `description`. Each step names an `action` (a caller-supplied Python function), optional `inputs`, optional `depends_on` (list of upstream step ids), optional `retry` (max_attempts + exponential-backoff parameters), and an `on_error` choice of `fail | continue | skip`.

**A loader** (`src/loader.py`) that validates:

1. Every step id is a non-empty string matching `^[a-zA-Z][a-zA-Z0-9_.-]{0,63}$` — so it's a legal identifier, not a reserved word, and not a bool.
2. Every step's `action` is a non-empty string; if the caller passes a known-action registry, every action must appear in it.
3. Every step's `depends_on` names a step that exists in the workflow.
4. The step graph is acyclic. Cycles are rejected with the offending cycle named in the error message ("Example cycle: a -> b -> c -> a").
5. Every step's retry policy is well-formed (positive `max_attempts`, positive backoff, `max_backoff >= initial_backoff`).
6. A whitespace-normalized SHA-256 content hash is computed and stored on the returned `Workflow` so audit trails survive rename attacks and trivial reformats don't produce spurious "workflow changed" alerts.

**An execution engine** (`src/engine.py`) that walks the topologically-sorted step order, invokes each step's action against a caller-supplied registry, applies its retry policy with exponential backoff via an injectable `Clock` (so tests use a `FakeClock` and never sleep), and honors the `on_error` contract. Every step's outcome, attempt count, output, and error are returned in an `ExecutionResult` so downstream code can persist a full audit trace.

## The reserved-word trap (the "Norway problem" for step ids)

YAML 1.1 — the spec PyYAML implements — parses bare tokens `on`, `off`, `yes`, `no`, `y`, `n`, `true`, `false` (and various case variants) as booleans. So a naive workflow file that names a step `on`:

```yaml
steps:
  on:
    action: send_welcome
```

parses as `{'steps': {True: {'action': 'send_welcome'}}}` — the step key becomes the boolean `True`, all references to `on` in other steps' `depends_on` fail to resolve, and the loader (if it isn't defensive) either crashes with a confusing type error or silently drops the step from the execution graph.

This is the exact same shape of bug as [Pattern 09's Norway problem](../09-vat-engine/ADR.md#the-norway-problem-why-this-pattern-exists), applied to a different domain. The loader defends against it the same way: an explicit `isinstance(value, bool)` check on every step id, with an error message that names the trap by name so the next engineer doesn't burn three days debugging it.

Convention says: quote every step id in the YAML file, even the ones that don't need to be quoted. Consistency beats memory.

## Why cycle detection at load time, not run time

A workflow with a cycle is not a workflow. Cycles cannot be executed — some step is waiting on itself, transitively — and there is no meaningful runtime signal that distinguishes "hasn't started yet" from "will never start." Runtime cycle detection means the workflow gets loaded, an execution is started, N-1 steps sit forever in a "pending" state, and someone eventually notices via monitoring.

Load-time cycle detection means the process refuses to start (or a CI check refuses to merge) if a cycle exists. The error message names one concrete cycle rather than dumping "some steps are unreachable" and leaving the debugging to the reader.

We use Kahn's algorithm (BFS from zero-indegree nodes). If the produced order is shorter than the step count, there's a cycle. A separate DFS then finds *one* concrete cycle to include in the error message. O(V+E) both ways.

## Why an injectable Clock

The retry-with-backoff test surface is the most bug-prone part of any workflow engine. It's also the most annoying to test if the engine calls `time.sleep` directly — either the test suite waits real seconds, or the test uses `unittest.mock` to patch `time.sleep`, which is fragile.

The engine takes an optional `Clock` argument. Production uses `RealClock` which delegates to `time.sleep`. Tests pass a `FakeClock` that records sleep durations into a list. The retry-and-backoff test then asserts `clock.slept == [1.0, 2.0]` — a positive, deterministic, sub-millisecond check on the exact backoff schedule.

This is a small pattern in itself: any time you find yourself testing side effects with `unittest.mock`, consider a Protocol + fake.

## Why a content hash

Every workflow execution you record is defensible if you can answer, months later, "what workflow version produced this outcome?" A version string like `"2026.07.01"` is a promise but not a proof — a well-meaning engineer can edit the file without bumping the version. The SHA-256 content hash IS the proof:

```python
execution_log.workflow_id      = result.workflow_id      # "user-onboarding"
execution_log.workflow_version = result.workflow_version # "2026.07.01"
execution_log.workflow_hash    = result.workflow_hash    # "41e4d57a..."
```

Given the hash, you can reconstruct the exact workflow file from git history and re-run the resolution to prove the workflow behaved as recorded. If someone in the future ships a workflow that changes a step but forgets to bump the version, the hash still catches it.

We normalize trailing whitespace and blank lines before hashing so trivial reformats don't produce spurious "workflow changed" alerts. Substantive change → hash changes. Reformat → hash stays. Same design as Pattern 09.

## Why NOT more features

The engine is deliberately ~150 lines. It does not support:

- Dynamic branching (`if condition: take path A else B`). Simulate with `on_error: continue` and downstream conditionals inside the action.
- Fan-out / dynamic parallelism (map-reduce over a collection). Simulate by having the action itself loop.
- Sub-workflows / workflow-of-workflows. Simulate by having an action invoke a nested `Engine.run`.
- Human-in-the-loop wait states. Simulate by combining with [Pattern 05](../05-hitl-claim/) once shipped.
- Distributed execution across workers.

If you need any of those, you have grown past this pattern. Reach for Temporal, Prefect, Airflow, or Dagster. The pattern's job is to be the *smallest* correct thing that gets you from "workflow lives in code" to "workflow lives in a validated declarative file" without the two-order-of-magnitude complexity leap.

## Why not the alternatives

- **Just use Airflow (or Prefect, or Dagster).** These are the right choice at scale, but at small scale they're 100k+ lines of dependency for what should be ~300. You still need a workflow *definition*; you're just delegating the runtime. This pattern is the *definition*, and it composes with any of those runtimes if you outgrow the built-in engine.
- **Encode workflows in Python code.** Fine, but ops can't touch it. Also, you lose the audit-log property of "the file at commit X was in force when this ran" — you can approximate it via git blame, but a per-execution content hash is stronger.
- **Use a "no-code" workflow tool (Zapier, n8n, Make).** Fine for its use case but not for anything that lives inside your own system. You lose the ability to test the workflow, version it in your repo, or execute it from your own service.
- **Use JSON instead of YAML.** JSON has no reserved-word trap. It's a fine choice if your workflow-authors are comfortable editing JSON. YAML wins here because comments explain *why* a step is what it is, and ops teams generally find YAML friendlier.

## Consequences

**Positive.**
- Non-engineers can read, review, and cautiously edit workflows directly.
- Bad workflows are impossible to load — the process crashes at startup, not on the first execution.
- Cycles are impossible to execute — caught before any step runs.
- Every execution has an audit-safe pointer back to the exact workflow that produced its outcome.
- Retry-with-backoff is provably tested via injectable Clock, not fragile mock.
- Zero external dependencies beyond PyYAML — no DB, no queue, no service.

**Negative.**
- The workflow file grows linearly with step count. At ~30 steps the YAML is still readable; past ~50 you probably want a larger tool.
- Reloading is process-scoped — you rebuild the `Workflow` at startup. To pick up a mid-day workflow change, you restart the process.
- No parallelism. Steps run sequentially in topological order. If two steps have no dependency between them, they still run one-after-the-other. This is deliberately simple; add parallelism only when you have a measured bottleneck.
- No durable execution state. If the process crashes mid-workflow, the partial state is lost — the workflow must be replayable from the top. In practice this pairs well with [Pattern 04 (transactional outbox)](../04-transactional-outbox/) — the workflow enqueues events into the outbox, and the outbox handles the durability.

## What NOT to change if you fork this

- Do not remove the boolean check on step ids. That's the reserved-word guard. Deleting it re-introduces the exact class of bug this pattern exists to fix.
- Do not remove the load-time cycle detection. A workflow with a cycle is not a workflow.
- Do not add "runtime workflow modification" APIs (add a step, remove a step, change a dependency, at runtime). If the workflow needs to change, edit the file and redeploy — audit trail preserved. In-memory mutation is how you end up unable to explain a workflow to an auditor.
- Do not remove the `content_hash` from `Workflow`. Even if you don't use it today, you'll want it the first time an auditor asks.

## Provenance

Distilled from `revenue-ops-automation-hub/src/revops/workflow/loader.py`, which additionally handles: parameterized workflows (the same workflow with different input bindings), workflow-scoped variables, timeouts per step, and a versioned migration path for workflow-schema changes. Those are correct extensions to this pattern in your app; a template deliberately omits them.
