"""Ordinary clock/failure tests. No Core, VM, native image or provider call."""
from __future__ import annotations

import io
import json
import os
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from hepta import hia_evaluation_window as window
from hepta.hia_agent_store import AgentRejected


class Clock:
    def __init__(self):
        self.mono = 1_000_000_000
        self.wall = 1_000_000_000_000
        self.wall_read_delay = 0

    def monotonic_ns(self):
        return self.mono

    def time_ns(self):
        self.mono += self.wall_read_delay
        return self.wall

    @staticmethod
    def get_clock_info(_name):
        return SimpleNamespace(implementation="clock_gettime(CLOCK_MONOTONIC)",
                               monotonic=True, adjustable=False)


class Events:
    def __init__(self):
        self.rows, self.refs = [], []

    def event(self, stage, kind):
        self.rows.append((stage, kind))

    def artifact(self, stage, ref):
        self.refs.append((stage, ref))


@unittest.skipUnless(sys.platform == "linux", "same-host Linux clock contract")
class EvaluationWindowTests(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.mock = patch.object(window, "time", self.clock)
        self.mock.start()
        self.addCleanup(self.mock.stop)

    def make(self):
        return window.EvaluationWindow(100_000_000_000, "job-1", 123)

    def test_sampling_delay_and_wall_rollback_do_not_renew_the_bound(self):
        value = self.make()
        self.clock.wall_read_delay = 2_000_000_000
        value.bind_context(self.clock.wall + 20_000_000_000)
        self.assertEqual(value.bound_ns, 21_000_000_000)
        self.clock.wall_read_delay = 0
        self.clock.wall -= 100_000_000_000
        self.assertEqual(value.child_deadline_ns(), 11_000_000_000)
        self.clock.mono = 21_000_000_000
        with self.assertRaises(AgentRejected):
            value.check_final()

    def test_forward_wall_expiry_and_rebinding_are_rejected(self):
        value = self.make()
        target = self.clock.wall + 50_000_000_000
        value.bind_context(target)
        with self.assertRaises(AgentRejected):
            value.bind_context(target + 1)
        self.clock.wall = target
        with self.assertRaises(AgentRejected):
            value.check_final()

    def test_original_environment_is_required_and_strict(self):
        value = {"schema": "hepta.hia.evaluate-owner-bound.v1",
                 "clock": "linux-clock-monotonic-ns", "deadline_ns": 100_000_000_000,
                 "job_id": "job-1", "parent_pid": os.getppid()}
        with patch.dict(os.environ, {window.ENV: json.dumps(value), "HEPTA_RUNTIME_JOB_ID": "job-1"}):
            self.assertEqual(window.EvaluationWindow.from_environment().deadline_ns, value["deadline_ns"])
            for change in ({"parent_pid": True}, {"clock": "controller-wall"},
                           {"deadline_ns": True}, {"job_id": "other-job"}):
                with patch.dict(os.environ, {window.ENV: json.dumps({**value, **change})}):
                    with self.assertRaises((ValueError, AgentRejected)):
                        window.EvaluationWindow.from_environment()
            duplicate = json.dumps(value)[:-1] + ',"deadline_ns":100000000000}'
            with patch.dict(os.environ, {window.ENV: duplicate}):
                with self.assertRaises(ValueError):
                    window.EvaluationWindow.from_environment()

    def test_cleanup_reserve_prevents_another_batch(self):
        value = self.make()
        value.bind_context(self.clock.wall + 50_000_000_000)
        self.clock.mono = value.bound_ns - window.CLEANUP_NS - window.FINALIZE_NS
        calls = []
        with self.assertRaises(AgentRejected):
            window.bounded_batch(value, Events(), 1, (0,), 0, 1, lambda **kw: calls.append(kw))
        self.assertEqual(calls, [])

    def test_primary_survives_failed_error_retention(self):
        value, events = self.make(), Events()
        primary, retention = RuntimeError("first"), OSError("retention")
        def event(stage, kind):
            if kind == 2:
                raise retention
        events.event = event
        def fail():
            raise primary
        with self.assertRaises(RuntimeError) as raised:
            window.bounded_call(value, events, 0, fail)
        self.assertIs(raised.exception, primary)
        self.assertIs(primary.hia_secondary_errors[0], retention)

    def test_late_artifact_reference_is_retained_without_success(self):
        value, events, ref = self.make(), Events(), {"original": "reference"}
        def stored():
            self.clock.mono = value.bound_ns
            return ref
        with self.assertRaises(AgentRejected):
            window.bounded_artifact(value, events, 5, stored)
        self.assertEqual(events.refs, [(5, ref)])
        self.assertEqual(events.rows, [(5, 0), (5, 1)])

    def test_final_flush_after_deadline_is_not_success(self):
        value, events = self.make(), Events()
        clock = self.clock
        class LateStream(io.BytesIO):
            def flush(self):
                clock.mono = value.bound_ns
        output = LateStream()
        with self.assertRaises(AgentRejected):
            window.finish_report(value, events, b"original\n", output)
        self.assertEqual(output.getvalue(), b"original\n")
        self.assertEqual(events.rows, [(8, 0), (8, 1)])

    def test_report_cap_and_partial_write_fail_before_success(self):
        value, events = self.make(), Events()
        output = io.BytesIO()
        with self.assertRaises(AgentRejected):
            window.finish_report(value, events, b"x" * (32 * 1024 + 1), output)
        self.assertEqual(output.getvalue(), b"")
        class Partial:
            def write(self, data):
                return len(data) - 1
            def flush(self):
                raise AssertionError("partial write must not be accepted")
        with self.assertRaises(OSError):
            window.finish_report(value, events, b"original", Partial())


if __name__ == "__main__":
    unittest.main()
