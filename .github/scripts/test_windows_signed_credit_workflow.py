"""Portable controls for the real inline receipt gate; no native Rust is run."""

import copy
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import textwrap
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import hepta_ci_exec  # noqa: E402

WORKFLOW = ROOT / ".github/workflows/hepta-windows-private-state-native.yml"
CASE = (
    "circuit_cell::tests::credit_tests::signed_tests::"
    "signed_credit_rejects_cross_owner_ledger_episode_before_any_append"
)
SHA = "a" * 40
COMMAND = [
    "just",
    "test",
    "--locked",
    "-p",
    "codex-hepta-agentd",
    "--lib",
    "-E",
    f"test(={CASE})",
    "--test-threads",
    "1",
    "--no-tests",
    "fail",
    "--retries",
    "0",
]


def credit_program():
    workflow = WORKFLOW.read_text(encoding="utf-8")
    start = "      - name: Exercise the original signed-credit case on the exact Windows source\n"
    if workflow.count(start) != 1:
        raise AssertionError("exact signed-credit step must occur once")
    step = workflow.split(start, 1)[1].split("\n      - ", 1)[0]
    opening = "          @'\n"
    closing = "          '@ | python -\n"
    if step.count(opening) != 1 or step.count(closing) != 1:
        raise AssertionError("exact inline Python program must occur once")
    return textwrap.dedent(step.split(opening, 1)[1].split(closing, 1)[0])


def output(progress="", case=CASE, *, passed=1, failed=0):
    prefix = f"{progress} " if progress else ""
    return (
        f"        PASS [   0.015s] {prefix}codex-hepta-agentd {case}\n"
        f"     Summary [   0.029s] 1 tests run: {passed} passed, {failed} failed\n"
    )


class SignedCreditReceiptTests(unittest.TestCase):
    def run_gate(self, text, returncode=0, *, before=None, after=None, source_sha=SHA):
        identity = {
            "commit": SHA,
            "tree": "b" * 40,
            "parents": ["c" * 40],
            "dirty": [],
        }
        before = copy.deepcopy(identity if before is None else before)
        after = copy.deepcopy(before if after is None else after)
        data = text.encode("utf-8")
        with tempfile.TemporaryDirectory(prefix="credit-gate-") as directory:
            root = Path(directory)
            work = root / "repository" / "codex-rs"
            work.mkdir(parents=True)
            env = {
                "RUNNER_TEMP": str(root),
                "SOURCE_SHA": source_sha,
                "BASE_SHA": "d" * 40,
                "GITHUB_RUN_ID": "synthetic-portable-control",
                "GITHUB_RUN_ATTEMPT": "1",
                "GITHUB_JOB": "portable-receipt-control",
            }

            def native_call(command, *, stdout, stderr):
                self.assertEqual(command, COMMAND)
                self.assertEqual(stderr, subprocess.STDOUT)
                stdout.write(data)
                return subprocess.CompletedProcess(command, returncode)

            original_directory = Path.cwd()
            original_path = sys.path.copy()
            stream = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
            try:
                os.chdir(work)
                with (
                    patch.dict(os.environ, env),
                    patch.object(
                        hepta_ci_exec, "identity", side_effect=[before, after]
                    ),
                    patch.object(subprocess, "run", side_effect=native_call) as run,
                    patch.object(sys, "stdout", stream),
                    self.assertRaises(SystemExit) as stopped,
                ):
                    exec(compile(credit_program(), str(WORKFLOW), "exec"), {})
                record = json.loads(
                    (
                        root / "mem8-windows-credit-fixture/credit-fixture.json"
                    ).read_text()
                )
                self.assertEqual(stopped.exception.code, record["exit_code"])
                self.assertEqual(record["command"], COMMAND)
                self.assertEqual(record["minimum_tests"], 1)
                self.assertEqual(record["source_sha"], source_sha)
                self.assertEqual(record["run_id"], "synthetic-portable-control")
                if run.called:
                    raw = (
                        root / "mem8-windows-credit-fixture/credit-fixture.log"
                    ).read_bytes()
                    self.assertEqual(raw, data)
                    self.assertEqual(record["log_bytes"], len(data))
                    self.assertEqual(
                        record["log_sha256"], hashlib.sha256(data).hexdigest()
                    )
                    self.assertEqual(record["command_exit_code"], returncode)
                return record, run.call_count
            finally:
                os.chdir(original_directory)
                sys.path[:] = original_path
                stream.close()

    def assert_passes(self, text):
        record, calls = self.run_gate(text)
        self.assertEqual(calls, 1)
        self.assertEqual(record["exit_code"], 0)
        self.assertEqual(record["status"], "passed")
        self.assertEqual(record["observed_passed_tests"], 1)
        self.assertEqual(record["observed_failed_tests"], 0)
        self.assertEqual(record["named_pass_rows"], 1)

    def assert_rejects(self, text, returncode=0, **kwargs):
        record, calls = self.run_gate(text, returncode, **kwargs)
        self.assertEqual(record["exit_code"], 1)
        self.assertEqual(record["status"], "failed")
        self.assertIn("error", record)
        return record, calls

    def test_original_and_numeric_progress_formats_pass_exact_case(self):
        for progress in ("", "(1/1)", "( 1/1)"):
            with self.subTest(progress=progress):
                self.assert_passes(output(progress))

    def test_progress_keeps_crlf_and_ansi_handling(self):
        for text in (
            output("(1/1)").replace("\n", "\r\n"),
            output("(1/1)").replace("PASS", "\x1b[32mPASS\x1b[0m"),
        ):
            with self.subTest(text=text):
                self.assert_passes(text)

    def test_malformed_progress_is_not_a_named_pass(self):
        for progress in (
            "(one/1)",
            "(1/one)",
            "(1/-1)",
            "(1/1 extra)",
            "1/1",
            "(1/1/1)",
        ):
            with self.subTest(progress=progress):
                record, _ = self.assert_rejects(output(progress))
                self.assertEqual(record["named_pass_rows"], 0)

    def test_wrong_or_missing_case_is_rejected(self):
        for text in (
            output("(1/1)", case=CASE + "_other"),
            output("(1/1)", case="another_case"),
            "Summary [ 0.1s] 1 tests run: 1 passed, 0 failed\n",
        ):
            with self.subTest(text=text):
                self.assert_rejects(text)

    def test_duplicate_named_rows_are_rejected(self):
        line = output("(1/1)").splitlines()[0]
        record, _ = self.assert_rejects(output("(1/1)") + line + "\n")
        self.assertEqual(record["named_pass_rows"], 2)

    def test_extra_executed_case_is_rejected(self):
        text = output("(1/2)") + "PASS [ 0.1s] (2/2) codex-hepta-agentd other_case\n"
        text += "Summary [ 0.2s] 2 tests run: 2 passed, 0 failed\n"
        self.assert_rejects(text)

    def test_failed_empty_and_compile_only_results_are_rejected(self):
        for text in (
            output("(1/1)", passed=0, failed=1).replace("PASS", "FAIL"),
            output("(1/1)", passed=0),
            "error[E0308]: compile failed\n",
            "",
            output("(1/1)").split("Summary", 1)[0],
        ):
            with self.subTest(text=text):
                self.assert_rejects(text)

    def test_nonzero_or_signal_exit_never_becomes_pass(self):
        for code in (1, 101, -9):
            with self.subTest(code=code):
                self.assert_rejects(output("(1/1)"), code)

    def test_each_source_identity_change_is_rejected(self):
        before = {"commit": SHA, "tree": "b" * 40, "parents": ["c" * 40], "dirty": []}
        for key, value in (
            ("commit", "e" * 40),
            ("tree", "e" * 40),
            ("parents", ["e" * 40]),
            ("dirty", [" M source.rs"]),
        ):
            after = copy.deepcopy(before)
            after[key] = value
            with self.subTest(key=key):
                self.assert_rejects(output("(1/1)"), before=before, after=after)

    def test_unclean_or_wrong_head_refuses_before_native_command(self):
        for before in (
            {"commit": SHA, "dirty": [" M source.rs"]},
            {"commit": "e" * 40, "dirty": []},
        ):
            with self.subTest(before=before):
                _, calls = self.assert_rejects(output("(1/1)"), before=before)
                self.assertEqual(calls, 0)

    def test_invalid_expected_head_refuses_before_native_command(self):
        _, calls = self.assert_rejects(output("(1/1)"), source_sha="not-a-sha")
        self.assertEqual(calls, 0)


if __name__ == "__main__":
    unittest.main()
