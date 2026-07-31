# Pattern 10 — YAML versioned workflow DSL

A declarative YAML workflow file + strict loader + tiny executor for step graphs that non-engineers can edit and auditors can verify. Extracted from a production revenue-ops automation hub; the shape works for signup flows, dunning, renewal outreach, provisioning, incident-response runbooks, and anything else that boils down to "a small graph of side-effects with retry policy."

Includes the same **reserved-word trap detection** that Pattern 09's Norway problem introduced, applied to workflow step ids (unquoted `on:`, `off:`, `no:`, `yes:` parse as booleans in YAML 1.1 — the loader crashes at startup with a message that names the trap).

## What you get

- `src/loader.py` — YAML loader with reserved-word rejection, step-id regex validation, dependency-target validation, load-time cycle detection with a named example cycle, retry-policy validation, and a stable SHA-256 content hash on every loaded workflow.
- `src/engine.py` — `Engine.run(Workflow) → ExecutionResult`. Walks the topological order, invokes actions, retries with exponential backoff via an injectable `Clock`, honors `on_error: fail | continue | skip`, and returns a full per-step trace.
- `example/workflow.yaml` — a 5-step onboarding flow with retry and `on_error: continue`.
- `example/run.py` — runnable demo. `PYTHONPATH=. python example/run.py` prints the workflow's content hash, the execution order, and the per-step trace.
- `tests/test_pattern.py` — 26 pytest cases, no docker required. Covers reserved-word rejection, step-id validation, dependency validation, cycle detection, retry-with-backoff via `FakeClock`, `on_error` semantics, and content-hash stability.
- `ADR.md` — the full "why this exists, why not the alternatives, what NOT to change if you fork" writeup.

## When to use this pattern

- You have multiple small workflows (5-30 steps each) that ops/marketing/CS want to iterate on without a code deploy for every change.
- The workflows have real dependencies between steps (step B needs step A's output) or per-step retry policies.
- Audit / regulator asks "what workflow version processed this signup?" is a plausible future question.
- You want the workflow definition to live in your repo (versioned, reviewed, tested) rather than in a third-party no-code tool.

More broadly: any time you'd otherwise write a Python function called `run_x_flow()` that hard-codes step order and retry counts, and you'd want a non-engineer to occasionally change the step order or retry count without pinging you.

## When NOT to use this pattern

- Your workflows need dynamic parallelism, sub-workflows, human-in-the-loop wait states, or distributed execution across worker fleets. Reach for Temporal, Prefect, Airflow, or Dagster.
- Your workflows are actually one workflow with 200+ steps. This pattern's engine works but YAML at that size is painful to read. Consider a real orchestrator or split the workflow.
- Your steps are so simple that hard-coding them in Python is faster than the DSL overhead. Rule of thumb: fewer than 3 steps, no per-step retry variance, no dependencies between them → just write the function.
- You need durable execution across process crashes. The engine is in-memory. It pairs well with [Pattern 04 (transactional outbox)](../04-transactional-outbox/) — the workflow enqueues events, the outbox handles durability — but on its own, a crashed engine restarts from step 1.

## The reserved-word trap, in one sentence

`on:` (and `off:`, `no:`, `yes:`) in unquoted YAML parses as `True:` / `False:` — silently corrupting your step graph — and this loader crashes at startup with a message that literally says "probably a YAML reserved-word trap" so the next engineer doesn't burn three days debugging it. See [`ADR.md`](ADR.md) § "The reserved-word trap" for the full explanation.

## How it works (30-second version)

```yaml
# workflow.yaml
id: user-onboarding
version: "2026.07.01"
steps:
  'verify_email':
    action: send_verification_email
    retry: {max_attempts: 3, initial_backoff_seconds: 2}
  'create_workspace':
    action: create_workspace
    depends_on: ['verify_email']
  'welcome_message':
    action: post_welcome
    depends_on: ['create_workspace']
```

```python
from src.loader import load_workflow
from src.engine import Engine

workflow = load_workflow(
    "workflow.yaml",
    known_actions=["send_verification_email", "create_workspace", "post_welcome"],
)

engine = Engine({
    "send_verification_email": send_verification_email,
    "create_workspace": create_workspace,
    "post_welcome": post_welcome,
})

result = engine.run(workflow)
# result.completed         == True
# result.steps[0].step_id  == "verify_email"
# result.steps[0].attempts == 1

# Log alongside every execution for audit:
execution_log.workflow_id      = result.workflow_id
execution_log.workflow_version = result.workflow_version
execution_log.workflow_hash    = result.workflow_hash
```

## How to adapt it to your system

1. **Register your actions.** Every action is just a Python function `(inputs, ctx) → output`. Wire in your side effects: send email via your provider, POST to your API, insert into your DB.
2. **Read upstream outputs via `ctx.output_of(step_id)`.** Downstream steps often need the id or result of an upstream step. The `ExecutionContext` gives typed access without stringly-typed template resolution.
3. **Choose your persistence.** The engine returns an `ExecutionResult`. Serialize it (JSON, DB row, event) and store it. Include the `workflow_hash` — that's your audit anchor.
4. **Add a startup healthcheck.** Load every workflow file at process start with `known_actions=` set to your action registry. If `load_workflow` raises `WorkflowError`, refuse to serve traffic. Better to fail on deploy than on first execution.
5. **Optional: add a CI check.** A tiny script that walks `workflows/*.yaml` and calls `load_workflow` on each. Cycles, unknown actions, missing dependencies, and reserved-word traps all die in CI before they reach main.

## Tradeoffs

| For | Against |
|---|---|
| Non-engineers can review and edit workflows directly | Workflow file grows linearly with steps; painful past ~50 |
| Bad workflows and cycles fail loudly at load, not at runtime | Startup-time reload only — restart to pick up changes |
| Every execution has an audit-safe pointer back to workflow-at-time-T | Not durable across process crashes on its own |
| Retry backoff is deterministically testable via injectable Clock | Sequential execution only — no built-in parallelism |
| Zero infra: PyYAML + Python, no DB, no queue, no service | Not the right tool if you need dynamic branching or fan-out |

## Try it in 5 seconds

No docker required — this pattern is pure Python + YAML.

```
pip install -r requirements.txt
PYTHONPATH=. python example/run.py
```

Prints the workflow content hash + execution order + per-step trace. Then:

```
PYTHONPATH=. pytest tests/ -v
```

26 tests, all pass in ~0.1 seconds. Verified locally.

## Provenance

Distilled from `revenue-ops-automation-hub/src/revops/workflow/loader.py`, which additionally handles: parameterized workflows (the same workflow definition with different bound inputs per execution), workflow-scoped variables, per-step timeouts, and a versioned migration path for workflow-schema changes. Those are correct extensions to this pattern in *your* app; a template deliberately omits them.

Composes well with [Pattern 04 (transactional outbox)](../04-transactional-outbox/) — the workflow enqueues events into the outbox for durable delivery, sidestepping the "engine crashes mid-flow" concern.

See [`ADR.md`](ADR.md) for the full "why this exists, why not the alternatives, what NOT to change if you fork" writeup.

## License

Commercial per-buyer license. See [`../../LICENSE`](../../LICENSE) at the library root.
