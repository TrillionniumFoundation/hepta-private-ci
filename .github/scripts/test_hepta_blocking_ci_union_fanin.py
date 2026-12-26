#!/usr/bin/env python3
"""Real result admission for the combined required-job boundary."""

import itertools
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

import hepta_blocking_ci_union_fanin as gate


def environment(
    *,
    native=False,
    full=False,
    windows=False,
    memory=False,
    learning=False,
    ndu=False,
    ledger=False,
    taskflow=False,
    event="pull_request",
):
    return {
        "NATIVE": str(native).lower(),
        "FULL_REPO": str(full).lower(),
        "WINDOWS_WAL": str(windows).lower(),
        "MEMORY_FEDERATION": str(memory).lower(),
        "LEARNING": str(learning).lower(),
        "NDU_V6": str(ndu).lower(),
        "LEDGERWRITER_REPLAY_REQUESTED": str(ledger).lower(),
        "TASKFLOW_REPLAY_REQUESTED": str(taskflow).lower(),
        "EVENT_NAME": event,
    }


def needs(skipped=()):
    return {
        job: {"result": "skipped" if job in skipped else "success"}
        for job in gate.EXPECTED_JOBS
    }


class CombinedBlockingFanInTests(unittest.TestCase):
    def test_exact_current_and_source_job_inventory_is_retained(self):
        self.assertEqual(len(gate.CURRENT_JOBS), 16)
        self.assertEqual(len(gate.SOURCE_JOBS), 18)
        self.assertEqual(len(gate.EXPECTED_JOBS), 23)
        self.assertEqual(
            gate.SOURCE_JOBS - gate.CURRENT_JOBS,
            {
                "ndu-v6",
                "learning-operator-qualification",
                "authbus-owner-replay",
                "recovery-owner-replay",
                "ledgerwriter-owner-replay",
                "taskflow-owner-replay",
                "taskflow-owner-current",
            },
        )
        self.assertEqual(
            gate.CURRENT_JOBS - gate.SOURCE_JOBS,
            {
                "memory-federation",
                "granite-v3-export",
                "granite-v3-independent-review",
                "cognitive-schema",
                "windows-scope-wal",
            },
        )

    def test_missing_and_extra_jobs_fail_before_either_original_subset(self):
        env = environment(native=True, full=True, windows=True, memory=True)
        for job in gate.EXPECTED_JOBS:
            data = needs()
            del data[job]
            with (
                self.subTest(missing=job),
                self.assertRaisesRegex(ValueError, "dependency set"),
            ):
                gate.check(data, env)
        data = needs()
        data["unreviewed-success"] = {"result": "success"}
        with self.assertRaisesRegex(ValueError, "dependency set"):
            gate.check(data, env)

    def test_full_repository_cannot_skip_current_reverse_consumers(self):
        env = environment(native=True, full=True, windows=True, memory=True)
        self.assertIn("hepta-scoped", gate.source_allowed_skipped(env))
        gate.check(
            needs(
                {
                    "lightweight",
                    "ledgerwriter-owner-replay",
                    "taskflow-owner-replay",
                    "ndu-v6",
                }
            ),
            env,
        )
        for result in ("skipped", "failure", "cancelled"):
            data = needs()
            data["hepta-scoped"]["result"] = result
            with (
                self.subTest(result=result),
                self.assertRaisesRegex(ValueError, "did not succeed"),
            ):
                gate.check(data, env)

    def test_selected_source_jobs_must_really_succeed(self):
        selected = (
            ("ndu-v6", {"ndu": True}),
            ("learning-operator-qualification", {"learning": True}),
            ("ledgerwriter-owner-replay", {"ledger": True}),
            ("taskflow-owner-replay", {"taskflow": True}),
            ("taskflow-owner-current", {}),
            ("authbus-owner-replay", {"full": True, "windows": True}),
            ("recovery-owner-replay", {"full": True, "windows": True}),
        )
        for job, extra in selected:
            env = environment(native=True, memory=True, **extra)
            gate.check(needs(), env)
            for outcome in ("skipped", "failure", "cancelled"):
                data = needs()
                data[job]["result"] = outcome
                with (
                    self.subTest(job=job, outcome=outcome),
                    self.assertRaisesRegex(ValueError, "did not succeed"),
                ):
                    gate.check(data, env)

    def test_selected_current_only_jobs_remain_mandatory(self):
        selected = (
            ("memory-federation", environment(memory=True)),
            ("cognitive-schema", environment(native=True, memory=True)),
            ("windows-scope-wal", environment(native=True, memory=True, windows=True)),
            (
                "granite-v3-export",
                environment(native=True, memory=True, windows=True, full=True),
            ),
            (
                "granite-v3-independent-review",
                environment(native=True, memory=True, windows=True, full=True),
            ),
        )
        for job, env in selected:
            for outcome in ("skipped", "failure", "cancelled"):
                data = needs()
                data[job]["result"] = outcome
                with (
                    self.subTest(job=job, outcome=outcome),
                    self.assertRaisesRegex(ValueError, "did not succeed"),
                ):
                    gate.check(data, env)

    def test_only_inapplicable_jobs_may_skip_across_original_scopes(self):
        native_scopes = (
            dict(),
            dict(memory=True),
            dict(native=True, memory=True),
            dict(native=True, memory=True, windows=True),
            dict(native=True, memory=True, windows=True, full=True),
        )
        for native, learning, ndu, ledger, taskflow, event in itertools.product(
            native_scopes,
            (False, True),
            (False, True),
            (False, True),
            (False, True),
            ("pull_request", "push"),
        ):
            if ndu and not native.get("native", False):
                continue
            env = environment(
                **native,
                learning=learning,
                ndu=ndu,
                ledger=ledger,
                taskflow=taskflow,
                event=event,
            )
            allowed_current = gate.current_allowed_skipped(
                env["NATIVE"],
                env["FULL_REPO"],
                env["WINDOWS_WAL"],
                env["MEMORY_FEDERATION"],
            )
            allowed_source = gate.source_allowed_skipped(env)
            allowed = (
                (allowed_current - gate.SOURCE_JOBS)
                | (allowed_source - gate.CURRENT_JOBS)
                | (allowed_current & allowed_source)
            )
            with self.subTest(environment=env):
                gate.check(needs(allowed), env)
                for job in gate.EXPECTED_JOBS - allowed:
                    with self.assertRaisesRegex(ValueError, "did not succeed"):
                        gate.check(needs(allowed | {job}), env)

    def test_no_failure_or_cancellation_is_an_allowed_skip(self):
        env = environment(event="push")
        for job in gate.EXPECTED_JOBS:
            for result in ("failure", "cancelled"):
                data = needs()
                data[job]["result"] = result
                with (
                    self.subTest(job=job, result=result),
                    self.assertRaisesRegex(ValueError, "did not succeed"),
                ):
                    gate.check(data, env)

    def test_missing_and_malformed_context_never_disables_a_gate(self):
        for name in gate.BOOLEAN_INPUTS:
            for value in (None, "", "TRUE", "False", "0"):
                env = environment()
                if value is None:
                    del env[name]
                else:
                    env[name] = value
                with (
                    self.subTest(name=name, value=value),
                    self.assertRaisesRegex(ValueError, "explicit lowercase"),
                ):
                    gate.check(needs(), env)
        for value in (None, "", "unknown", "pull_request_target"):
            env = environment()
            env["EVENT_NAME"] = value
            with (
                self.subTest(event=value),
                self.assertRaisesRegex(ValueError, "actual PR or push"),
            ):
                gate.check(needs(), env)
        with self.assertRaisesRegex(ValueError, "requires native"):
            gate.check(needs(), environment(ndu=True))

    def test_cli_propagates_real_failure_and_rejects_invalid_needs(self):
        script = Path(gate.__file__)
        env = {
            **os.environ,
            **environment(native=True, full=True, memory=True, windows=True),
        }
        good = subprocess.run(
            [sys.executable, str(script)],
            env={**env, "NEEDS": json.dumps(needs())},
            capture_output=True,
            text=True,
        )
        self.assertEqual(good.returncode, 0, good.stderr + good.stdout)
        failed = needs()
        failed["taskflow-owner-current"]["result"] = "failure"
        for payload in (json.dumps(failed), "null", "[]", "{"):
            bad = subprocess.run(
                [sys.executable, str(script)],
                env={**env, "NEEDS": payload},
                capture_output=True,
                text=True,
            )
            self.assertEqual(bad.returncode, 1)
            self.assertIn("Blocking CI rejected:", bad.stdout)


if __name__ == "__main__":
    unittest.main()
