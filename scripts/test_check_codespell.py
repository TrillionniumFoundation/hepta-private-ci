"""Exercise the source review boundary with real scans and scanner failures."""

from contextlib import redirect_stderr, redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import check_codespell as gate


WORD = bytes.fromhex("746568").decode()
OTHER = bytes.fromhex("616472657373").decode()


class ReviewGateTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        (self.root / ".github").mkdir()
        (self.root / ".codespellrc").write_text("[codespell]\ncheck-hidden = true\n")
        (self.root / ".codespellignore").write_text("")
        self.source = self.root / "sample.txt"
        self.source.write_text(f"{WORD} {WORD}\n")
        self.data = {
            "schema": 2,
            "codespell_version": "2.4.3",
            "source_tree": "1" * 40,
            "config": {
                name: self.digest(self.root / name)
                for name in (".codespellrc", ".codespellignore")
            },
            "files": [
                {
                    "path": "sample.txt",
                    "sha256": self.digest(self.source),
                    "encoding": "utf-8",
                    "reason": "Exact original wording in an immutable test record.",
                    "findings": [
                        {"line": 1, "token_hex": WORD.encode().hex(), "count": 2}
                    ],
                }
            ],
        }
        self.save()

    @staticmethod
    def digest(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()

    def save(self):
        (self.root / gate.LEDGER).write_text(json.dumps(self.data))

    def rebind(self):
        self.data["files"][0]["sha256"] = self.digest(self.source)
        self.save()

    def run_gate(self):
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            return gate.audit(self.root)

    def result(self, count=2, code=65, stderr=None, stdout=None):
        diagnostic = f"./sample.txt:1: {WORD} ==> the\n"
        return subprocess.CompletedProcess(
            [],
            code,
            diagnostic * count if stdout is None else stdout,
            f"{count}\n" if stderr is None else stderr,
        )

    def test_exact_review_runs_the_real_complete_scanner(self):
        before = self.source.read_bytes()
        self.assertEqual(self.run_gate(), 0)
        self.assertEqual(self.source.read_bytes(), before)

    def test_new_file_outside_the_ledger_is_not_hidden(self):
        (self.root / "unreviewed.md").write_text(OTHER)
        with self.assertRaisesRegex(gate.GateError, "Unreviewed occurrences: 1"):
            self.run_gate()

    def test_new_token_in_the_same_bound_source_is_not_hidden(self):
        self.source.write_text(f"{WORD} {WORD} {OTHER}\n")
        self.rebind()
        with self.assertRaisesRegex(gate.GateError, "Unreviewed occurrences: 1"):
            self.run_gate()

    def test_source_drift_fails_even_without_a_new_spelling_finding(self):
        self.source.write_text(f"{WORD} {WORD} today\n")
        with self.assertRaisesRegex(gate.GateError, "Reviewed source changed"):
            self.run_gate()

    def test_more_occurrences_fail_after_an_explicit_hash_update(self):
        self.source.write_text(f"{WORD} {WORD} {WORD}\n")
        self.rebind()
        with self.assertRaisesRegex(gate.GateError, "Unreviewed occurrences: 1"):
            self.run_gate()

    def test_fewer_occurrences_make_the_record_stale(self):
        self.source.write_text(f"{WORD}\n")
        self.rebind()
        with self.assertRaisesRegex(gate.GateError, "stale occurrences: 1"):
            self.run_gate()

    def test_line_change_does_not_reuse_an_old_occurrence(self):
        self.source.write_text(f"today\n{WORD} {WORD}\n")
        self.rebind()
        with self.assertRaisesRegex(gate.GateError, "stale occurrences: 2"):
            self.run_gate()

    def test_unused_record_fails_when_the_source_is_corrected(self):
        self.source.write_text("the the\n")
        self.rebind()
        with self.assertRaisesRegex(gate.GateError, "stale occurrences: 2"):
            self.run_gate()

    def test_correcting_editable_prose_needs_no_review_exception(self):
        self.data["files"] = []
        self.save()
        with self.assertRaisesRegex(gate.GateError, "Unreviewed occurrences: 2"):
            self.run_gate()
        self.source.write_text("the the\n")
        self.assertEqual(self.run_gate(), 0)

    def test_missing_source_fails(self):
        self.source.unlink()
        with self.assertRaisesRegex(gate.GateError, "Missing"):
            self.run_gate()

    def test_config_drift_cannot_add_a_global_word_exception(self):
        (self.root / ".codespellignore").write_text(WORD)
        with self.assertRaisesRegex(gate.GateError, "Reviewed source changed"):
            self.run_gate()

    def test_real_encoding_fallback_is_bound_to_its_source(self):
        self.source.write_bytes(WORD.encode() + b" \xff\n")
        self.data["files"][0]["encoding"] = "iso-8859-1"
        self.data["files"][0]["findings"][0]["count"] = 1
        self.rebind()
        self.assertEqual(self.run_gate(), 0)
        self.data["files"][0]["encoding"] = "utf-8"
        self.save()
        with self.assertRaisesRegex(gate.GateError, "Encoding warnings"):
            self.run_gate()

    def warning_only_source(self):
        self.source.write_bytes(b"hello \xff\n")
        self.data["files"][0]["encoding"] = "iso-8859-1"
        self.data["files"][0]["findings"] = []
        self.rebind()

    def test_warning_only_source_runs_the_real_complete_scanner(self):
        self.warning_only_source()
        before = self.source.read_bytes()
        self.assertEqual(self.run_gate(), 0)
        self.assertEqual(self.source.read_bytes(), before)

    def test_warning_only_source_does_not_allow_new_spelling_findings(self):
        self.warning_only_source()
        self.source.write_bytes(WORD.encode() + b" \xff\n")
        self.rebind()
        with self.assertRaisesRegex(gate.GateError, "Unreviewed occurrences: 1"):
            self.run_gate()

    def test_empty_findings_for_plain_utf8_source_are_rejected(self):
        self.source.write_text("hello\n")
        self.data["files"][0]["findings"] = []
        self.rebind()
        with self.assertRaisesRegex(gate.GateError, "Empty findings require"):
            self.run_gate()

    def test_warning_only_source_drift_is_rejected(self):
        self.warning_only_source()
        self.source.write_bytes(b"hello \xfe\n")
        with self.assertRaisesRegex(gate.GateError, "Reviewed source changed"):
            self.run_gate()

    def test_warning_only_record_is_stale_after_the_warning_disappears(self):
        self.warning_only_source()
        self.source.write_text("hello\n")
        self.rebind()
        with self.assertRaisesRegex(gate.GateError, "Encoding warnings"):
            self.run_gate()

    def test_warning_pairs_must_be_complete_adjacent_and_exact(self):
        self.warning_only_source()
        decode = 'WARNING: Cannot decode file using encoding "utf-8": ./sample.txt\n'
        retry = gate.NEXT_ENCODING + "\n"
        cases = {
            "missing": "0\n",
            "duplicate": (decode + retry) * 2 + "0\n",
            "reversed": retry + decode + "0\n",
            "interleaved": decode + decode + retry + retry + "0\n",
            "partial": decode + "0\n",
            "unknown-source": decode.replace("sample.txt", "other.txt") + retry + "0\n",
            "wrong-encoding": decode + retry.replace("iso-8859-1", "cp1252") + "0\n",
        }
        for label, stderr in cases.items():
            with (
                self.subTest(label=label),
                patch.object(
                    gate.subprocess,
                    "run",
                    return_value=self.result(count=0, code=0, stdout="", stderr=stderr),
                ),
            ):
                with self.assertRaises(gate.GateError):
                    self.run_gate()

    def test_multiple_fallbacks_have_no_directory_order_assumption(self):
        self.warning_only_source()
        other = self.root / "other.txt"
        other.write_bytes(b"hello \xfe\n")
        entry = dict(self.data["files"][0], path="other.txt", sha256=self.digest(other))
        self.data["files"].append(entry)
        self.save()
        self.assertEqual(self.run_gate(), 0)
        pairs = [
            f'WARNING: Cannot decode file using encoding "utf-8": ./{path}\n'
            + gate.NEXT_ENCODING
            + "\n"
            for path in ("sample.txt", "other.txt")
        ]
        for ordered in (pairs, list(reversed(pairs))):
            result = self.result(
                count=0, code=0, stdout="", stderr="".join(ordered) + "0\n"
            )
            with patch.object(gate.subprocess, "run", return_value=result):
                self.assertEqual(self.run_gate(), 0)

    def test_other_scanner_exit_codes_remain_failures(self):
        for code in (1, 2, 64, 78, -9):
            with (
                self.subTest(code=code),
                patch.object(
                    gate.subprocess, "run", return_value=self.result(code=code)
                ),
            ):
                with self.assertRaisesRegex(gate.GateError, "Scanner failed"):
                    self.run_gate()

    def test_unknown_stdout_cannot_be_discarded(self):
        result = self.result()
        result.stdout += "unexpected runner output\n"
        with patch.object(gate.subprocess, "run", return_value=result):
            with self.assertRaisesRegex(gate.GateError, "Unexpected scanner output"):
                self.run_gate()

    def test_permission_and_other_stderr_errors_are_not_waived(self):
        for message in ("WARNING: Permission denied: file", "ERROR: scan stopped"):
            with (
                self.subTest(message=message),
                patch.object(
                    gate.subprocess,
                    "run",
                    return_value=self.result(stderr=message + "\n2\n"),
                ),
            ):
                with self.assertRaisesRegex(gate.GateError, "Unexpected scanner"):
                    self.run_gate()

    def test_counts_and_exit_status_must_agree_with_actual_records(self):
        cases = [self.result(stderr="1\n"), self.result(code=0), self.result(stderr="")]
        for result in cases:
            with (
                self.subTest(result=result),
                patch.object(gate.subprocess, "run", return_value=result),
            ):
                with self.assertRaises(gate.GateError):
                    self.run_gate()

    def test_an_unknown_or_incomplete_encoding_warning_fails(self):
        messages = [
            'WARNING: Cannot decode file using encoding "utf-8": ./other.txt\n'
            + gate.NEXT_ENCODING
            + "\n2\n",
            'WARNING: Cannot decode file using encoding "utf-8": ./sample.txt\n2\n',
        ]
        for stderr in messages:
            with (
                self.subTest(stderr=stderr),
                patch.object(
                    gate.subprocess, "run", return_value=self.result(stderr=stderr)
                ),
            ):
                with self.assertRaises(gate.GateError):
                    self.run_gate()

    def test_source_changes_during_the_scan_fail(self):
        def changed(*args, **kwargs):
            self.source.write_text("changed during scan")
            return self.result()

        with patch.object(gate.subprocess, "run", side_effect=changed):
            with self.assertRaisesRegex(gate.GateError, "Reviewed source changed"):
                self.run_gate()

    def test_ledger_changes_during_the_scan_fail(self):
        def changed(*args, **kwargs):
            (self.root / gate.LEDGER).write_text("{}")
            return self.result()

        with patch.object(gate.subprocess, "run", side_effect=changed):
            with self.assertRaisesRegex(gate.GateError, "ledger changed"):
                self.run_gate()

    def test_scanner_start_and_timeout_errors_are_not_success(self):
        for error in (OSError("could not start"), subprocess.TimeoutExpired("scan", 1)):
            with (
                self.subTest(error=error),
                patch.object(gate.subprocess, "run", side_effect=error),
            ):
                with self.assertRaises(type(error)):
                    self.run_gate()

    def test_missing_duplicate_and_invalid_review_entries_fail(self):
        for mutate in (
            lambda: self.data["files"].append(self.data["files"][0]),
            lambda: self.data["files"][0]["findings"].append(
                self.data["files"][0]["findings"][0]
            ),
            lambda: self.data["files"][0].update(path="../sample.txt"),
            lambda: self.data["files"][0].update(path="C:/sample.txt"),
            lambda: self.data.update(schema=True),
            lambda: self.data["files"][0]["findings"][0].update(count=True),
        ):
            original = json.loads(json.dumps(self.data))
            mutate()
            self.save()
            with self.assertRaises(gate.GateError):
                self.run_gate()
            self.data = original
            self.save()

    def test_linked_source_is_not_an_exact_repository_file(self):
        original = self.root / "original.txt"
        self.source.rename(original)
        try:
            self.source.symlink_to(original)
        except OSError as error:
            self.skipTest(str(error))
        with self.assertRaisesRegex(gate.GateError, "linked review source"):
            self.run_gate()

    def test_scanner_version_mismatch_fails(self):
        with patch.object(gate, "version", return_value="0.0.0"):
            with self.assertRaisesRegex(gate.GateError, "Install codespell"):
                self.run_gate()


if __name__ == "__main__":
    unittest.main()
