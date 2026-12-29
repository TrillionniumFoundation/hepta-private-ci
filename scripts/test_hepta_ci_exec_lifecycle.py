"""Run the workflow's lifecycle count gate against ordinary child processes."""

import json
import os
from pathlib import Path
import shlex
import subprocess
import sys

from scripts.test_hepta_ci_exec import GitExecutionFixture


ROOT = Path(__file__).resolve().parents[1]


class SignedIntentLifecycleGateTests(GitExecutionFixture):
    def setUp(self):
        super().setUp()
        workflow = (
            ROOT / ".github/workflows/hepta-architecture-convergence.yml"
        ).read_text()
        commands = [
            shlex.split(line.strip())
            for line in workflow.splitlines()
            if "--test signed_intent_recovery" in line
        ]
        if len(commands) != 1:
            raise ValueError("Expected one signed-intent recovery lifecycle command")
        command = commands[0]
        separator = command.index("--")
        self.runner_args = command[2:separator]
        self.runner_args[self.runner_args.index("--output") + 1] = str(self.result)
        self.child_args = command[separator + 1 :]
        self.child = self.root / "ordinary_child.py"
        self.child.write_text(
            "import json, os, sys\n"
            "from pathlib import Path\n"
            "Path(os.environ['FIXTURE_DISPATCH']).write_text(json.dumps(sys.argv[1:]))\n"
            "print(os.environ['FIXTURE_OUTPUT'])\n"
            "raise SystemExit(int(os.environ['FIXTURE_EXIT']))\n"
        )

    def invoke_lifecycle(self, output, child_exit=0):
        result = subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts/hepta_ci_exec.py"),
                *self.runner_args,
                "--",
                sys.executable,
                str(self.child),
                *self.child_args,
            ],
            cwd=self.repo,
            env={
                **os.environ,
                "SOURCE_SHA": self.source,
                "TESTED_SHA": self.source,
                "BASE_SHA": "0" * 40,
                "HEPTA_CI_LANE": "source-head",
                "FIXTURE_DISPATCH": str(self.marker),
                "FIXTURE_OUTPUT": output,
                "FIXTURE_EXIT": str(child_exit),
            },
            text=True,
            capture_output=True,
            timeout=10,
        )
        self.assertEqual(json.loads(self.marker.read_text()), self.child_args)
        return result

    def test_zero_discovered_tests_cannot_satisfy_lifecycle(self):
        result = self.invoke_lifecycle("test result: ok. 0 passed; 0 failed;")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(self.receipt()["status"], "failed")

    def test_only_one_recovery_test_cannot_satisfy_lifecycle(self):
        result = self.invoke_lifecycle("test result: ok. 1 passed; 0 failed;")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(self.receipt()["observed_passed_tests"], 1)

    def test_two_recovery_tests_satisfy_lifecycle(self):
        result = self.invoke_lifecycle("test result: ok. 2 passed; 0 failed;")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.receipt()["status"], "passed")

    def test_ignored_test_does_not_replace_second_recovery_test(self):
        result = self.invoke_lifecycle(
            "test result: ok. 1 passed; 0 failed; 1 ignored;"
        )
        self.assertEqual(result.returncode, 1, result.stderr)

    def test_missing_test_summary_cannot_satisfy_lifecycle(self):
        result = self.invoke_lifecycle("ordinary setup completed")
        self.assertEqual(result.returncode, 1, result.stderr)

    def test_reported_failure_cannot_be_hidden_by_zero_child_exit(self):
        result = self.invoke_lifecycle("test result: FAILED. 2 passed; 1 failed;")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(self.receipt()["observed_failed_tests"], 1)

    def test_setup_failure_retains_actual_exit_code(self):
        result = self.invoke_lifecycle("ordinary setup failed", child_exit=37)
        self.assertEqual(result.returncode, 37, result.stderr)
        self.assertEqual(self.receipt()["command_exit_code"], 37)

    def test_nonzero_child_exit_is_not_overridden_by_two_passed_tests(self):
        result = self.invoke_lifecycle(
            "test result: ok. 2 passed; 0 failed;", child_exit=7
        )
        self.assertEqual(result.returncode, 7, result.stderr)
        self.assertEqual(self.receipt()["status"], "failed")
