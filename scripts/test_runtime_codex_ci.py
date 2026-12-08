"""Exercise the actual scope, fan-in and workflow receipt consumers."""

import json
import os
from pathlib import Path
import re
import subprocess
import sys
import unittest

import yaml

from scripts.hepta_ci_scope import select
from scripts.runtime_codex_qualification import required_skips

ROOT = Path(__file__).resolve().parent.parent


def workflow(name):
    return yaml.load(
        (ROOT / ".github/workflows" / name).read_text(), Loader=yaml.BaseLoader
    )


class QualificationWorkflowTests(unittest.TestCase):
    def check_needs(self, needs, allowed, expected):
        return subprocess.run(
            [sys.executable, str(ROOT / ".github/scripts/check_ci_results.py")],
            env={
                **os.environ,
                "NEEDS": json.dumps(needs),
                "ALLOWED_SKIPPED": json.dumps(allowed),
                "EXPECTED_NEEDS": json.dumps(expected),
            },
            capture_output=True,
            text=True,
        )

    def test_only_initial_push_can_omit_the_merge_lane(self):
        expected = ["exact-head", "synthetic-merge"]
        success = {name: {"result": "success"} for name in expected}
        skipped = {**success, "synthetic-merge": {"result": "skipped"}}
        for event, base in (("pull_request", "a" * 40), ("push", "a" * 40)):
            allowed = required_skips(event, base)
            self.assertEqual(self.check_needs(success, allowed, expected).returncode, 0)
            self.assertNotEqual(
                self.check_needs(skipped, allowed, expected).returncode, 0
            )
        allowed = required_skips("push", "0" * 40)
        self.assertEqual(self.check_needs(skipped, allowed, expected).returncode, 0)
        self.assertNotEqual(
            self.check_needs(
                {"exact-head": {"result": "success"}}, allowed, expected
            ).returncode,
            0,
        )
        for event, base in (
            ("pull_request", "0" * 40),
            ("push", ""),
            ("workflow_dispatch", "a" * 40),
        ):
            with self.subTest(event=event), self.assertRaises(ValueError):
                required_skips(event, base)

    def test_current_caller_requires_runtime_for_native_and_runtime_contract_changes(
        self,
    ):
        caller = workflow("blocking-ci.yml")
        job = caller["jobs"]["runtime-codex"]
        self.assertIn("runtime-codex", caller["jobs"]["required"]["needs"])
        self.assertEqual(job["uses"], "./.github/workflows/runtime-codex-required.yml")
        self.assertIn("needs.scope.outputs.runtime_codex", job["if"])
        for paths in (
            ["codex-rs/hepta-neuron/src/model_worker.rs"],
            ["codex-rs/hepta-infer-worker-host/src/native_app_server.rs"],
            ["docs/modules/runtime.codex/OPERATIONS.md"],
            ["scripts/runtime_codex_target_host_receipt.py"],
        ):
            with self.subTest(paths=paths):
                self.assertTrue(select(paths)["runtime_codex"])
        self.assertFalse(select(["README.md"])["runtime_codex"])

        run = next(
            step["run"]
            for step in caller["jobs"]["required"]["steps"]
            if step.get("name") == "Require successful applicable dependencies"
        )
        policy = re.search(r"python3 - <<'PY'\n(.*?)\nPY", run, re.S).group(1)
        for selected in ("true", "false", ""):
            result = subprocess.run(
                [sys.executable, "-c", policy],
                env={
                    **os.environ,
                    **{name.upper(): "false" for name in select([])},
                    "NATIVE": "false",
                    "FULL_REPO": "false",
                    "RUNTIME_CODEX": selected,
                },
                capture_output=True,
                text=True,
            )
            if not selected:
                self.assertNotEqual(result.returncode, 0)
                continue
            self.assertEqual(result.returncode, 0, result.stderr)
            allowed = json.loads(result.stdout)
            needs = {
                name: {"result": "skipped" if name in allowed else "success"}
                for name in caller["jobs"]["required"]["needs"]
            }
            needs["runtime-codex"] = {"result": "skipped"}
            checked = self.check_needs(needs, allowed, list(needs))
            self.assertEqual(
                checked.returncode == 0, selected == "false", checked.stderr
            )

    def test_required_lanes_keep_exact_history_and_enforce_uploaded_receipts(self):
        required = workflow("runtime-codex-required.yml")
        self.assertEqual(required["permissions"], {"contents": "read"})
        self.assertEqual(
            required["jobs"]["required"]["needs"], ["exact-head", "synthetic-merge"]
        )
        for lane in ("exact-head", "synthetic-merge"):
            job = required["jobs"][lane]
            self.assertEqual(job["timeout-minutes"], "120")
            steps = job["steps"]
            checkout = next(
                step
                for step in steps
                if step.get("uses", "").startswith("actions/checkout@")
            )
            self.assertEqual(checkout["with"]["fetch-depth"], "1")
            execute = next(step for step in steps if step.get("id") == "qualify")
            enforce = next(
                step
                for step in steps
                if step.get("name", "").startswith("Enforce complete")
            )
            self.assertIn("runtime_codex_qualification.py run", execute["run"])
            self.assertIn("runtime_codex_qualification.py verify", enforce["run"])
            self.assertIn('test "$OUTCOME" = success', enforce["run"])
            self.assertIn("--run-attempt", enforce["run"])
            self.assertIn("--candidate-tree", enforce["run"])
            if lane == "synthetic-merge":
                fetch = next(
                    step
                    for step in steps
                    if "hepta_ci_history.py" in step.get("run", "")
                )
                self.assertIn(
                    '--full-history --with-blobs --commit "$BASE_SHA" --commit "$SOURCE_SHA"',
                    fetch["run"],
                )
                for step in steps:
                    if "hepta_ci_runner_disk.py" in step.get("run", ""):
                        self.assertEqual(
                            step["env"]["SOURCE_SHA"], "${{ steps.merge.outputs.sha }}"
                        )

    def test_attestation_reconstructs_merge_and_never_downloads_a_skipped_initial_artifact(
        self,
    ):
        steps = workflow("runtime-codex-main-attestation.yml")["jobs"]["attest"][
            "steps"
        ]
        merge = next(
            index for index, step in enumerate(steps) if step.get("id") == "merge"
        )
        for index, step in enumerate(steps):
            if "synthetic-merge" in step.get("with", {}).get("name", ""):
                self.assertIn("github.run_attempt", step["with"]["name"])
                self.assertIn("github.event.before !=", step["if"])
            if step.get("uses", "").startswith("actions/attest-build-provenance@"):
                self.assertIn(
                    "runtime_codex_qualification.py verify", steps[index - 1]["run"]
                )
                if "merge" in step["name"]:
                    self.assertLess(merge, index)

    def test_target_driver_request_policy_and_attestation_are_separate_from_candidate(
        self,
    ):
        target = workflow("runtime-codex-target-host.yml")["jobs"]["qualify"]
        self.assertEqual(target["timeout-minutes"], "180")
        self.assertEqual(
            target["environment"], "runtime-codex-production-qualification"
        )
        steps = target["steps"]
        checkouts = [
            step["with"]
            for step in steps
            if step.get("uses", "").startswith("actions/checkout@")
        ]
        self.assertEqual(
            [(entry["path"], entry["ref"]) for entry in checkouts],
            [
                ("qualification-driver", "${{ github.sha }}"),
                ("qualification-source", "${{ inputs.source_sha }}"),
            ],
        )
        verify = next(step for step in steps if step.get("id") == "verify")
        for expected in (
            "qualification-driver/scripts/runtime_codex_target_host_receipt.py",
            "--request-sha256",
            "--policy-sha256",
            "--source-tree",
        ):
            self.assertIn(expected, verify["run"])
        execution = next(step for step in steps if step.get("id") == "harness")
        self.assertIn("qualification-driver/scripts/hepta_ci_exec.py", execution["run"])
        self.assertIn("--confirmation", execution["run"])
        self.assertNotIn("rm -rf", execution["run"])
        attest = next(
            step
            for step in steps
            if step.get("uses", "").startswith("actions/attest-build-provenance@")
        )
        for outcome in ("harness", "source_check", "verify"):
            self.assertIn(f"steps.{outcome}.outcome == 'success'", attest["if"])


if __name__ == "__main__":
    unittest.main()
