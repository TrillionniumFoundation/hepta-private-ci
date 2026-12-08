"""Dispatch failure and receipt-join tests; all process creation is mocked."""

from copy import deepcopy
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from .event_memory_dev_io import admit_original, read_exact, write_record
from .event_memory_dev_run import dispatch, read_observation, run
from .model_protocol import canonical
from .test_event_memory_dev_io import DevelopmentIOTests


class DevelopmentRunTests(unittest.TestCase):
    def test_failed_launch_is_persisted_without_fabricated_child_or_retry(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            def fail(*args, **kwargs):
                self.assertTrue((root/"probe-PROCESS-ATTEMPT.json").exists())
                raise OSError("injected prelaunch failure")
            with patch("experiments.verification_cell_verify1.event_memory_dev_run.subprocess.Popen", side_effect=fail) as launch:
                result, checksum = dispatch(root, "probe", "unused.fixture", [], 1,
                    dict(role="suite", plan_sha256="a"*64, attempt_sha256="b"*64))
            self.assertEqual(launch.call_count, 1)
            self.assertEqual((result["status"], result["actual_child_created"], result["child_pid"]), ("FAILED", None, None))
            self.assertEqual(read_exact(root/"probe-EXECUTION.json", checksum), result)

    def test_timeout_preserves_partial_streams_and_uses_original_process_handle(self):
        class FakeProcess:
            pid = 99999
            returncode = None
            killed = False
            def communicate(self, timeout=None):
                if not self.killed:
                    raise subprocess.TimeoutExpired("fixture", timeout, output="partial")
                self.returncode = -9
                return "partial original stdout", "partial original stderr"
            def kill(self):
                self.killed = True
            def poll(self):
                return self.returncode
        with tempfile.TemporaryDirectory() as folder:
            process = FakeProcess()
            with patch("experiments.verification_cell_verify1.event_memory_dev_run.subprocess.Popen", return_value=process) as launch:
                result, _ = dispatch(Path(folder), "timeout", "unused.fixture", [], 1,
                                     dict(role="suite", plan_sha256="a"*64, attempt_sha256="b"*64))
            self.assertEqual(launch.call_count, 1)
            self.assertTrue(process.killed)
            self.assertEqual((result["status"], result["stdout"], result["stderr"]),
                             ("TIMEOUT", "partial original stdout", "partial original stderr"))

    def test_stored_observation_cannot_self_declare_different_checks(self):
        DevelopmentIOTests.setUpClass()
        fixture = DevelopmentIOTests()
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            attempt_sha, execution, _ = fixture.fixture(root)
            (root/"ATTEMPT.json").rename(root/"M_A1-ATTEMPT.json")
            execution_sha = write_record(root/"M_A1-EXECUTION.json", execution)
            result = admit_original(fixture.plan, "a"*64, root/"M_A1-ATTEMPT.json", attempt_sha,
                                    root/"M_A1-EXECUTION.json", execution_sha)
            observation_sha = write_record(root/"M_A1-OBSERVATION.json", result)
            reference = dict(attempt_sha256=attempt_sha, execution_sha256=execution_sha, observation_sha256=observation_sha)
            self.assertEqual(read_observation(root, fixture.plan, "a"*64, "M_A1", reference), result)
            changed = deepcopy(result)
            changed["receipt"]["checks"] = []
            (root/"M_A1-OBSERVATION.json").unlink()
            reference["observation_sha256"] = write_record(root/"M_A1-OBSERVATION.json", changed)
            with self.assertRaises(ValueError):
                read_observation(root, fixture.plan, "a"*64, "M_A1", reference)

    def test_failed_state_worker_stops_without_replaying_any_suite(self):
        failure = dict(status="FAILED", returncode=None, waited_child_cpu_ns=None, actual_child_created=None)
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder)/"run"
            with patch("experiments.verification_cell_verify1.event_memory_dev_run.dispatch", return_value=(failure, "a"*64)) as launch:
                summary = run(output)
            result = json.loads((output/"RESULT.json").read_text())
            self.assertEqual(launch.call_count, 1)
            self.assertEqual(summary["status"], "BOUNDARY_FAILURE")
            self.assertEqual((result["declared_suites"], result["not_declared_suites"], result["execution_launch_attempts"]), (0, 5, 0))
            self.assertIsNone(result["actual_solve_invocations"])
            self.assertEqual(list(output.glob("*-ATTEMPT.json")), [output/"RUN-ATTEMPT.json"])


if __name__ == "__main__":
    unittest.main()
