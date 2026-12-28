"""Fixed cleanup successor controls: six labelled pure faults and one real command."""
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import errno
import os
import sys

from control_base_v1 import ControlBase
from control_support_v1 import wire
import direct_pair_process as owned

PURE_SCOPE = "pure syscall fault injection with actual isolated file IO; no OS process or utility evidence"


class CleanupControls(ControlBase):
    def fake_child(self, returncode=None):
        # This identity is never sent to an unpatched signal/wait syscall.
        return SimpleNamespace(pid=701, returncode=returncode)

    def fake_wait(self, pid=701):
        # Deliberately synthetic, never a measured cost or an admitted receipt.
        return pid, 9, SimpleNamespace(ru_utime=0.0, ru_stime=0.0)

    def directory(self, name="pure-cleanup"):
        directory = self.root / name
        directory.mkdir(mode=0o700)
        return directory

    def retain_pure(self, cleanup, errors, signals, waits):
        self.note("pure-cleanup-result", {
            "scope": PURE_SCOPE, "cleanup": cleanup,
            "errors": [{"type": type(error).__name__, "message": str(error)} for error in errors],
            "signal_calls": [list(call.args) for call in signals.call_args_list],
            "wait_calls": [list(call.args) for call in waits.call_args_list],
            "actual_process_starts": 0, "actual_arm_starts": 0,
            "production_reward_authorized": False,
        })

    def test_C01_signal_error_keeps_primary_and_still_records_wait(self):
        directory = self.root / "pure-run-owned"
        fake, primary = self.fake_child(), wire.Refusal("fixed pure primary failure")
        python = owned.ProgramPin(str(Path(sys.executable).resolve()), "0" * 64)
        collector = owned.ProgramPin(str(Path(owned.collector_source.__file__)), "0" * 64)
        with patch.object(owned, "read_pin", return_value=b"pure-pin-check"), \
                patch.object(owned.subprocess, "Popen", return_value=fake) as spawn, \
                patch.object(owned, "read_ready_wait4", side_effect=primary), \
                patch.object(owned.os, "killpg", side_effect=PermissionError(errno.EPERM, "fixed injected signal refusal")) as signals, \
                patch.object(owned.os, "wait4", return_value=self.fake_wait()) as waits:
            with self.assertRaises(wire.Refusal) as raised:
                owned.run_owned(directory, ("pure-never-executed",), b"",
                    python=python, collector=collector, budget_ns=2_000_000_000,
                    output_limit=1024, cwd=self.root, env={})
        self.assertIs(raised.exception, primary)
        self.assertEqual(spawn.call_count, 1)  # mocked constructor, not a process
        cleanup = raised.exception.owned_cleanup_report
        self.assertEqual(cleanup["failure"]["type"], "Refusal")
        self.assertEqual(cleanup["signal"]["error"]["errno"], errno.EPERM)
        self.assertEqual(cleanup["wait4_pid"], fake.pid)
        self.assertEqual(cleanup["collector_exit_code"], -9)
        self.assertTrue(cleanup["collector_reaped"])
        self.assertFalse(cleanup["group_signal_acknowledged"])
        self.assertFalse(cleanup["original_wait4_confirmed"])
        self.assertFalse(cleanup["cleanup_confirmed"])
        self.assertTrue(cleanup["unknown_group_tail"])
        self.assertFalse(cleanup["owned_handle_quarantined"])
        self.assertTrue(cleanup["publication"]["result"]["returned"])
        self.retain_pure(cleanup, [primary], signals, waits)

    def test_C02_interrupted_wait_records_interruption_before_same_child_result(self):
        directory, fake = self.directory(), self.fake_child()
        interrupted = InterruptedError(errno.EINTR, "fixed injected wait interruption")
        with patch.object(owned.os, "killpg") as signals, \
                patch.object(owned.os, "wait4", side_effect=[interrupted, self.fake_wait()]) as waits:
            cleanup, errors = owned._finish_owned_collector(directory, fake, None, False)
        self.assertEqual(errors, [])
        self.assertEqual(cleanup["wait4"]["attempts"], 2)
        self.assertEqual(len(cleanup["wait4"]["interruptions"]), 1)
        self.assertEqual(cleanup["wait4"]["interruptions"][0]["errno"], errno.EINTR)
        self.assertEqual(cleanup["wait4_pid"], fake.pid)
        self.assertTrue(cleanup["collector_reaped"])
        self.assertTrue(cleanup["group_signal_acknowledged"])
        self.assertFalse(cleanup["original_wait4_confirmed"])
        self.assertFalse(cleanup["cleanup_confirmed"])
        self.assertTrue(cleanup["unknown_group_tail"])
        self.retain_pure(cleanup, errors, signals, waits)

    def test_C03_missing_child_result_quarantines_handle_and_blocks_new_launch(self):
        directory, fake = self.directory(), self.fake_child()
        # Only this synthetic object is removed by test cleanup. No production
        # unconfirmed handle is cleared or used as a new execution permission.
        self.addCleanup(lambda: owned._UNCONFIRMED_COLLECTORS.__setitem__(
            slice(None), [item for item in owned._UNCONFIRMED_COLLECTORS if item is not fake]))
        with patch.object(owned.os, "killpg") as signals, \
                patch.object(owned.os, "wait4", side_effect=ChildProcessError(errno.ECHILD, "fixed injected unknown wait")) as waits:
            cleanup, errors = owned._finish_owned_collector(directory, fake, None, False)
        self.assertEqual(len(errors), 1)
        self.assertEqual(cleanup["wait4"]["error"]["errno"], errno.ECHILD)
        self.assertIsNone(cleanup["wait4_pid"])
        self.assertFalse(cleanup["collector_reaped"])
        self.assertTrue(cleanup["group_signal_acknowledged"])
        self.assertTrue(cleanup["unknown_group_tail"])
        self.assertIsNone(fake.returncode)
        self.assertTrue(cleanup["owned_handle_quarantined"])
        self.assertTrue(any(item is fake for item in owned._UNCONFIRMED_COLLECTORS))
        self.assertFalse(cleanup["cleanup_confirmed"])
        blocked = self.root / "must-not-be-created"
        with patch.object(owned.subprocess, "Popen", side_effect=AssertionError("no new process allowed")) as spawn:
            with self.assertRaises(wire.Refusal):
                owned.run_owned(blocked, (), b"", python=None, collector=None,
                    budget_ns=1, output_limit=1, cwd=self.root, env={})
        spawn.assert_not_called()
        self.assertFalse(blocked.exists())
        self.retain_pure(cleanup, errors, signals, waits)

    def test_C04_complete_cleanup_frame_with_lost_ack_stays_uncertain(self):
        directory, fake = self.directory(), self.fake_child()
        real_publish = owned.publish

        def ack_loss(path, raw):
            real_publish(path, raw)
            if Path(path).name == "collector-cleanup.json":
                raise OSError(errno.EIO, "fixed injected acknowledgement loss after real publish")

        with patch.object(owned, "publish", side_effect=ack_loss), \
                patch.object(owned.os, "killpg") as signals, \
                patch.object(owned.os, "wait4", return_value=self.fake_wait()) as waits:
            cleanup, errors = owned._finish_owned_collector(directory, fake, None, False)
        raw = (directory / "collector-cleanup.json").read_bytes()
        original = wire.decoded(raw, 32 * 1024)
        self.assertEqual(len(errors), 1)
        self.assertIsNone(original["publication"]["result"]["returned"])
        self.assertFalse(cleanup["publication"]["result"]["returned"])
        self.assertEqual(cleanup["publication"]["result"]["error"]["errno"], errno.EIO)
        self.assertEqual(cleanup["attempted_cleanup_frame_sha256"], sha256(raw).hexdigest())
        self.assertEqual(cleanup["attempted_cleanup_frame_bytes"], len(raw))
        self.assertEqual(cleanup["wait4_pid"], fake.pid)
        self.assertTrue(cleanup["collector_reaped"])
        self.assertTrue(cleanup["group_signal_acknowledged"])
        self.assertFalse(original["original_wait4_confirmed"])
        self.assertFalse(original["cleanup_confirmed"])
        self.assertTrue(original["unknown_group_tail"])
        self.assertFalse(cleanup["cleanup_confirmed"])
        self.assertTrue(cleanup["unknown_group_tail"])
        self.retain_pure(cleanup, errors, signals, waits)

    def test_C05_request_write_error_does_not_skip_signal_wait_or_final_record(self):
        directory, fake = self.directory(), self.fake_child()
        real_publish = owned.publish

        def request_failure(path, raw):
            if Path(path).name == "collector-cleanup.request.json":
                raise OSError(errno.EIO, "fixed injected request write failure before write")
            real_publish(path, raw)

        with patch.object(owned, "publish", side_effect=request_failure), \
                patch.object(owned.os, "killpg") as signals, \
                patch.object(owned.os, "wait4", return_value=self.fake_wait()) as waits:
            cleanup, errors = owned._finish_owned_collector(directory, fake, None, False)
        self.assertEqual(len(errors), 1)
        self.assertFalse((directory / "collector-cleanup.request.json").exists())
        self.assertTrue((directory / "collector-cleanup.json").is_file())
        self.assertEqual(cleanup["publication"]["request"]["error"]["stage"], "publish")
        self.assertFalse(cleanup["publication"]["request"]["returned"])
        self.assertTrue(cleanup["publication"]["result"]["returned"])
        signals.assert_called_once_with(fake.pid, owned.signal.SIGKILL)
        waits.assert_called_once_with(fake.pid, owned.os.WNOHANG)
        self.assertTrue(cleanup["collector_reaped"])
        self.assertTrue(cleanup["group_signal_acknowledged"])
        self.assertFalse(cleanup["original_wait4_confirmed"])
        self.assertFalse(cleanup["cleanup_confirmed"])
        self.assertTrue(cleanup["unknown_group_tail"])
        self.retain_pure(cleanup, errors, signals, waits)

    def test_C06_already_reaped_handle_never_reuses_its_pid(self):
        directory, fake = self.directory(), self.fake_child(returncode=0)
        with patch.object(owned.os, "killpg") as signals, \
                patch.object(owned.os, "wait4") as waits:
            cleanup, errors = owned._finish_owned_collector(directory, fake, None, False)
        signals.assert_not_called()
        waits.assert_not_called()
        self.assertEqual(len(errors), 1)
        self.assertIsInstance(errors[0], wire.Refusal)
        self.assertFalse(cleanup["signal"]["attempted"])
        self.assertFalse(cleanup["collector_reaped"])
        self.assertFalse(cleanup["group_signal_acknowledged"])
        self.assertFalse(cleanup["cleanup_confirmed"])
        self.assertFalse(cleanup["owned_handle_quarantined"])
        self.retain_pure(cleanup, errors, signals, waits)

    def test_C07_actual_normal_collector_retains_real_wait4_and_cleanup(self):
        python_path = Path(sys.executable).resolve()
        collector_path = Path(owned.collector_source.__file__).resolve()
        python = owned.ProgramPin(str(python_path), sha256(python_path.read_bytes()).hexdigest())
        collector = owned.ProgramPin(str(collector_path), sha256(collector_path.read_bytes()).hexdigest())
        directory = self.root / "actual-owned-helper"
        receipt, raw, stdout, stderr = owned.run_owned(
            directory, (python.path, "-c", "import sys; sys.stdout.write('cleanup-control\\n')"), b"",
            python=python, collector=collector, budget_ns=2_000_000_000,
            output_limit=1024 * 1024, cwd=self.root,
            env={"PATH": os.environ["PATH"], "PYTHONDONTWRITEBYTECODE": "1", "LANG": "C", "LC_ALL": "C"})
        self.assertEqual(stdout, b"cleanup-control\n")
        self.assertEqual(stderr, b"")
        self.assertEqual(receipt["exit_code"], 0)
        self.assertTrue(receipt["scope_complete"])
        self.assertFalse(receipt["timed_out"])
        cleanup = wire.decoded((directory / "collector-cleanup.json").read_bytes(), 32 * 1024)
        self.assertEqual(cleanup["wait4_pid"], receipt["collector_pid"])
        self.assertEqual(receipt["wait4_pid"], receipt["child_pid"])
        self.assertTrue(cleanup["collector_reaped"])
        self.assertTrue(cleanup["group_signal_acknowledged"] or cleanup["signal"]["group_absent"])
        self.assertEqual(cleanup["cleanup_scope"], "collector-and-its-direct-command-child-only")
        self.assertTrue(cleanup["original_wait4_confirmed"])
        self.assertTrue(cleanup["cleanup_confirmed"])
        self.assertFalse(cleanup["unknown_group_tail"])
        self.assertFalse(cleanup["owned_handle_quarantined"])
        self.assertIsNone(cleanup["publication"]["result"]["returned"])
        self.note("actual-cleanup-helper-result", {
            "scope": "one real local helper and its collector; no paired task or Observer",
            "wait4_sha256": sha256(raw).hexdigest(), "collector_pid": receipt["collector_pid"],
            "command_child_pid": receipt["child_pid"], "measured_owned_command": receipt,
            "actual_helper_command_starts": 1, "actual_collector_starts": 1,
            "actual_parent_arm_starts": 0, "actual_candidate_arm_starts": 0,
            "actual_observer_attempts": 0, "production_reward_authorized": False,
        })
