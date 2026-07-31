"""Test suite for pattern 10 (YAML workflow DSL).

Pure Python, no docker required. Runs against the loader + engine
directly with in-memory stub actions and a deterministic clock so
retry backoff is provably tested without wall-clock sleep.
"""

from __future__ import annotations

import sys
from pathlib import Path
from textwrap import dedent

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))

from src.loader import (  # noqa: E402
    WorkflowError,
    load_workflow_text,
    workflow_hash,
)
from src.engine import Clock, Engine, StepOutcome  # noqa: E402


class FakeClock:
    def __init__(self) -> None:
        self.slept: list[float] = []

    def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)


VALID_YAML = dedent(
    """
    id: sample
    version: "1.0"
    steps:
      'a':
        action: noop
      'b':
        action: noop
        depends_on: ['a']
    """
).strip()


# ---------- loader: structure ----------

def test_missing_root_id_rejected():
    with pytest.raises(WorkflowError, match="workflow.id"):
        load_workflow_text('version: "1.0"\nsteps:\n  a:\n    action: noop\n')


def test_missing_version_rejected():
    with pytest.raises(WorkflowError, match="workflow.version"):
        load_workflow_text("id: x\nsteps:\n  a:\n    action: noop\n")


def test_empty_steps_rejected():
    with pytest.raises(WorkflowError, match="at least one step"):
        load_workflow_text('id: x\nversion: "1.0"\nsteps: {}\n')


def test_step_missing_action_rejected():
    with pytest.raises(WorkflowError, match="must have a non-empty 'action'"):
        load_workflow_text('id: x\nversion: "1.0"\nsteps:\n  a: {}\n')


# ---------- loader: the reserved-word (Norway-cousin) trap ----------

def test_unquoted_on_step_id_is_rejected_with_named_error():
    yaml_text = dedent(
        """
        id: x
        version: "1.0"
        steps:
          on:
            action: noop
        """
    ).strip()
    with pytest.raises(WorkflowError, match="reserved-word trap"):
        load_workflow_text(yaml_text)


def test_unquoted_no_step_id_also_caught():
    yaml_text = dedent(
        """
        id: x
        version: "1.0"
        steps:
          no:
            action: noop
        """
    ).strip()
    with pytest.raises(WorkflowError, match="reserved-word trap"):
        load_workflow_text(yaml_text)


def test_quoted_reserved_word_id_is_fine():
    yaml_text = dedent(
        """
        id: x
        version: "1.0"
        steps:
          'on':
            action: noop
        """
    ).strip()
    wf = load_workflow_text(yaml_text)
    assert "on" in wf.steps


def test_step_id_must_start_with_letter():
    yaml_text = dedent(
        """
        id: x
        version: "1.0"
        steps:
          '1bad':
            action: noop
        """
    ).strip()
    with pytest.raises(WorkflowError, match="must start with a letter"):
        load_workflow_text(yaml_text)


# ---------- loader: dependency validation ----------

def test_depends_on_unknown_step_rejected():
    yaml_text = dedent(
        """
        id: x
        version: "1.0"
        steps:
          'a':
            action: noop
            depends_on: ['ghost']
        """
    ).strip()
    with pytest.raises(WorkflowError, match="depends on unknown step"):
        load_workflow_text(yaml_text)


def test_self_dependency_rejected():
    yaml_text = dedent(
        """
        id: x
        version: "1.0"
        steps:
          'a':
            action: noop
            depends_on: ['a']
        """
    ).strip()
    with pytest.raises(WorkflowError, match="cannot depend on itself"):
        load_workflow_text(yaml_text)


def test_dependency_cycle_rejected_with_named_cycle():
    yaml_text = dedent(
        """
        id: x
        version: "1.0"
        steps:
          'a':
            action: noop
            depends_on: ['b']
          'b':
            action: noop
            depends_on: ['c']
          'c':
            action: noop
            depends_on: ['a']
        """
    ).strip()
    with pytest.raises(WorkflowError, match="cycle"):
        load_workflow_text(yaml_text)


def test_unknown_action_rejected_when_registry_given():
    with pytest.raises(WorkflowError, match="unknown action"):
        load_workflow_text(VALID_YAML, known_actions=["something_else"])


# ---------- loader: topological order ----------

def test_topological_order_is_valid():
    yaml_text = dedent(
        """
        id: x
        version: "1.0"
        steps:
          'c':
            action: noop
            depends_on: ['b']
          'b':
            action: noop
            depends_on: ['a']
          'a':
            action: noop
        """
    ).strip()
    wf = load_workflow_text(yaml_text)
    order = list(wf.execution_order)
    assert order.index("a") < order.index("b") < order.index("c")


# ---------- loader: retry validation ----------

def test_max_attempts_zero_rejected():
    yaml_text = dedent(
        """
        id: x
        version: "1.0"
        steps:
          'a':
            action: noop
            retry:
              max_attempts: 0
        """
    ).strip()
    with pytest.raises(WorkflowError, match="max_attempts"):
        load_workflow_text(yaml_text)


def test_negative_backoff_rejected():
    yaml_text = dedent(
        """
        id: x
        version: "1.0"
        steps:
          'a':
            action: noop
            retry:
              initial_backoff_seconds: -1
        """
    ).strip()
    with pytest.raises(WorkflowError, match="initial_backoff_seconds"):
        load_workflow_text(yaml_text)


def test_max_backoff_less_than_initial_rejected():
    yaml_text = dedent(
        """
        id: x
        version: "1.0"
        steps:
          'a':
            action: noop
            retry:
              initial_backoff_seconds: 5
              max_backoff_seconds: 2
        """
    ).strip()
    with pytest.raises(WorkflowError, match="max_backoff_seconds"):
        load_workflow_text(yaml_text)


# ---------- content hash ----------

def test_hash_stable_across_whitespace():
    a = load_workflow_text(VALID_YAML).content_hash
    b = load_workflow_text(VALID_YAML + "\n\n\n").content_hash
    assert a == b


def test_hash_changes_on_substantive_change():
    a = load_workflow_text(VALID_YAML).content_hash
    changed = VALID_YAML.replace('version: "1.0"', 'version: "1.1"')
    b = load_workflow_text(changed).content_hash
    assert a != b


def test_workflow_carries_hash():
    wf = load_workflow_text(VALID_YAML)
    assert wf.content_hash == workflow_hash(VALID_YAML)


# ---------- engine: happy path ----------

def _noop(inputs, ctx):
    return {"ok": True}


def _fail(inputs, ctx):
    raise RuntimeError("boom")


def test_engine_runs_steps_in_dependency_order():
    yaml_text = dedent(
        """
        id: x
        version: "1.0"
        steps:
          'b':
            action: noop
            depends_on: ['a']
          'a':
            action: noop
        """
    ).strip()
    wf = load_workflow_text(yaml_text)
    engine = Engine({"noop": _noop})
    result = engine.run(wf)
    order = [r.step_id for r in result.steps]
    assert order == ["a", "b"]
    assert result.completed is True
    assert all(r.outcome is StepOutcome.SUCCEEDED for r in result.steps)


def test_engine_fails_workflow_when_step_fails_default_fail_behavior():
    yaml_text = dedent(
        """
        id: x
        version: "1.0"
        steps:
          'a':
            action: boom
          'b':
            action: noop
            depends_on: ['a']
        """
    ).strip()
    wf = load_workflow_text(yaml_text)
    engine = Engine({"boom": _fail, "noop": _noop})
    result = engine.run(wf)
    assert result.completed is False
    a, b = result.steps
    assert a.outcome is StepOutcome.FAILED
    assert b.outcome is StepOutcome.SKIPPED


def test_engine_continues_when_on_error_is_continue():
    yaml_text = dedent(
        """
        id: x
        version: "1.0"
        steps:
          'a':
            action: boom
            on_error: continue
          'b':
            action: noop
        """
    ).strip()
    wf = load_workflow_text(yaml_text)
    engine = Engine({"boom": _fail, "noop": _noop})
    result = engine.run(wf)
    a, b = result.steps
    assert a.outcome is StepOutcome.FAILED
    assert b.outcome is StepOutcome.SUCCEEDED


def test_engine_skips_downstream_when_upstream_fails_even_with_continue():
    yaml_text = dedent(
        """
        id: x
        version: "1.0"
        steps:
          'a':
            action: boom
            on_error: continue
          'b':
            action: noop
            depends_on: ['a']
        """
    ).strip()
    wf = load_workflow_text(yaml_text)
    engine = Engine({"boom": _fail, "noop": _noop})
    result = engine.run(wf)
    b = next(r for r in result.steps if r.step_id == "b")
    assert b.outcome is StepOutcome.SKIPPED
    assert "upstream failed" in b.error


# ---------- engine: retry + backoff ----------

def test_engine_retries_and_backs_off_exponentially():
    attempts: list[int] = []

    def flaky(inputs, ctx):
        attempts.append(len(attempts) + 1)
        if len(attempts) < 3:
            raise RuntimeError("not yet")
        return {"ok": True}

    yaml_text = dedent(
        """
        id: x
        version: "1.0"
        steps:
          'a':
            action: flaky
            retry:
              max_attempts: 5
              initial_backoff_seconds: 1
              max_backoff_seconds: 10
              backoff_multiplier: 2
        """
    ).strip()
    wf = load_workflow_text(yaml_text)
    clock = FakeClock()
    engine = Engine({"flaky": flaky}, clock=clock)
    result = engine.run(wf)
    assert result.completed is True
    step = result.steps[0]
    assert step.outcome is StepOutcome.SUCCEEDED
    assert step.attempts == 3
    assert clock.slept == [1.0, 2.0]


def test_engine_gives_up_after_max_attempts_and_fails_step():
    yaml_text = dedent(
        """
        id: x
        version: "1.0"
        steps:
          'a':
            action: boom
            retry:
              max_attempts: 3
              initial_backoff_seconds: 1
              backoff_multiplier: 1
        """
    ).strip()
    wf = load_workflow_text(yaml_text)
    clock = FakeClock()
    engine = Engine({"boom": _fail}, clock=clock)
    result = engine.run(wf)
    step = result.steps[0]
    assert step.outcome is StepOutcome.FAILED
    assert step.attempts == 3
    assert clock.slept == [1.0, 1.0]


def test_engine_action_can_read_upstream_output():
    def producer(inputs, ctx):
        return {"value": 42}

    def consumer(inputs, ctx):
        upstream = ctx.output_of("producer")
        return {"received": upstream["value"] * 2}

    yaml_text = dedent(
        """
        id: x
        version: "1.0"
        steps:
          'producer':
            action: produce
          'consumer':
            action: consume
            depends_on: ['producer']
        """
    ).strip()
    wf = load_workflow_text(yaml_text)
    engine = Engine({"produce": producer, "consume": consumer})
    result = engine.run(wf)
    consumer_result = next(r for r in result.steps if r.step_id == "consumer")
    assert consumer_result.output == {"received": 84}
