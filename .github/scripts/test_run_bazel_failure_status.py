#!/usr/bin/env python3
"""Exercise real shell failures without replacing Bazel or its original controls."""

import unittest

import test_run_bazel_ci as original


class BazelFailureStatusTests(unittest.TestCase):
    # Share the original recording child and Windows configuration, not the
    # original test inventory. Every original test continues to run once.
    setUp = original.RunBazelCiIntegrationTest.setUp
    run_wrapper = original.RunBazelCiIntegrationTest.run_wrapper

    def test_failed_capture_cannot_report_success(self) -> None:
        tools = self.root / "capture tools"
        tools.mkdir()
        tee = tools / "tee"
        tee.write_bytes(
            b"#!/bin/sh\n"
            b"printf '%s\\n' 'failure fixture: tee' >&2\n"
            b"cat >/dev/null\nexit 23\n"
        )
        tee.chmod(0o755)
        result, calls = self.run_wrapper(
            "--", "test", "--", "//fake:target", tool_directory=tools
        )
        self.assertEqual(result.returncode, 23, result.stdout + result.stderr)
        self.assertEqual(len(calls), 1)
        self.assertIn("failure fixture: tee", result.stderr)

    def test_failed_capture_preserves_primary_bazel_failure(self) -> None:
        tools = self.root / "capture tools"
        tools.mkdir()
        tee = tools / "tee"
        tee.write_bytes(
            b"#!/bin/sh\n"
            b"printf '%s\\n' 'failure fixture: tee' >&2\n"
            b"cat >/dev/null\nexit 23\n"
        )
        tee.chmod(0o755)
        self.env["BAZEL_PROBE_FAIL"] = "1"
        result, calls = self.run_wrapper(
            "--", "test", "--", "//fake:target", tool_directory=tools
        )
        self.assertEqual(result.returncode, 37, result.stdout + result.stderr)
        self.assertEqual(len(calls), 1)
        self.assertIn("failure fixture: tee", result.stderr)

    def test_failed_test_log_tail_preserves_primary_bazel_failure(self) -> None:
        tools = self.root / "diagnostic tools"
        tools.mkdir()
        tail = tools / "tail"
        tail.write_bytes(
            b"#!/bin/sh\nprintf '%s\\n' 'failure fixture: tail' >&2\nexit 29\n"
        )
        tail.chmod(0o755)
        self.env["BAZEL_PROBE_FAIL"] = "1"
        result, calls = self.run_wrapper(
            "--print-failed-test-logs",
            "--",
            "test",
            "--",
            "//fake:target",
            tool_directory=tools,
        )
        self.assertEqual(result.returncode, 37, result.stdout + result.stderr)
        self.assertIn("Bazel test diagnostics failed", result.stderr)
        self.assertEqual(len(calls), 2)
        self.assertIn("failure fixture: tail", result.stderr)

    def test_original_success_and_complete_failure_controls_remain(self) -> None:
        result, _ = self.run_wrapper("--", "test", "--", "//fake:target")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.env["BAZEL_PROBE_FAIL"] = "1"
        result, calls = self.run_wrapper(
            "--print-failed-action-summary",
            "--print-failed-test-logs",
            "--",
            "test",
            "--",
            "//fake:target",
        )
        self.assertEqual(result.returncode, 37, result.stdout + result.stderr)
        self.assertIn("undefined symbol: __stack_chk_fail", result.stdout)
        self.assertIn("actual failing test diagnostic", result.stdout)
        self.assertEqual(len(calls), 3)

    def test_failed_action_summary_preserves_primary_bazel_failure(self) -> None:
        tools = self.root / "action diagnostic tools"
        tools.mkdir()
        awk = tools / "awk"
        awk.write_bytes(
            b"#!/bin/sh\nprintf '%s\\n' 'failure fixture: awk' >&2\nexit 31\n"
        )
        awk.chmod(0o755)
        self.env["BAZEL_PROBE_FAIL"] = "1"
        result, calls = self.run_wrapper(
            "--print-failed-action-summary",
            "--",
            "test",
            "--",
            "//fake:target",
            tool_directory=tools,
        )
        self.assertEqual(result.returncode, 37, result.stdout + result.stderr)
        self.assertIn("Bazel action diagnostics failed", result.stderr)
        self.assertIn("undefined symbol: __stack_chk_fail", result.stdout)
        self.assertEqual(len(calls), 1)
        self.assertIn("failure fixture: awk", result.stderr)


if __name__ == "__main__":
    unittest.main()
