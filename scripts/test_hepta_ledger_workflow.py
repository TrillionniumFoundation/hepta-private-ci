"""Exercise ledger cancellation identity from the actual workflow expression.

This bounded evaluator models only the context fallback used by concurrency;
it is not a substitute for hosted GitHub Actions execution.
"""

from pathlib import Path
import ast
import importlib.util
import re
import os
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from scripts.hepta_manual_workflow_contract import load_workflow
from scripts.hepta_manual_workflow_contract import validate_manual_workflow

ROOT = Path(__file__).resolve().parents[1]


def concurrency_key(group, *, pull_request_number=None, ref):
    context = {
        "github.event.pull_request.number": pull_request_number,
        "github.ref": ref,
    }

    def resolve(match):
        names = [name.strip() for name in match[1].split("||")]
        if any(name not in context for name in names):
            raise ValueError("unsupported concurrency context expression")
        return str(next((context[name] for name in names if context[name]), ""))

    return re.sub(r"\$\{\{([^{}]+)\}\}", resolve, group).casefold()


def step_selected(condition, *, event, lane):
    expression = condition.replace("github.event_name", "event").replace(
        "matrix.lane", "lane"
    )
    expression = (
        expression.replace("always()", "True")
        .replace("&&", " and ")
        .replace("||", " or ")
    )

    def evaluate(node):
        if isinstance(node, ast.Constant):
            return node.value
        if isinstance(node, ast.Name):
            return {"event": event, "lane": lane}[node.id]
        if isinstance(node, ast.BoolOp):
            values = [evaluate(value) for value in node.values]
            return all(values) if isinstance(node.op, ast.And) else any(values)
        if isinstance(node, ast.Compare) and len(node.ops) == 1:
            left, right = evaluate(node.left), evaluate(node.comparators[0])
            if isinstance(node.ops[0], ast.Eq):
                return left == right
            if isinstance(node.ops[0], ast.NotEq):
                return left != right
        raise ValueError("unsupported step condition in workflow regression")

    return evaluate(ast.parse(expression, mode="eval").body)


class LedgerWorkflowConcurrencyTests(unittest.TestCase):
    def setUp(self):
        self.document = load_workflow(
            (ROOT / ".github/workflows/hepta-learning-ledger-durable.yml").read_text()
        )
        self.group = self.document["concurrency"]["group"]

    def test_static_manual_admission_and_event_execution(self):
        text = (
            ROOT / ".github/workflows/hepta-learning-ledger-durable.yml"
        ).read_text()
        validate_manual_workflow(text, 60)
        job = self.document["jobs"]["ledger"]
        all_steps = job["steps"]
        skip = [
            step for step in all_steps if "SKIP_NOT_APPLICABLE" in step.get("run", "")
        ]
        self.assertEqual(len(skip), 1)
        required = [step for step in all_steps if step not in skip]
        for event in ["pull_request", "workflow_dispatch", "push", "workflow_call"]:
            for lane in job["strategy"]["matrix"]["lane"]:
                with self.subTest(event=event, lane=lane):
                    selected = [
                        step
                        for step in all_steps
                        if step_selected(step.get("if", "True"), event=event, lane=lane)
                    ]
                    self.assertEqual(
                        selected,
                        required
                        if lane == "source-head" or event == "pull_request"
                        else skip,
                    )
        with tempfile.TemporaryDirectory() as directory:
            summary = Path(directory) / "summary"
            subprocess.run(
                ["bash", "-e", "-c", skip[0]["run"]],
                env=os.environ | {"GITHUB_STEP_SUMMARY": str(summary)},
                check=True,
                capture_output=True,
            )
            self.assertIn("no merge qualification", summary.read_text())

    def test_non_pr_branches_do_not_cancel_each_other(self):
        first = concurrency_key(self.group, ref="refs/heads/audit/ledger-a")
        second = concurrency_key(self.group, ref="refs/heads/audit/ledger-b")
        self.assertNotEqual(first, second)
        self.assertEqual(
            first, concurrency_key(self.group, ref="refs/heads/audit/ledger-a")
        )

    def test_branch_and_tag_with_same_name_remain_distinct(self):
        self.assertNotEqual(
            concurrency_key(self.group, ref="refs/heads/ledger-candidate"),
            concurrency_key(self.group, ref="refs/tags/ledger-candidate"),
        )

    def test_pr_revisions_share_their_pr_group_only(self):
        first = concurrency_key(
            self.group, pull_request_number=738, ref="refs/pull/738/merge"
        )
        self.assertEqual(
            first,
            concurrency_key(
                self.group, pull_request_number=738, ref="refs/heads/ledger-a"
            ),
        )
        self.assertNotEqual(
            first,
            concurrency_key(
                self.group, pull_request_number=869, ref="refs/pull/869/merge"
            ),
        )
        self.assertNotEqual(first, concurrency_key(self.group, ref="refs/heads/738"))


class LedgerIntegrationWorkflowTests(unittest.TestCase):
    def test_scoped_target_directory_is_bound_at_step_runtime(self):
        # The former native-desktop job was replaced by hepta-scoped. Exercise
        # its real dependency dispatcher and artifact binding, not the retired
        # GITHUB_ENV append command.
        from scripts.tests import test_hepta_ci_dependencies as dependency_tests

        workflow = load_workflow(
            (ROOT / ".github/workflows/blocking-ci.yml").read_text()
        )
        scoped = workflow["jobs"]["hepta-scoped"]
        self.assertFalse(
            any("runner." in str(value) for value in scoped.get("env", {}).values())
        )
        steps = scoped["steps"]
        disk_prepares = [
            index
            for index, step in enumerate(steps)
            if "hepta_runner_disk.py --phase prepare" in step.get("run", "")
        ]
        native_dispatches = [
            index
            for index, step in enumerate(steps)
            if "hepta_ci_dependencies.py" in step.get("run", "")
            and "--run" in step.get("run", "")
        ]
        self.assertEqual(len(disk_prepares), 1)
        self.assertEqual(len(native_dispatches), 1)
        self.assertLess(disk_prepares[0], native_dispatches[0])

        fixture = dependency_tests.RuntimeBinaryTests()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        fixture.select("codex-hepta-agentd")
        target = fixture.target.resolve()
        self.assertIn(" ", str(target))
        native = fixture.native
        cargo_environments = []

        def observe_runtime(command, **kwargs):
            if command[:2] in (["cargo", "metadata"], ["cargo", "build"]):
                # These subprocesses inherit the runner-time target selection.
                self.assertIsNone(kwargs.get("env"))
                cargo_environments.append(
                    (os.environ["CARGO_TARGET_DIR"], os.environ["EXISTING"])
                )
            return native(command, **kwargs)

        with (
            patch.dict(
                os.environ,
                {"CARGO_TARGET_DIR": str(target), "EXISTING": "retained"},
            ),
            patch.object(fixture, "native", side_effect=observe_runtime),
        ):
            status, result = fixture.dispatch()
        self.assertEqual(status, 0)
        self.assertEqual(cargo_environments, [(str(target), "retained")] * 2)
        self.assertEqual(
            fixture.calls[-1], ["just", "test", "--locked", "-p", "codex-hepta-agentd"]
        )
        (artifact,) = result["runtime_binary_artifacts"]
        self.assertEqual(artifact["target_directory"], str(target))
        self.assertTrue(Path(artifact["path"]).is_relative_to(target))
        self.assertEqual(fixture.test_environment["CARGO_TARGET_DIR"], str(target))
        self.assertEqual(fixture.test_environment["EXISTING"], "retained")
        self.assertEqual(
            fixture.test_environment["CARGO_BIN_EXE_codex"], artifact["path"]
        )
        self.assertEqual(
            fixture.test_environment["HEPTA_COGNITIVE_TEST_CODEX_EXE"], artifact["path"]
        )

        spec = importlib.util.spec_from_file_location(
            "ledger_runner_disk_contract", ROOT / ".github/scripts/hepta_runner_disk.py"
        )
        runner_disk = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(runner_disk)
        protected = runner_disk.protected_paths(
            fixture.test_environment,
            {"workspace": fixture.root, "temp": fixture.root.parent},
        )
        self.assertIn(target, protected)


if __name__ == "__main__":
    unittest.main()
