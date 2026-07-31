"""
Execution engine for a validated Workflow.

The engine walks the topologically-sorted step order the loader produced,
invokes each step's action against a caller-supplied registry, applies
retry policies with exponential backoff, and honors the on_error contract.

Backoff is exposed via a Clock protocol so tests can inject a deterministic
clock (advance and record calls) rather than actually sleep. Production
code uses the default RealClock.

Design deliberately kept small (~150 lines). If you find yourself adding
conditional-branching, dynamic-parallelism, or sub-workflow support,
you've grown out of this pattern — reach for Temporal, Prefect, or
Airflow. The pattern's job is to be the *smallest* correct thing.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Mapping, Protocol

from .loader import Step, Workflow


ActionFn = Callable[[Mapping[str, Any], "ExecutionContext"], Any]


class StepOutcome(str, Enum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    SKIPPED = "skipped"


class Clock(Protocol):
    def sleep(self, seconds: float) -> None: ...


class RealClock:
    def sleep(self, seconds: float) -> None:
        time.sleep(seconds)


@dataclass
class ExecutionContext:
    """Handed to each action. Lets the action read prior step outputs."""

    workflow: Workflow
    outputs: dict[str, Any] = field(default_factory=dict)

    def output_of(self, step_id: str) -> Any:
        if step_id not in self.outputs:
            raise KeyError(f"step {step_id!r} has no recorded output yet")
        return self.outputs[step_id]


@dataclass(frozen=True)
class StepResult:
    step_id: str
    outcome: StepOutcome
    attempts: int
    output: Any = None
    error: str = ""


@dataclass(frozen=True)
class ExecutionResult:
    workflow_id: str
    workflow_version: str
    workflow_hash: str
    steps: tuple[StepResult, ...]
    completed: bool


class Engine:
    def __init__(
        self,
        actions: Mapping[str, ActionFn],
        *,
        clock: Clock | None = None,
    ) -> None:
        self._actions = dict(actions)
        self._clock = clock or RealClock()

    def run(self, workflow: Workflow) -> ExecutionResult:
        for step_id in workflow.execution_order:
            step = workflow.steps[step_id]
            if step.action not in self._actions:
                raise KeyError(
                    f"step {step_id!r} references action {step.action!r} which "
                    "is not registered in this engine"
                )

        ctx = ExecutionContext(workflow=workflow)
        results: list[StepResult] = []
        halted = False

        for step_id in workflow.execution_order:
            step = workflow.steps[step_id]

            if halted:
                results.append(StepResult(step_id, StepOutcome.SKIPPED, 0, error="halted by earlier fail"))
                continue

            upstream_failed = any(
                _prior_outcome(results, dep) is StepOutcome.FAILED
                for dep in step.depends_on
            )
            if upstream_failed:
                results.append(StepResult(step_id, StepOutcome.SKIPPED, 0, error="upstream failed"))
                continue

            result = self._execute_step(step, ctx)
            results.append(result)
            if result.outcome is StepOutcome.SUCCEEDED:
                ctx.outputs[step.id] = result.output
                continue
            if step.on_error == "continue":
                continue
            if step.on_error == "skip":
                continue
            halted = True

        completed = all(r.outcome is not StepOutcome.FAILED for r in results)
        return ExecutionResult(
            workflow_id=workflow.id,
            workflow_version=workflow.version,
            workflow_hash=workflow.content_hash,
            steps=tuple(results),
            completed=completed,
        )

    def _execute_step(self, step: Step, ctx: ExecutionContext) -> StepResult:
        fn = self._actions[step.action]
        backoff = step.retry.initial_backoff_seconds
        last_error = ""

        for attempt in range(1, step.retry.max_attempts + 1):
            try:
                output = fn(step.inputs, ctx)
            except Exception as exc:
                last_error = f"{type(exc).__name__}: {exc}"
                if attempt >= step.retry.max_attempts:
                    return StepResult(step.id, StepOutcome.FAILED, attempt, error=last_error)
                self._clock.sleep(backoff)
                backoff = min(backoff * step.retry.backoff_multiplier, step.retry.max_backoff_seconds)
                continue
            return StepResult(step.id, StepOutcome.SUCCEEDED, attempt, output=output)

        return StepResult(step.id, StepOutcome.FAILED, step.retry.max_attempts, error=last_error)


def _prior_outcome(results: list[StepResult], step_id: str) -> StepOutcome | None:
    for r in results:
        if r.step_id == step_id:
            return r.outcome
    return None
