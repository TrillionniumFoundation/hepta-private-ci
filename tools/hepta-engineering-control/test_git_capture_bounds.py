"""Real subprocess regressions for bounded Git capture and exit attribution."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import tracemalloc
import unittest
from unittest import mock

import deployment_inventory
from control_engineering_v2 import candidate, git_security
from control_engineering_v2.control_plane import EngineeringError


class GitCaptureMemoryTests(unittest.TestCase):
    def _reader(self, name):
        if name == "security":
            return lambda: git_security.run_git_bytes(
                Path("."), "fixture", maximum_output_bytes=4096
            )
        if name == "candidate":
            return lambda: candidate._git_bytes(
                Path("."), "fixture", maximum_output=4096
            )
        return lambda: deployment_inventory.git(Path("."), "fixture")

    def _assert_parent_memory_bounded(self, name):
        original_popen = subprocess.Popen
        producer = (
            "import os\n"
            "for _ in range(128): os.write(1, b'x' * 65536)\n"
        )

        def spawn(argv, *args, **kwargs):
            self.assertEqual(argv[0], "git")
            return original_popen(
                [sys.executable, "-I", "-B", "-c", producer], *args, **kwargs
            )

        expected_error = (
            deployment_inventory.InventoryError
            if name == "inventory"
            else EngineeringError
        )
        self.assertFalse(tracemalloc.is_tracing(), "fixture owns memory tracing")
        with mock.patch("subprocess.Popen", side_effect=spawn), mock.patch.object(
            deployment_inventory, "MAX_BYTES", 4096
        ):
            tracemalloc.start()
            try:
                with self.assertRaises(expected_error):
                    self._reader(name)()
                _current, peak = tracemalloc.get_traced_memory()
            finally:
                tracemalloc.stop()
        self.assertLess(
            peak,
            1024 * 1024,
            "B67_CAPTURE_BEFORE_LIMIT: whole child output entered parent memory",
        )

    def test_security_capture_is_bounded_before_rejection(self):
        self._assert_parent_memory_bounded("security")

    def test_candidate_capture_is_bounded_before_rejection(self):
        self._assert_parent_memory_bounded("candidate")

    def test_inventory_capture_is_bounded_before_rejection(self):
        self._assert_parent_memory_bounded("inventory")

    def test_inventory_stderr_is_also_bounded(self):
        original_popen = subprocess.Popen

        def spawn(argv, *args, **kwargs):
            return original_popen(
                [sys.executable, "-I", "-B", "-c",
                 "import os; os.write(2, b'e' * 4097)"],
                *args, **kwargs,
            )

        with mock.patch("subprocess.Popen", side_effect=spawn), mock.patch.object(
            deployment_inventory, "MAX_BYTES", 4096
        ):
            with self.assertRaises(deployment_inventory.InventoryError):
                deployment_inventory.git(Path("."), "fixture")

    def test_allowed_nonzero_git_exit_keeps_bounded_stdout(self):
        original_popen = subprocess.Popen

        def spawn(argv, *args, **kwargs):
            return original_popen(
                [sys.executable, "-I", "-B", "-c",
                 "import os; os.write(1, b'kept'); raise SystemExit(7)"],
                *args, **kwargs,
            )

        with mock.patch("subprocess.Popen", side_effect=spawn):
            self.assertEqual(
                candidate._git_bytes(
                    Path("."), "fixture", allow_failure=True, maximum_output=4
                ),
                b"kept",
            )
            with self.assertRaisesRegex(EngineeringError, "git_operation_failed"):
                candidate._git_bytes(Path("."), "fixture", maximum_output=4)


class ProcessCaptureTests(unittest.TestCase):
    def capture(self, source, *, timeout=3, maximum=4096):
        from control_engineering_v2.process_capture import run_spooled

        return run_spooled(
            [sys.executable, "-I", "-B", "-c", source],
            timeout=timeout,
            maximum_output_bytes=maximum,
        )

    def test_exact_limit_is_accepted_for_both_streams(self):
        result = self.capture(
            "import os; os.write(1, b'o' * 4096); os.write(2, b'e' * 4096)"
        )
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, b"o" * 4096)
        self.assertEqual(result.stderr, b"e" * 4096)

    def test_zero_limit_accepts_empty_output(self):
        result = self.capture("pass", maximum=0)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, b"", b""))

    def test_each_overflow_is_a_supervision_failure(self):
        from control_engineering_v2.process_capture import OutputLimitExceeded

        for stream in (1, 2):
            with self.subTest(stream=stream):
                with self.assertRaises(OutputLimitExceeded):
                    self.capture(f"import os; os.write({stream}, b'x' * 4097)")

    def test_real_failure_exit_codes_are_not_synthesized(self):
        for code in (7, 124, 125, 127):
            with self.subTest(code=code):
                result = self.capture(f"raise SystemExit({code})")
                self.assertEqual(result.returncode, code)

    def test_deadline_terminates_the_owned_direct_child(self):
        with tempfile.TemporaryDirectory(prefix="hepta-capture-timeout-") as temporary:
            marker = Path(temporary) / "finished"
            source = (
                "import pathlib, time; time.sleep(0.6); "
                f"pathlib.Path({str(marker)!r}).write_text('finished')"
            )
            original_popen = subprocess.Popen
            children = []

            def spawn(*args, **kwargs):
                child = original_popen(*args, **kwargs)
                children.append(child)
                return child

            with mock.patch("subprocess.Popen", side_effect=spawn):
                with self.assertRaises(subprocess.TimeoutExpired):
                    self.capture(source, timeout=0.1)
            self.assertEqual(len(children), 1)
            self.assertIsNotNone(children[0].returncode, "owned child was reaped")
            self.assertNotEqual(children[0].returncode, 0)
            self.assertFalse(marker.exists())

    def test_start_failure_does_not_become_real_exit_127(self):
        from control_engineering_v2.process_capture import run_spooled

        with tempfile.TemporaryDirectory(prefix="hepta-capture-start-") as temporary:
            with self.assertRaises(OSError):
                run_spooled(
                    [str(Path(temporary) / "absent-executable")],
                    timeout=1,
                    maximum_output_bytes=4096,
                )

    def test_fallback_preserves_real_exit(self):
        from control_engineering_v2 import process_capture

        # Force the portable direct-child path without pretending to have
        # Windows process-group semantics on the native test host.
        with mock.patch.object(process_capture, "_RETAIN_GROUP_LEADER", False):
            result = self.capture("raise SystemExit(23)")
        self.assertEqual(result.returncode, 23)


if __name__ == "__main__":
    unittest.main()
