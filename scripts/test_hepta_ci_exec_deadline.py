"""Exercise real process deadlines and strict process-state observation."""

import contextlib
import errno
import hashlib
import io
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

import hepta_ci_exec as executor


def process_state(stat: Path) -> str | None:
    """A vanished procfs task is gone; all other read failures remain errors."""
    try:
        return stat.read_text().rsplit(")", 1)[1].split()[0]
    except (FileNotFoundError, ProcessLookupError):
        return None


class CommandDeadlineTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.log = self.root / "command.log"

    def execute(self, code, **kwargs):
        started = time.monotonic()
        with contextlib.redirect_stdout(io.StringIO()):
            record = executor.execute_logged(
                [sys.executable, "-c", code],
                self.log,
                timeout_seconds=0.75,
                **kwargs,
            )
        self.assertLess(
            time.monotonic() - started, 10, "command lifecycle did not converge"
        )
        data = self.log.read_bytes()
        self.assertEqual(record["log_bytes"], len(data))
        self.assertEqual(record["log_sha256"], hashlib.sha256(data).hexdigest())
        return record

    def test_silent_process_times_out(self):
        record = self.execute("import time; time.sleep(60)")
        self.assertTrue(record["timed_out"])
        self.assertNotEqual(record["returncode"], 0)
        self.assertEqual(record["observed_passed_tests"], 0)

    def test_diagnostics_before_timeout_survive(self):
        record = self.execute(
            "import time; print('before timeout', flush=True); time.sleep(60)"
        )
        self.assertTrue(record["timed_out"])
        self.assertEqual(self.log.read_bytes(), b"before timeout\n")

    @unittest.skipUnless(os.name == "posix", "POSIX process-group semantics")
    def test_eof_is_not_completion(self):
        record = self.execute(
            "import os,time; os.close(1); os.close(2); time.sleep(60)"
        )
        self.assertTrue(record["timed_out"])
        self.assertNotEqual(record["returncode"], 0)

    @unittest.skipUnless(sys.platform == "linux", "Linux process-state observation")
    def test_exited_parent_cannot_leave_a_running_pipe_holder(self):
        child_code = (
            "import os,time; from pathlib import Path; "
            "print(os.getpid(),Path('/proc/self/stat').read_text().strip(),flush=True); "
            "time.sleep(60)"
        )
        record = self.execute(
            "import subprocess,sys\n"
            f"subprocess.Popen([sys.executable,'-c',{child_code!r}])\n"
        )
        self.assertTrue(record["timed_out"])
        self.assertEqual(
            record["returncode"], 0, "parent itself should have exited normally"
        )
        namespace_pid, initial_stat = self.log.read_text().strip().split(" ", 1)
        self.assertGreater(int(namespace_pid), 0)
        proc_pid = int(initial_stat.split(" ", 1)[0])
        starttime = initial_stat.rsplit(")", 1)[1].split()[19]
        self.assert_descendant_stopped(proc_pid, starttime)

    def assert_descendant_stopped(self, proc_pid: int, starttime: str) -> None:
        # The mounted procfs may expose a different PID namespace. Observe the
        # child's own procfs identity and never mistake a reused PID for it.
        # An orphan may briefly remain a zombie until init reaps it. It must no
        # longer execute or retain a pipe after process-group cancellation.
        for _ in range(100):
            stat = Path(f"/proc/{proc_pid}/stat")
            try:
                fields = stat.read_text().rsplit(")", 1)[1].split()
            except (FileNotFoundError, ProcessLookupError):
                break
            if fields[19] != starttime or fields[0] == "Z":
                break
            time.sleep(0.01)
        else:
            # No bare-PID fallback signal: PID reuse or namespace differences
            # would make ownership uncertain. The executor owns cancellation;
            # the bounded fixture expires itself even if this assertion fails.
            self.fail("descendant survived process-group cancellation")

    @unittest.skipUnless(os.name == "posix", "POSIX session semantics")
    def test_detached_pipe_holder_does_not_deadlock_stream_close(self):
        child_pid = None
        try:
            record = self.execute(
                "import subprocess,sys\n"
                "child=subprocess.Popen([sys.executable,'-c','import time; time.sleep(60)'],"
                "start_new_session=True)\n"
                "print(child.pid, flush=True)\n"
            )
            child_pid = int(self.log.read_text().strip())
            self.assertTrue(record["timed_out"])
        finally:
            # Deliberately escaped sessions need a real sandbox in production;
            # the executor does not claim to own or terminate them.
            if child_pid is not None:
                try:
                    os.kill(child_pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass

    def test_normal_exit_is_not_a_timeout(self):
        record = self.execute("print('finished')")
        self.assertEqual(record["returncode"], 0)
        self.assertFalse(record["timed_out"])
        self.assertFalse(record["output_limit_exceeded"])

    def test_output_cap_remains_independent_of_deadline(self):
        record = self.execute(
            "import sys; sys.stdout.write('x'*100000)", maximum_bytes=73
        )
        self.assertTrue(record["output_limit_exceeded"])
        self.assertFalse(record["timed_out"])
        self.assertEqual(self.log.read_bytes(), b"x" * 73)

    def test_invalid_bounds_dispatch_nothing(self):
        for bound in (0, -1, True, float("nan"), float("inf")):
            with (
                self.subTest(bound=bound),
                patch.object(executor.subprocess, "Popen") as popen,
            ):
                with self.assertRaises(ValueError):
                    executor.execute_logged(
                        ["not-dispatched"], self.log, timeout_seconds=bound
                    )
                popen.assert_not_called()
        self.assertFalse(self.log.exists())

    def test_cli_retains_failed_receipt_instead_of_successful_parent_exit(self):
        repo = self.root / "repo"
        repo.mkdir()

        def git(*args):
            return subprocess.check_output(
                ["git", "-C", str(repo), *args], text=True, stderr=subprocess.PIPE
            ).strip()

        git("init", "-q")
        git("config", "user.name", "deadline fixture")
        git("config", "user.email", "deadline@example.invalid")
        (repo / "input").write_text("owned source\n")
        git("add", "input")
        git("commit", "-qm", "fixture")
        sha = git("rev-parse", "HEAD")
        output = self.root / "result.json"
        command = [
            sys.executable,
            str(Path(executor.__file__).resolve()),
            "--output",
            str(output),
            "--timeout-seconds",
            "0.5",
            "--",
            sys.executable,
            "-c",
            "import time; time.sleep(60)",
        ]
        result = subprocess.run(
            command,
            cwd=repo,
            capture_output=True,
            text=True,
            timeout=10,
            env={
                **os.environ,
                "SOURCE_SHA": sha,
                "TESTED_SHA": sha,
                "BASE_SHA": sha,
                "HEPTA_CI_LANE": "source-head",
            },
        )
        record = json.loads(output.read_text())
        self.assertEqual(result.returncode, 124, result.stderr)
        self.assertEqual(record["status"], "failed")
        self.assertTrue(record["timed_out"])
        self.assertEqual(record["before"], record["after"])
        self.assertEqual(record["exit_code"], 124)


class ProcessStateObservationTests(unittest.TestCase):
    def test_process_disappearance_during_open_or_read_is_gone(self):
        for error in (
            FileNotFoundError(errno.ENOENT, "task disappeared before open"),
            ProcessLookupError(errno.ESRCH, "task disappeared during read"),
        ):
            with (
                self.subTest(error=error),
                patch.object(Path, "read_text", side_effect=error),
            ):
                self.assertIsNone(process_state(Path("/proc/123/stat")))

    def test_permission_and_other_io_failures_are_not_process_exit(self):
        for error in (
            PermissionError(errno.EACCES, "permission denied"),
            OSError(errno.EIO, "failed stat read"),
        ):
            with (
                self.subTest(error=error),
                patch.object(Path, "read_text", side_effect=error),
            ):
                with self.assertRaises(type(error)) as caught:
                    process_state(Path("/proc/123/stat"))
                self.assertIs(caught.exception, error)

    def test_live_and_zombie_states_remain_distinct_observations(self):
        with tempfile.TemporaryDirectory() as directory:
            stat = Path(directory) / "stat"
            for state in ("R", "S", "Z"):
                with self.subTest(state=state):
                    stat.write_text(f"123 (task with ) parentheses) {state} 1 2 3\n")
                    self.assertEqual(process_state(stat), state)


if __name__ == "__main__":
    unittest.main()
