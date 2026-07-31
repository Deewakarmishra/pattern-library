"""
Loader for the versioned YAML workflow DSL.

The loader parses a workflow file, validates every semantically-relevant
property up front, and returns an immutable Workflow the engine can execute.

The important properties the loader enforces:

1. Every step id is a non-empty string (not a bool, not a number).
2. Every step references a known action (via the caller-supplied action
   registry) OR the loader is opened in schema-only mode.
3. Every step's `depends_on` names a step that exists in this workflow.
4. The step graph is acyclic. Cycles are rejected at load time with the
   offending cycle named in the error message.
5. Every step has a fully-populated RetryPolicy (defaults are filled in).
6. A whitespace-normalized SHA-256 content hash is computed so audit
   trails survive rename attacks and trivial reformats don't cause
   spurious "workflow changed" alerts.

Reserved-word trap (the "Norway problem" for workflow ids): an unquoted
`on:`, `off:`, `no:`, `yes:` step id in YAML 1.1 parses as a boolean.
The loader detects this specifically and errors with a message naming
the trap.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

import yaml


_STEP_ID_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9_.-]{0,63}$")


class WorkflowError(ValueError):
    """Raised when the workflow file is structurally or semantically invalid."""


@dataclass(frozen=True)
class RetryPolicy:
    max_attempts: int = 1
    initial_backoff_seconds: float = 1.0
    max_backoff_seconds: float = 60.0
    backoff_multiplier: float = 2.0


@dataclass(frozen=True)
class Step:
    id: str
    action: str
    inputs: Mapping[str, Any] = field(default_factory=dict)
    depends_on: Sequence[str] = field(default_factory=tuple)
    retry: RetryPolicy = field(default_factory=RetryPolicy)
    on_error: str = "fail"


@dataclass(frozen=True)
class Workflow:
    id: str
    version: str
    description: str
    steps: Mapping[str, Step]
    execution_order: Sequence[str]
    content_hash: str


def load_workflow(path: str | Path, *, known_actions: Iterable[str] | None = None) -> Workflow:
    """Load and validate a workflow YAML file. Raise WorkflowError on any problem.

    If known_actions is given, every step's action must appear in it. If
    None, the action set is not checked (useful for schema-only linting).
    """
    p = Path(path)
    raw = p.read_text(encoding="utf-8")
    return load_workflow_text(raw, known_actions=known_actions)


def load_workflow_text(raw: str, *, known_actions: Iterable[str] | None = None) -> Workflow:
    """Same as load_workflow but from an in-memory string. Used by tests."""
    try:
        data = yaml.safe_load(raw)
    except yaml.YAMLError as exc:
        raise WorkflowError(f"YAML parse error: {exc}") from exc

    if not isinstance(data, Mapping):
        raise WorkflowError("Workflow root must be a mapping")

    wf_id = _require_str(data, "id", "workflow")
    wf_version = _require_str(data, "version", "workflow")
    wf_description = str(data.get("description", ""))

    raw_steps = data.get("steps")
    if not isinstance(raw_steps, Mapping) or not raw_steps:
        raise WorkflowError("Workflow must define at least one step under 'steps:'")

    known = set(known_actions) if known_actions is not None else None

    steps: dict[str, Step] = {}
    for step_id, step_body in raw_steps.items():
        _check_step_id(step_id)
        steps[step_id] = _build_step(step_id, step_body, known)

    _check_depends_on_targets_exist(steps)
    order = _topological_order(steps)

    return Workflow(
        id=wf_id,
        version=wf_version,
        description=wf_description,
        steps=steps,
        execution_order=tuple(order),
        content_hash=workflow_hash(raw),
    )


def workflow_hash(raw_text: str) -> str:
    """Whitespace-normalized SHA-256 hash of the workflow text.

    Normalizes trailing whitespace and blank lines so trivial reformats
    don't produce a spurious hash change, but any substantive edit does.
    """
    lines = [line.rstrip() for line in raw_text.splitlines()]
    while lines and lines[-1] == "":
        lines.pop()
    canonical = "\n".join(lines).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def _require_str(data: Mapping[str, Any], key: str, ctx: str) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        raise WorkflowError(f"{ctx}.{key} must be a non-empty string, got {value!r}")
    return value


def _check_step_id(value: Any) -> None:
    if isinstance(value, bool):
        raise WorkflowError(
            f"step id parsed as boolean {value!r} — probably a YAML "
            "reserved-word trap (unquoted 'on:', 'off:', 'yes:', 'no:'). "
            "Quote the step id: 'on': ... instead of on: ..."
        )
    if not isinstance(value, str):
        raise WorkflowError(
            f"step id must be a string, got {type(value).__name__} {value!r}"
        )
    if not _STEP_ID_RE.match(value):
        raise WorkflowError(
            f"step id {value!r} is invalid — must start with a letter and "
            "contain only letters, digits, underscore, dot, or dash (<= 64 chars)"
        )


def _build_step(step_id: str, body: Any, known_actions: set[str] | None) -> Step:
    if not isinstance(body, Mapping):
        raise WorkflowError(f"step {step_id!r} body must be a mapping, got {type(body).__name__}")

    action = body.get("action")
    if not isinstance(action, str) or not action.strip():
        raise WorkflowError(f"step {step_id!r} must have a non-empty 'action'")
    if known_actions is not None and action not in known_actions:
        raise WorkflowError(
            f"step {step_id!r} references unknown action {action!r}. "
            f"Known actions: {sorted(known_actions)}"
        )

    inputs = body.get("inputs", {})
    if not isinstance(inputs, Mapping):
        raise WorkflowError(f"step {step_id!r}.inputs must be a mapping if given")

    depends_on = body.get("depends_on", [])
    if isinstance(depends_on, str):
        depends_on = [depends_on]
    if not isinstance(depends_on, list) or not all(isinstance(d, str) for d in depends_on):
        raise WorkflowError(
            f"step {step_id!r}.depends_on must be a list of step-id strings"
        )
    if step_id in depends_on:
        raise WorkflowError(f"step {step_id!r} cannot depend on itself")

    on_error = body.get("on_error", "fail")
    if on_error not in ("fail", "continue", "skip"):
        raise WorkflowError(
            f"step {step_id!r}.on_error must be one of 'fail'|'continue'|'skip', got {on_error!r}"
        )

    retry = _build_retry(step_id, body.get("retry", {}))

    return Step(
        id=step_id,
        action=action,
        inputs=dict(inputs),
        depends_on=tuple(depends_on),
        retry=retry,
        on_error=on_error,
    )


def _build_retry(step_id: str, body: Any) -> RetryPolicy:
    if not isinstance(body, Mapping):
        raise WorkflowError(f"step {step_id!r}.retry must be a mapping if given")

    max_attempts = body.get("max_attempts", 1)
    if isinstance(max_attempts, bool) or not isinstance(max_attempts, int) or max_attempts < 1:
        raise WorkflowError(
            f"step {step_id!r}.retry.max_attempts must be a positive integer, got {max_attempts!r}"
        )

    initial = _positive_float(step_id, "initial_backoff_seconds", body.get("initial_backoff_seconds", 1.0))
    maximum = _positive_float(step_id, "max_backoff_seconds", body.get("max_backoff_seconds", 60.0))
    if maximum < initial:
        raise WorkflowError(
            f"step {step_id!r}.retry.max_backoff_seconds ({maximum}) "
            f"must be >= initial_backoff_seconds ({initial})"
        )
    multiplier = _positive_float(step_id, "backoff_multiplier", body.get("backoff_multiplier", 2.0))

    return RetryPolicy(
        max_attempts=max_attempts,
        initial_backoff_seconds=initial,
        max_backoff_seconds=maximum,
        backoff_multiplier=multiplier,
    )


def _positive_float(step_id: str, field_name: str, value: Any) -> float:
    if isinstance(value, bool):
        raise WorkflowError(f"step {step_id!r}.retry.{field_name} must be numeric, got bool")
    if not isinstance(value, (int, float)):
        raise WorkflowError(f"step {step_id!r}.retry.{field_name} must be numeric, got {type(value).__name__}")
    v = float(value)
    if v <= 0:
        raise WorkflowError(f"step {step_id!r}.retry.{field_name} must be > 0, got {v}")
    return v


def _check_depends_on_targets_exist(steps: Mapping[str, Step]) -> None:
    for step in steps.values():
        for dep in step.depends_on:
            if dep not in steps:
                raise WorkflowError(
                    f"step {step.id!r} depends on unknown step {dep!r}"
                )


def _topological_order(steps: Mapping[str, Step]) -> list[str]:
    """Return step ids in a valid execution order. Raise on cycles.

    Kahn's algorithm with a stable tie-break by insertion order so the
    execution order is deterministic given the file.
    """
    indegree: dict[str, int] = {sid: 0 for sid in steps}
    outgoing: dict[str, list[str]] = {sid: [] for sid in steps}
    for step in steps.values():
        for dep in step.depends_on:
            outgoing[dep].append(step.id)
            indegree[step.id] += 1

    order: list[str] = []
    ready = [sid for sid in steps if indegree[sid] == 0]
    while ready:
        sid = ready.pop(0)
        order.append(sid)
        for downstream in outgoing[sid]:
            indegree[downstream] -= 1
            if indegree[downstream] == 0:
                ready.append(downstream)

    if len(order) != len(steps):
        stuck = [sid for sid, deg in indegree.items() if deg > 0]
        cycle = _find_a_cycle(stuck, steps)
        raise WorkflowError(
            f"workflow has a dependency cycle involving {stuck}. "
            f"Example cycle: {' -> '.join(cycle)}"
        )
    return order


def _find_a_cycle(candidates: Sequence[str], steps: Mapping[str, Step]) -> list[str]:
    """DFS from any stuck node to name one concrete cycle for the error message."""
    if not candidates:
        return []
    start = candidates[0]
    path: list[str] = []
    seen: set[str] = set()

    def dfs(node: str) -> list[str] | None:
        if node in path:
            i = path.index(node)
            return path[i:] + [node]
        if node in seen:
            return None
        seen.add(node)
        path.append(node)
        for dep in steps[node].depends_on:
            result = dfs(dep)
            if result:
                return result
        path.pop()
        return None

    return dfs(start) or [start]
