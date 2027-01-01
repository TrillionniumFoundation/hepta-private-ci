"""Real builder lifecycle regressions; synthetic Python children, no Rust or model."""
import contextlib
import importlib.util
import os
from pathlib import Path
import signal
import sys
import tempfile
import unittest
from unittest import mock

SOURCE = Path(__file__).with_name("build_package.py")
SPEC = importlib.util.spec_from_file_location("build_package_under_test", SOURCE)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


@contextlib.contextmanager
def fixture(name):
    retained = os.environ.get("BUILD_PACKAGE_TEST_FIXTURES")
    if retained:
        directory = Path(retained).resolve() / name
        directory.mkdir(parents=True, exist_ok=False, mode=0o700)
        yield directory
    else:
        with tempfile.TemporaryDirectory(prefix="build-lifecycle-") as directory:
            yield Path(directory)


class CompletedChild:
    def __init__(self, exit_code=0):
        self.pid = 424242
        self.args = ["synthetic-no-spawn"]
        self.returncode = None
        self.exit_code = exit_code

    def wait(self, timeout):
        self.returncode = self.exit_code
        return self.returncode

    def poll(self):
        return self.returncode


class CompilerLifecycleTests(unittest.TestCase):
    def test_zero_exit_keeps_actual_return_code(self):
        with fixture("zero_exit") as directory:
            record = {"commands": []}
            MODULE.compile_once(
                [sys.executable, "-I", "-B", "-c", "print('compiler fixture')"],
                directory, directory, record,
            )
            attempt = record["commands"][0]
            self.assertTrue(attempt["started"])
            self.assertEqual(attempt["status"], "returned")
            self.assertTrue(attempt["exit_code_known"])
            self.assertEqual(attempt["exit_code"], 0)
            self.assertEqual((directory / "BUILD_STDOUT.log").read_bytes(), b"compiler fixture\n")
            self.assertEqual((directory / "BUILD_STDERR.log").read_bytes(), b"")

    def test_nonzero_exit_keeps_actual_return_code(self):
        with fixture("nonzero_exit") as directory:
            record = {"commands": []}
            with self.assertRaisesRegex(RuntimeError, "native compilation failed"):
                MODULE.compile_once(
                    [sys.executable, "-I", "-B", "-c", "raise SystemExit(23)"],
                    directory, directory, record,
                )
            attempt = record["commands"][0]
            self.assertTrue(attempt["started"])
            self.assertEqual(attempt["status"], "returned")
            self.assertTrue(attempt["exit_code_known"])
            self.assertEqual(attempt["exit_code"], 23)

    def test_cleanup_retains_leader_until_last_mutating_group_signal(self):
        process = CompletedChild()
        events, clock = [], [0]
        last_signal = [None]
        original_wait = process.wait

        def wait(timeout):
            events.append(("reap", timeout))
            return original_wait(timeout)

        def observe(kind, pid, flags):
            self.assertEqual(kind, MODULE.os.P_PID)
            self.assertEqual(pid, process.pid)
            self.assertTrue(flags & MODULE.os.WNOWAIT)
            self.assertIsNone(process.returncode)
            events.append(("observe", pid))
            return object()

        def killpg(pid, signum):
            self.assertEqual(pid, process.pid)
            if signum:
                self.assertIsNone(
                    process.returncode,
                    "BUILD-PROCESS-OWNERSHIP-01 mutating group signal after leader reap",
                )
                last_signal[0] = signum
                events.append(("signal", signum))
            elif last_signal[0] == signal.SIGKILL:
                raise ProcessLookupError("original group gone")
            # A group observed after releasing the PID may have a different
            # owner. The old algorithm must not send it another mutating signal.

        def monotonic():
            clock[0] += 1
            return clock[0]

        process.wait = wait
        with mock.patch.object(MODULE.signal, "getsignal", return_value=signal.SIG_DFL), \
             mock.patch.object(MODULE.os, "waitid", side_effect=observe), \
             mock.patch.object(MODULE.os, "killpg", side_effect=killpg), \
             mock.patch.object(MODULE.time, "monotonic", side_effect=monotonic), \
             mock.patch.object(MODULE.time, "sleep"):
            receipt = MODULE.stop_compiler(process)
        self.assertTrue(receipt["termination_confirmed"])
        self.assertEqual(receipt["leader_exit_code"], 0)
        self.assertEqual(receipt["signals"], ["SIGTERM", "SIGKILL"])
        reap = next(i for i, event in enumerate(events) if event[0] == "reap")
        self.assertTrue(all(i < reap for i, event in enumerate(events) if event[0] == "signal"))

    def test_nondefault_sigchld_is_rejected_before_spawn(self):
        with fixture("nondefault_sigchld") as directory:
            record = {"commands": []}
            process = CompletedChild(exit_code=23)
            # Both exact counters are unchanged; sum-first arithmetic loses a low bit.
            unchanged_usage = mock.Mock(ru_utime=1.0, ru_stime=3 * 2.0 ** -54)
            caught = None
            with mock.patch.object(MODULE.signal, "getsignal", return_value=signal.SIG_IGN), \
                 mock.patch.object(MODULE.resource, "getrusage", return_value=unchanged_usage) as usage, \
                 mock.patch.object(MODULE.subprocess, "Popen", return_value=process) as spawn:
                try:
                    MODULE.compile_once(["synthetic-no-spawn"], directory, directory, record)
                except RuntimeError as error:
                    caught = error
            self.assertEqual(
                spawn.call_count, 0,
                "BUILD-PROCESS-OWNERSHIP-01 missing default SIGCHLD pre-spawn guard",
            )
            self.assertIsInstance(caught, RuntimeError)
            self.assertIn("exclusive child ownership", str(caught))
            self.assertFalse(record["commands"][0]["started"])
            self.assertEqual(usage.call_args_list, [mock.call(MODULE.resource.RUSAGE_CHILDREN)] * 2)
            self.assertEqual(
                record["commands"][0]["cpu_seconds"], 0.0,
                "BUILD-CPU-DELTA-01 unchanged child counters must report exact zero",
            )


if __name__ == "__main__":
    unittest.main()
