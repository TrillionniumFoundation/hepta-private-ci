# Copyright 2026 Muvon Un Limited
# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Ordinary unit tests of the exact embedded owner helper; no process launch."""
from __future__ import annotations

import json
import os
from pathlib import Path
from types import SimpleNamespace
import unittest


class EvaluationOwnerDeadlineTests(unittest.TestCase):
    def setUp(self):
        source = Path(__file__).with_name("jobs.rs").read_text(encoding="utf-8")
        begin = "# BEGIN HIA EVALUATION OWNER BOUND V1"
        end = "# END HIA EVALUATION OWNER BOUND V1"
        self.assertEqual(source.count(begin), 1)
        self.assertEqual(source.count(end), 1)
        helper = source[source.index(begin):source.index(end) + len(end)]
        self.now = 1_000_000_000
        self.clock = SimpleNamespace(implementation="clock_gettime(CLOCK_MONOTONIC)",
                                     monotonic=True, adjustable=False)
        namespace = {"json": json, "os": os, "time": SimpleNamespace(
            monotonic_ns=lambda: self.now, get_clock_info=lambda _: self.clock)}
        exec(compile(helper, "<original-owner-deadline-helper>", "exec"), namespace)
        self.bind = namespace["hia_evaluation_owner_bound"]
        self.key = "HEPTA_HIA_EVALUATION_DEADLINE_V1"
        self.request = {"job_id": "original-job", "platform": "linux",
                        "args": ["--hia-evaluate-window-v1"], "timeout_seconds": 120}

    def test_original_host_prespawn_bound_overwrites_untrusted_environment(self):
        env = {self.key: "caller-supplied", "unchanged": "value"}
        self.bind(self.request, env, None)
        record = json.loads(env[self.key])
        self.assertEqual(record["deadline_ns"], 120_999_000_000)
        self.assertEqual(record["parent_pid"], os.getpid())
        self.assertEqual(record["job_id"], "original-job")
        self.assertEqual(record["clock"], "linux-clock-monotonic-ns")
        self.now += 5_000_000_000
        self.assertEqual(json.loads(env[self.key])["deadline_ns"], record["deadline_ns"])
        self.assertEqual(env["unchanged"], "value")

    def test_bound_is_conservative_at_upper_float_rounding_boundary(self):
        for timeout in (1, 120, 3600):
            self.now = (1 << 63) - 1 - timeout * 1_000_000_000
            env = {}
            self.bind({**self.request, "timeout_seconds": timeout}, env, None)
            bound = json.loads(env[self.key])["deadline_ns"]
            # A zero-delay original float timer is the earliest case. Compare
            # its actual binary64 rational value without decimal rounding.
            owner = self.now / 1_000_000_000 + float(timeout)
            numerator, denominator = owner.as_integer_ratio()
            self.assertLessEqual(bound * denominator, numerator * 1_000_000_000)

    def test_invalid_duration_or_clock_never_publishes_a_deadline(self):
        for timeout in (True, 0, 3601):
            env = {self.key: "untrusted"}
            with self.assertRaises(ValueError):
                self.bind({**self.request, "timeout_seconds": timeout}, env, None)
            self.assertNotIn(self.key, env)
        self.clock.implementation = "other-host-clock"
        env = {}
        with self.assertRaises(ValueError):
            self.bind(self.request, env, None)
        self.assertNotIn(self.key, env)

    def test_selected_owner_is_not_relabelled_and_nonopted_call_is_unchanged(self):
        env = {self.key: "untrusted"}
        with self.assertRaises(ValueError):
            self.bind(self.request, env, 121.0)
        self.assertNotIn(self.key, env)
        legacy = {self.key: "original-value", "other": "kept"}
        self.bind({**self.request, "args": []}, legacy, None)
        self.assertEqual(legacy, {self.key: "original-value", "other": "kept"})
        with self.assertRaises(ValueError):
            self.bind({**self.request, "platform": "macos"}, env, None)


if __name__ == "__main__":
    unittest.main()
