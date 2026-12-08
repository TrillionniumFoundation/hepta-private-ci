#!/usr/bin/env python3
"""Regression tests for required-job scope and exact-needs admission."""

import itertools
import json
import os
from pathlib import Path
import re
import subprocess
import unittest

from hepta_blocking_ci_fanin import EXPECTED_JOBS, allowed_skipped, check


def needs_with_skips(skips: set[str]) -> dict[str, dict[str, str]]:
    return {
        name: {"result": "skipped" if name in skips else "success"}
        for name in EXPECTED_JOBS
    }


SCOPE_NAMES = (
    "native",
    "full_repo",
    "pon_pair",
    "learning",
    "runtime_codex",
    "chat_owner",
)
SCOPES = [
    dict(zip(SCOPE_NAMES, (native, full, *extra), strict=True))
    for native, full in (("false", "false"), ("true", "false"), ("true", "true"))
    for extra in itertools.product(("false", "true"), repeat=4)
]
ROOT = Path(__file__).resolve().parents[2]


class BlockingCiFanInTests(unittest.TestCase):
    def test_valid_scope_combinations_accept_only_inapplicable_skips(self):
        for scope in SCOPES:
            with self.subTest(scope=scope):
                allowed = allowed_skipped(**scope)
                self.assertNotIn("scope", allowed)
                self.assertNotIn("blob-size-policy", allowed)
                self.assertNotIn("codespell", allowed)
                check(needs_with_skips(allowed), **scope)

    def test_missing_or_noncanonical_scope_is_never_static(self):
        for key in SCOPE_NAMES:
            for value in (None, "", "TRUE", "False", "0", "1"):
                scope = {name: "false" for name in SCOPE_NAMES}
                scope[key] = value
                with self.subTest(key=key, value=value):
                    with self.assertRaisesRegex(ValueError, "explicit lowercase"):
                        check(needs_with_skips(set()), **scope)

    def test_full_repo_cannot_disable_native(self):
        scope = {name: "false" for name in SCOPE_NAMES}
        scope["full_repo"] = "true"
        with self.assertRaisesRegex(ValueError, "requires native"):
            check(needs_with_skips(set()), **scope)

    def test_missing_or_extra_required_job_rejected(self):
        for scope in SCOPES:
            required = needs_with_skips(allowed_skipped(**scope))
            with self.subTest(scope=scope):
                for job in EXPECTED_JOBS:
                    with self.subTest(removed=job):
                        reduced = dict(required)
                        del reduced[job]
                        with self.assertRaisesRegex(ValueError, "dependency set"):
                            check(reduced, **scope)
                expanded = dict(required)
                expanded["unreviewed-job"] = {"result": "success"}
                with self.assertRaisesRegex(ValueError, "dependency set"):
                    check(expanded, **scope)

    def test_skipping_applicable_job_is_rejected(self):
        for scope in SCOPES:
            allowed = allowed_skipped(**scope)
            for job in EXPECTED_JOBS - allowed:
                with self.subTest(scope=scope, skipped=job):
                    with self.assertRaisesRegex(ValueError, "did not succeed"):
                        check(needs_with_skips(allowed | {job}), **scope)

    def test_failure_and_cancellation_never_count_as_skipped(self):
        for scope in SCOPES:
            allowed = allowed_skipped(**scope)
            for outcome, job in itertools.product(
                ("failure", "cancelled"), EXPECTED_JOBS
            ):
                needs = needs_with_skips(allowed)
                needs[job]["result"] = outcome
                with self.subTest(scope=scope, outcome=outcome, job=job):
                    with self.assertRaisesRegex(ValueError, "did not succeed"):
                        check(needs, **scope)

    def test_each_added_lane_retains_its_own_scope_condition(self):
        scope = {name: "false" for name in SCOPE_NAMES}
        extra_lanes = {
            "pon_pair": "pon-native-pair",
            "learning": "learning-artifacts-qualification",
            "runtime_codex": "runtime-codex",
            "chat_owner": "hepta-chat-owner",
        }
        for flag, job in extra_lanes.items():
            with self.subTest(flag=flag):
                self.assertIn(job, allowed_skipped(**scope))
                enabled = dict(scope, **{flag: "true"})
                self.assertNotIn(job, allowed_skipped(**enabled))
        full = dict(scope, native="true", full_repo="true")
        self.assertNotIn("learning-artifacts-qualification", allowed_skipped(**full))

    def test_real_required_job_pins_every_dependency_and_runs_the_helper(self):
        workflow = (ROOT / ".github/workflows/blocking-ci.yml").read_text()
        block = workflow.split("\n  required:\n", 1)[1]
        jobs = re.findall(r"^      - ([a-z][a-z0-9-]*)$", block, re.MULTILINE)
        self.assertEqual(len(jobs), len(set(jobs)))
        self.assertEqual(set(jobs), set(EXPECTED_JOBS))
        declared = json.loads(
            re.search(r"^          EXPECTED_NEEDS: '(.+)'$", block, re.MULTILINE).group(
                1
            )
        )
        self.assertEqual(declared, jobs)
        shell = block.split("        run: |\n", 1)[1]
        shell = "\n".join(
            line[10:] if line.startswith("          ") else line
            for line in shell.splitlines()
        )
        self.assertIn("python3 .github/scripts/hepta_blocking_ci_fanin.py", shell)
        for scope in SCOPES:
            env = dict(
                os.environ, **{name.upper(): value for name, value in scope.items()}
            )
            env["NEEDS"] = json.dumps(needs_with_skips(allowed_skipped(**scope)))
            with self.subTest(scope=scope):
                result = subprocess.run(
                    ["bash", "-c", shell],
                    cwd=ROOT,
                    env=env,
                    capture_output=True,
                    text=True,
                    timeout=10,
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
