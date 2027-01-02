"""Ordinary failure seams for the existing runner; Popen is never executed."""
from __future__ import annotations

from hashlib import sha256
import json
import os
import subprocess
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from hepta import hia_agent_runner as runner
from hepta import hia_evaluation_progress as progress


@unittest.skipUnless(sys.platform == "linux", "original runner is Linux")
class EvaluationRunnerBoundTests(unittest.TestCase):
    def test_absolute_parent_cap_is_not_renewed_during_preparation(self):
        now = [100_000_000]
        original_wire = runner.wire
        def consume_preparation(value):
            data = original_wire(value)
            now[0] += 20_000_000
            return data
        with patch.object(runner, "time", SimpleNamespace(monotonic_ns=lambda: now[0])), \
                patch.object(runner, "wire", side_effect=consume_preparation), \
                patch.object(runner.subprocess, "Popen", side_effect=AssertionError("must not spawn")) as spawn:
            result = runner.run_native_batch(b"{}", {}, [], _mode="reference",
                timeout_ms=30000, _deadline_ns=110_000_000)
        spawn.assert_not_called()
        self.assertEqual(result["status"], "budget_exceeded")
        self.assertFalse(result["started"])
        self.assertTrue(result["termination_confirmed"])
        self.assertGreaterEqual(int(result["wall_ns"]), 20_000_000)

    def test_final_validation_late_return_is_budget_exceeded(self):
        now = [100_000_000]
        payload = json.dumps({"schema": "hepta.hia.agent.reference-observation.v1",
            "artifact_sha256": sha256(b"{}").hexdigest(), "planned_cases": 0,
            "warmup": 0, "repetitions": 1, "complete": True, "observations": []}).encode()
        class Process:
            pid, returncode, args = 123, 0, ["unused"]
            def communicate(self, *args, **kwargs):
                return payload, b""
        def parse_then_expire(data):
            result = json.loads(data)
            now[0] = 200_000_000
            return result
        with patch.object(runner, "time", SimpleNamespace(monotonic_ns=lambda: now[0])), \
                patch.object(runner, "json", SimpleNamespace(loads=parse_then_expire)), \
                patch.object(runner.subprocess, "Popen", return_value=Process()) as spawn, \
                patch.object(runner.os, "killpg", side_effect=ProcessLookupError):
            result = runner.run_native_batch(b"{}", {}, [], _mode="reference",
                timeout_ms=30000, _deadline_ns=150_000_000)
        self.assertEqual(spawn.call_count, 1)
        self.assertEqual(result["status"], "budget_exceeded")
        self.assertTrue(result["report"]["complete"])
        self.assertGreaterEqual(int(result["wall_ns"]), 100_000_000)

    def test_child_progress_uses_final_original_native_budget_minimum(self):
        clock = SimpleNamespace(monotonic_ns=lambda: 100_000_000)
        reader, writer = os.pipe()
        self.addCleanup(os.close, reader)
        self.addCleanup(os.close, writer)
        scope = SimpleNamespace(job_id="job-1", parent_pid=os.getpid(), deadline_ns=500_000_000)
        ledger = progress.Progress(writer, "1" * 64, scope)
        reservation = ledger.reserve_batch(1, (7,), 0, 1, 500_000_000)
        seen = []
        payload = json.dumps({"schema": "hepta.hia.agent.reference-observation.v1",
            "artifact_sha256": sha256(b"{}").hexdigest(), "planned_cases": 1,
            "warmup": 0, "repetitions": 1, "complete": True, "observations": [{}]}).encode()
        class Process:
            pid, returncode, args = 123, 0, ["unused"]
            def communicate(self, data, **kwargs):
                seen.append(json.loads(data)["entry_progress"])
                return payload, b""
        with patch.object(runner, "time", clock), patch.object(progress, "time", clock), \
                patch.object(runner.subprocess, "Popen", return_value=Process()), \
                patch.object(runner.os, "killpg", side_effect=ProcessLookupError):
            result = runner.run_native_batch(b"{}", {}, [{}], _mode="reference",
                timeout_ms=10, _deadline_ns=500_000_000, _progress=reservation)
        self.assertEqual(result["status"], "returned")
        self.assertEqual(len(seen), 1)
        self.assertEqual(seen[0]["deadline_ns"], 110_000_000)
        self.assertEqual(reservation.deadline, 110_000_000)
        os.set_blocking(reader, False)
        rows = [json.loads(x) for x in os.read(reader, 4096).splitlines()]
        self.assertIn(["HIAE1_cap", reservation.start, 1, 110_000_000], rows)

    def test_cleanup_error_does_not_replace_original_communicate_timeout(self):
        primary = subprocess.TimeoutExpired(["original-child"], 0.05)
        cleanup = OSError("original child could not be drained")
        class Process:
            pid, returncode, args, calls = 123, None, ["unused"], 0
            def communicate(self, *args, **kwargs):
                self.calls += 1
                raise primary if self.calls == 1 else cleanup
        child = Process()
        with patch.object(runner, "time", SimpleNamespace(monotonic_ns=lambda: 100_000_000)), \
                patch.object(runner.subprocess, "Popen", return_value=child), \
                patch.object(runner.os, "killpg"), self.assertRaises(subprocess.TimeoutExpired) as raised:
            runner.run_native_batch(b"{}", {}, [], _mode="reference",
                timeout_ms=30000, _deadline_ns=150_000_000)
        self.assertIs(raised.exception, primary)
        self.assertIs(primary.hia_secondary_errors[0], cleanup)
        self.assertEqual(child.calls, 2)


if __name__ == "__main__":
    unittest.main()
