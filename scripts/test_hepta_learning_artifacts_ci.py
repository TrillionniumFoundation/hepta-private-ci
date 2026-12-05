"""Execute the real fan-in and enforcement shells without running native tasks."""

import json
import os
from pathlib import Path
import shlex
import subprocess
import tempfile
import unittest

import yaml

from scripts.hepta_ci_scope import select

ROOT = Path(__file__).resolve().parent.parent
WORKFLOW = ROOT / ".github/workflows/blocking-ci.yml"
JOB = "learning-artifacts-qualification"


class LearningCiTests(unittest.TestCase):
    def setUp(self):
        self.workflow = yaml.safe_load(WORKFLOW.read_text())
        self.job = self.workflow["jobs"][JOB]
        self.required = self.workflow["jobs"]["required"]
        self.required_step = next(
            step
            for step in self.required["steps"]
            if step.get("name") == "Require successful applicable dependencies"
        )

    def step(self, name):
        return next(step for step in self.job["steps"] if step.get("name") == name)

    def run_required(
        self,
        *,
        learning="true",
        full="false",
        result="success",
        omit=None,
        overrides=None,
    ):
        names = self.required["needs"]
        needs = {name: {"result": "success"} for name in names}
        needs[JOB]["result"] = result
        if omit:
            needs.pop(omit)
        env = dict(os.environ)
        # Other independently added scope owners keep their own applicability
        # policy. This fixture exercises learning without deleting those jobs.
        env.update(
            {
                key: "false"
                for key, value in self.required_step["env"].items()
                if "needs.scope.outputs." in str(value)
            }
        )
        env.update(
            NEEDS=json.dumps(needs), NATIVE="true", FULL_REPO=full, LEARNING=learning
        )
        env["EXPECTED_NEEDS"] = self.required_step["env"]["EXPECTED_NEEDS"]
        for key, value in (overrides or {}).items():
            if value is None:
                env.pop(key, None)
            else:
                env[key] = value
        return subprocess.run(
            ["bash", "-c", self.required_step["run"]],
            cwd=ROOT,
            env=env,
            text=True,
            capture_output=True,
            timeout=10,
        )

    def test_qualification_has_exact_source_checkout_and_original_job_budget(self):
        self.assertEqual(self.job["timeout-minutes"], 90)
        self.assertEqual(self.job["needs"], "scope")
        self.assertEqual(
            self.job["if"],
            "needs.scope.outputs.learning == 'true' || needs.scope.outputs.full_repo == 'true'",
        )
        checkout = self.step("Checkout exact candidate")
        self.assertEqual(
            checkout["with"]["ref"],
            "${{ github.event.pull_request.head.sha || github.sha }}",
        )
        self.assertIs(checkout["with"]["persist-credentials"], False)
        self.assertNotIn("continue-on-error", self.job)
        self.assertFalse(self.job.get("strategy", {}).get("fail-fast", False))

    def test_full_command_records_and_failed_logs_are_retained(self):
        run = self.step("Execute all ten source qualification tasks")
        self.assertEqual(run["id"], "qualify")
        self.assertIs(run["continue-on-error"], True)
        arguments = shlex.split(run["run"])
        self.assertEqual(
            arguments[:3],
            ["python3", "scripts/hepta-learning-artifacts-qualification.py", "run"],
        )
        for option, expected in (
            ("--source-sha", "$SOURCE_SHA"),
            ("--source-tree", "$SOURCE_TREE"),
            ("--run-id", "$GITHUB_RUN_ID"),
            ("--run-attempt", "$GITHUB_RUN_ATTEMPT"),
            ("--output", "$EVIDENCE_ROOT/qualification.json"),
        ):
            self.assertEqual(arguments[arguments.index(option) + 1], expected)
        retain = self.step("Retain complete command records and logs")
        self.assertEqual(retain["if"], "always()")
        self.assertEqual(retain["with"]["if-no-files-found"], "error")
        self.assertEqual(
            retain["with"]["path"],
            "${{ runner.temp }}/learning-artifacts-exact-head-"
            "${{ github.event.pull_request.head.sha || github.sha }}-"
            "${{ github.run_id }}-${{ github.run_attempt }}/",
        )
        self.assertIn(
            "${{ github.run_id }}-${{ github.run_attempt }}", retain["with"]["name"]
        )
        disk = self.step("Retain source-bound disk admission")
        self.assertEqual(disk["if"], "always()")
        self.assertEqual(disk["with"]["if-no-files-found"], "error")
        self.assertEqual(
            disk["with"]["path"], "${{ runner.temp }}/learning-artifacts-disk.json"
        )
        self.assertEqual(
            self.step("Require actual execution and retained evidence")["if"],
            "always()",
        )

    def test_required_dependency_set_is_explicit_and_preserves_other_owners(self):
        expected = json.loads(self.required_step["env"]["EXPECTED_NEEDS"])
        self.assertEqual(set(expected), set(self.required["needs"]))
        self.assertEqual(len(expected), len(set(expected)))
        self.assertTrue(
            {
                JOB,
                "hepta-scoped",
                "pon-native-pair",
                "hepta-contract-gate",
                "scope",
            }.issubset(expected)
        )
        self.assertEqual(
            self.workflow["jobs"]["hepta-scoped"]["strategy"]["matrix"]["shard"],
            [0, 1, 2, 3],
        )
        self.assertEqual(
            self.workflow["jobs"]["hepta-contract-gate"]["with"]["profile"],
            "development",
        )

    def test_actual_fan_in_only_accepts_proven_inapplicable_skips(self):
        for learning, full, result, passes in (
            ("true", "false", "success", True),
            ("true", "false", "skipped", False),
            ("true", "false", "failure", False),
            ("true", "false", "cancelled", False),
            ("false", "true", "success", True),
            ("false", "true", "skipped", False),
            ("false", "false", "skipped", True),
            ("false", "false", "failure", False),
            ("false", "false", "cancelled", False),
        ):
            completed = self.run_required(learning=learning, full=full, result=result)
            with self.subTest(learning=learning, full=full, result=result):
                self.assertEqual(
                    completed.returncode == 0,
                    passes,
                    completed.stdout + completed.stderr,
                )

    def test_missing_dependency_and_missing_or_malformed_scope_cannot_pass(self):
        for omit in (JOB, "scope", "hepta-scoped", "pon-native-pair"):
            with self.subTest(omit=omit):
                self.assertNotEqual(self.run_required(omit=omit).returncode, 0)
        for name in ("LEARNING", "NATIVE", "FULL_REPO", "PON_PAIR"):
            for value in (None, "", "False", "1"):
                with self.subTest(name=name, value=value):
                    self.assertNotEqual(
                        self.run_required(overrides={name: value}).returncode, 0
                    )

    def test_final_enforcement_cannot_rescue_failed_or_skipped_execution(self):
        step = self.step("Require actual execution and retained evidence")
        temporary = tempfile.TemporaryDirectory(
            prefix="learning-ci-enforcement-fixture-"
        )
        self.addCleanup(temporary.cleanup)
        source = Path(temporary.name) / "source"
        scripts = source / "scripts"
        scripts.mkdir(parents=True)
        observed = Path(temporary.name) / "verification-arguments.json"
        (scripts / "hepta-learning-artifacts-qualification.py").write_text(
            "import json, os, sys\nfrom pathlib import Path\n"
            "Path(os.environ['OBSERVED']).write_text(json.dumps(sys.argv[1:]))\n"
            "raise SystemExit(int(os.environ['VERIFIER_EXIT']))\n"
        )
        env = dict(
            os.environ,
            SOURCE_SHA="a" * 40,
            SOURCE_TREE="b" * 40,
            GITHUB_RUN_ID="1234",
            GITHUB_RUN_ATTEMPT="2",
            GITHUB_WORKSPACE=str(source),
            EVIDENCE_ROOT=str(source.parent / "evidence"),
            OBSERVED=str(observed),
        )
        for outcome, verifier_exit, passes in (
            ("failure", "0", False),
            ("cancelled", "0", False),
            ("skipped", "0", False),
            ("", "0", False),
            ("success", "2", False),
            ("success", "0", True),
        ):
            observed.unlink(missing_ok=True)
            completed = subprocess.run(
                ["bash", "-c", step["run"]],
                cwd=source,
                env={
                    **env,
                    "QUALIFICATION_OUTCOME": outcome,
                    "VERIFIER_EXIT": verifier_exit,
                },
                text=True,
                capture_output=True,
                timeout=10,
            )
            with self.subTest(outcome=outcome, verifier_exit=verifier_exit):
                self.assertEqual(
                    completed.returncode == 0,
                    passes,
                    completed.stdout + completed.stderr,
                )
                self.assertEqual(observed.exists(), outcome == "success")
                if observed.exists():
                    self.assertEqual(
                        json.loads(observed.read_text()),
                        [
                            "verify",
                            "--root",
                            str(source),
                            "--output",
                            str(source.parent / "evidence/qualification.json"),
                            "--source-sha",
                            "a" * 40,
                            "--source-tree",
                            "b" * 40,
                            "--run-id",
                            "1234",
                            "--run-attempt",
                            "2",
                        ],
                    )

    def test_qualification_regressions_use_pinned_python_dependencies(self):
        command = shlex.split(
            self.step("Test qualification evidence and CI boundaries")["run"]
        )
        self.assertEqual(
            command[:8],
            [
                "uv",
                "run",
                "--frozen",
                "--project",
                "scripts",
                "--group",
                "qualification",
                "python",
            ],
        )
        for module in (
            "scripts.test_hepta_learning_artifacts_qualification",
            "scripts.test_hepta_learning_artifacts_claims",
            "scripts.test_hepta_learning_artifacts_ci",
            "scripts.test_hepta_lane_e_registry",
            "scripts.test_hepta_pon_pair_ci",
        ):
            self.assertIn(module, command)
        all_commands = "\n".join(step.get("run", "") for step in self.job["steps"])
        self.assertNotIn("materialize_learning_artifacts_host", all_commands)
        self.assertNotIn("host-finalizer", all_commands)

    def test_learning_inputs_select_the_owner_while_unrelated_prose_stays_light(self):
        for path in (
            "codex-rs/hepta-learning-artifacts/src/storage.rs",
            "codex-rs/hepta-agentd/src/cognitive_ranker.rs",
            "qualification/learning-artifacts/STATUS.json",
            "docs/modules/learning.artifacts/TECHNICAL.md",
            "scripts/hepta-learning-artifacts-qualification.py",
            "scripts/hepta_learning_artifacts_qualification.py",
            "scripts/hepta_learning_artifacts_claims.py",
            "scripts/hepta-lane-e-closure.py",
            "scripts/test_hepta_learning_artifacts_ci.py",
        ):
            with self.subTest(path=path):
                self.assertTrue(select([path])["learning"])
                self.assertFalse(select([path])["full_repo"])
        self.assertFalse(select(["docs/modules/MODULE_DOCS.json"])["learning"])
        self.assertFalse(select(["README.md"])["learning"])
        self.assertTrue(select(["scripts/hepta_ci_exec.py"])["full_repo"])
        self.assertTrue(select([], force_full=True)["learning"])


if __name__ == "__main__":
    unittest.main()
