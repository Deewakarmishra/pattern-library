"""End-to-end demo of the YAML workflow DSL pattern.

    PYTHONPATH=. python example/run.py

Runs the onboarding workflow with in-memory stub actions and prints
the per-step trace plus the workflow content hash — the same hash you
would persist alongside every audit-relevant event so a future reader
can prove which workflow version produced the outcome.
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))

from src.loader import load_workflow  # noqa: E402
from src.engine import Engine, ExecutionContext  # noqa: E402


ACTION_LOG: list[str] = []


def send_verification_email(inputs, ctx: ExecutionContext) -> dict:
    ACTION_LOG.append(f"send_verification_email({inputs})")
    return {"message_id": "msg_v_1", "template": inputs["template"]}


def create_workspace(inputs, ctx: ExecutionContext) -> dict:
    ACTION_LOG.append(f"create_workspace({inputs})")
    return {"workspace_id": "ws_abc123", "plan": inputs["plan"]}


def seed_content(inputs, ctx: ExecutionContext) -> dict:
    ACTION_LOG.append(f"seed_content({inputs}, workspace={ctx.output_of('create_workspace')['workspace_id']})")
    return {"seeded": ["doc-1", "doc-2", "doc-3"], "preset": inputs["preset"]}


def send_invites(inputs, ctx: ExecutionContext) -> dict:
    ACTION_LOG.append("send_invites()")
    return {"invites_sent": 0}


def post_welcome(inputs, ctx: ExecutionContext) -> dict:
    ACTION_LOG.append("post_welcome()")
    return {"posted": True}


def main() -> int:
    workflow = load_workflow(
        HERE / "workflow.yaml",
        known_actions=[
            "send_verification_email",
            "create_workspace",
            "seed_content",
            "send_invites",
            "post_welcome",
        ],
    )

    engine = Engine(
        {
            "send_verification_email": send_verification_email,
            "create_workspace": create_workspace,
            "seed_content": seed_content,
            "send_invites": send_invites,
            "post_welcome": post_welcome,
        }
    )

    print(f"loaded workflow: {workflow.id} v{workflow.version}")
    print(f"content hash:    {workflow.content_hash}")
    print(f"execution order: {list(workflow.execution_order)}")
    print()

    result = engine.run(workflow)

    print(f"workflow completed: {result.completed}")
    print()
    print("per-step trace:")
    for step_result in result.steps:
        print(
            f"  {step_result.step_id:22s} "
            f"outcome={step_result.outcome.value:9s} "
            f"attempts={step_result.attempts} "
            f"output={step_result.output}"
        )

    print()
    print("action call log:")
    for line in ACTION_LOG:
        print(f"  - {line}")

    return 0 if result.completed else 1


if __name__ == "__main__":
    raise SystemExit(main())
