"""Regression cases for reviewed findings; the pinned CLI is also exercised."""

from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from scripts import hepta_codespell_guard as guard


WORD = chr(110) + chr(100)
SUGGESTION = "and, 2" + WORD
ROW = f"./notes.txt:1: {WORD} ==> {SUGGESTION}\n"
NATIVE = (ROW + ROW).encode()


class ReviewedSpellingTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.parent = Path(self.temporary.name)
        self.root = self.parent / "repository"
        self.root.mkdir()
        (self.root / ".github").mkdir()
        (self.root / ".codespellrc").write_text(
            "[codespell]\ncheck-hidden = true\n", encoding="utf-8"
        )
        (self.root / ".codespellignore").write_bytes(b"")
        (self.root / "notes.txt").write_text(WORD + " " + WORD + "\n", encoding="utf-8")
        self.manifest = {
            "schema": guard.SCHEMA,
            "tool_version": "2.4.3",
            "absent_configs": ["pyproject.toml", "setup.cfg"],
            "config_pins": {
                name: self.pin(name) for name in (".codespellrc", ".codespellignore")
            },
            "diagnostic_count": 2,
            "files": [
                {
                    "path": "notes.txt",
                    **self.pin("notes.txt"),
                    "diagnostics": [[1, WORD, SUGGESTION, 2]],
                }
            ],
        }
        self.save_manifest()
        self.expected = Counter({("notes.txt", 1, WORD, SUGGESTION): 2})

    def pin(self, name):
        raw = (self.root / name).read_bytes()
        return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

    def save_manifest(self):
        # Escape letters in JSON string values so the test manifest adds no
        # findings of its own to the official scan.
        raw = json.dumps(self.manifest, ensure_ascii=True)
        raw = "".join(f"\\u{ord(c):04x}" if c.isalpha() else c for c in raw)
        (self.root / guard.MANIFEST).write_text(raw, encoding="utf-8")

    def fake_command(
        self,
        *,
        stdout=NATIVE,
        stderr=b"2\n",
        returncode=65,
        change=None,
        error=None,
        version=b"2.4.3\n",
    ):
        def invoke(argv, **options):
            if argv[-1] == "--version":
                options["stdout"].write(version)
                return subprocess.CompletedProcess(argv, 0)
            self.assertEqual(
                argv[1:4], ["--disable-colors", "--quiet-level=34", "--count"]
            )
            self.assertEqual(options["stdin"], subprocess.DEVNULL)
            self.assertEqual(options["timeout"], 900)
            options["stdout"].write(stdout)
            options["stderr"].write(stderr)
            if change:
                change()
            if error:
                raise error
            return subprocess.CompletedProcess(argv, returncode)

        return invoke

    def mocked_run(self, **changes):
        with mock.patch.object(
            guard.subprocess, "run", side_effect=self.fake_command(**changes)
        ) as native:
            result = guard.run(self.root, self.parent / "audit", "fixed-tool")
        self.assertEqual(
            json.loads((self.parent / "audit/result.json").read_text()), result
        )
        return result, native

    def real_run(self):
        executable = Path(sys.executable).with_name("codespell")
        self.assertTrue(executable.is_file(), "install exactly codespell==2.4.3")
        return guard.run(self.root, self.parent / "audit", str(executable))

    def test_official_cli_retains_two_reviewed_occurrences(self):
        before = (self.root / "notes.txt").read_bytes()
        result = self.real_run()
        self.assertTrue(result["complete"], result)
        self.assertEqual(result["native_scan"]["returncode"], 65)
        self.assertEqual(result["findings"]["diagnostic_count"], 2)
        self.assertEqual(result["findings"]["reviewed_key_count"], 1)
        self.assertEqual(result["input_checks"], ["before", "after"])
        self.assertEqual((self.parent / "audit/scan.stdout").read_bytes(), NATIVE)
        self.assertEqual((self.root / "notes.txt").read_bytes(), before)

    def test_official_cli_same_line_in_another_path_is_rejected(self):
        (self.root / "other.txt").write_bytes((self.root / "notes.txt").read_bytes())
        result = self.real_run()
        self.assertFalse(result["complete"])
        self.assertEqual(result["error"]["message"], "unreviewed findings: 2")
        self.assertIn(
            b"./other.txt:1:", (self.parent / "audit/scan.stdout").read_bytes()
        )

    def test_official_cli_new_word_is_rejected(self):
        (self.root / "other.txt").write_text(
            "".join(chr(c) for c in (116, 101, 104)) + "\n", encoding="utf-8"
        )
        result = self.real_run()
        self.assertFalse(result["complete"])
        self.assertEqual(result["error"]["message"], "unreviewed findings: 1")
        self.assertEqual(result["findings"] if "findings" in result else None, None)

    def test_changed_bytes_reject_before_any_command(self):
        with (self.root / "notes.txt").open("ab") as stream:
            stream.write(b"new text\n")
        result, native = self.mocked_run()
        self.assertFalse(result["complete"])
        native.assert_not_called()
        self.assertEqual(result["input_checks"], [])

    def test_changed_bytes_after_native_return_reject(self):
        result, native = self.mocked_run(
            change=lambda: (self.root / "notes.txt").write_bytes(b"replacement\n")
        )
        self.assertFalse(result["complete"])
        self.assertEqual(native.call_count, 2)
        self.assertEqual(result["input_checks"], ["before"])
        self.assertIn("reviewed bytes changed", result["error"]["message"])

    def test_manifest_changed_during_scan_reject(self):
        result, _ = self.mocked_run(
            change=lambda: (self.root / guard.MANIFEST).write_bytes(b"{}\n")
        )
        self.assertFalse(result["complete"])
        self.assertEqual(result["error"]["message"], "review manifest changed")

    def test_unknown_format_rejects(self):
        result, _ = self.mocked_run(stdout=b"unexpected tool message\n")
        self.assertFalse(result["complete"])
        self.assertEqual(
            result["error"]["message"], "unrecognized native diagnostic format"
        )

    def test_tool_failure_cannot_be_converted_to_success(self):
        result, _ = self.mocked_run(returncode=1)
        self.assertFalse(result["complete"])
        self.assertEqual(result["native_scan"]["returncode"], 1)
        self.assertEqual((self.parent / "audit/scan.stdout").read_bytes(), NATIVE)

    def test_timeout_keeps_raw_partial_and_no_complete_result(self):
        result, _ = self.mocked_run(
            stdout=ROW.encode(),
            stderr=b"",
            error=subprocess.TimeoutExpired(["fixed-tool"], 900),
        )
        self.assertFalse(result["complete"])
        self.assertEqual(result["error"]["type"], "TimeoutExpired")
        self.assertIsNone(result["native_scan"]["returncode"])
        self.assertFalse(result["native_scan"]["completed"])
        self.assertEqual((self.parent / "audit/scan.stdout").read_bytes(), ROW.encode())

    def test_version_mismatch_stops_before_scan(self):
        result, native = self.mocked_run(version=b"2.4.2\n")
        self.assertFalse(result["complete"])
        self.assertEqual(native.call_count, 1)
        self.assertFalse((self.parent / "audit/scan.stdout").exists())

    def test_missing_duplicate_count_rejects(self):
        with self.assertRaisesRegex(guard.Rejected, "reviewed findings missing"):
            guard.parse_output(self.root, ROW.encode(), b"1\n", 65, self.expected)

    def test_extra_duplicate_count_rejects(self):
        with self.assertRaisesRegex(guard.Rejected, "unreviewed findings"):
            guard.parse_output(
                self.root, NATIVE + ROW.encode(), b"3\n", 65, self.expected
            )

    def test_count_and_exit_must_agree(self):
        for stderr, rc in ((b"3\n", 65), (b"2\n", 0), (b"", 65)):
            with self.subTest(stderr=stderr, rc=rc), self.assertRaises(guard.Rejected):
                guard.parse_output(self.root, NATIVE, stderr, rc, self.expected)

    def test_encoding_fallback_is_exactly_recognized_and_retained(self):
        (self.root / "legacy.bin").write_bytes(b"\xff")
        self.manifest["encoding_warnings"] = [
            {"path": "legacy.bin", **self.pin("legacy.bin"), "count": 1}
        ]
        self.save_manifest()
        stderr = (
            guard.ENCODING_PREFIX + "legacy.bin\n" + guard.ENCODING_NEXT + "\n2\n"
        ).encode()
        result, _ = self.mocked_run(stderr=stderr)
        self.assertTrue(result["complete"])
        self.assertEqual(result["findings"]["encoding_fallbacks"], ["legacy.bin"])
        self.assertEqual((self.parent / "audit/scan.stderr").read_bytes(), stderr)

    def test_unknown_warning_or_partial_encoding_pair_reject(self):
        for stderr in (
            b"WARNING: Permission denied: ./notes.txt\n2\n",
            (guard.ENCODING_PREFIX + "notes.txt\n2\n").encode(),
        ):
            with self.subTest(stderr=stderr), self.assertRaises(guard.Rejected):
                guard.parse_output(self.root, NATIVE, stderr, 65, self.expected)

    def test_new_automatic_configuration_requires_review(self):
        (self.root / "setup.cfg").write_text("[codespell]\n", encoding="utf-8")
        result, native = self.mocked_run()
        self.assertFalse(result["complete"])
        native.assert_not_called()
        self.assertIn("new automatic configuration", result["error"]["message"])

    def test_invalid_manifest_multiplicity_rejects(self):
        self.manifest["diagnostic_count"] = 3
        self.save_manifest()
        result, native = self.mocked_run()
        self.assertFalse(result["complete"])
        native.assert_not_called()

    def test_symlink_and_output_limit_reject(self):
        outside = self.parent / "outside.txt"
        outside.write_bytes((self.root / "notes.txt").read_bytes())
        (self.root / "notes.txt").unlink()
        (self.root / "notes.txt").symlink_to(outside)
        with self.assertRaisesRegex(guard.Rejected, "symlink"):
            guard.regular_path(self.root, "notes.txt")
        with mock.patch.object(guard, "MAX_STDOUT_BYTES", 1):
            with self.assertRaisesRegex(guard.Rejected, "parser limit"):
                guard.parse_output(self.root, NATIVE, b"2\n", 65, self.expected)

    def test_unlisted_encoding_fallback_is_rejected(self):
        (self.root / "legacy.bin").write_bytes(b"\xff")
        stderr = (
            guard.ENCODING_PREFIX + "legacy.bin\n" + guard.ENCODING_NEXT + "\n2\n"
        ).encode()
        result, _ = self.mocked_run(stderr=stderr)
        self.assertFalse(result["complete"])
        self.assertEqual(
            result["error"]["message"], "encoding fallback scope or count differs"
        )

    def test_encoding_warning_multiplicity_cannot_change(self):
        (self.root / "legacy.bin").write_bytes(b"\xff")
        warning = guard.ENCODING_PREFIX + "legacy.bin\n" + guard.ENCODING_NEXT + "\n"
        for count in (0, 2):
            with (
                self.subTest(count=count),
                self.assertRaisesRegex(
                    guard.Rejected, "encoding fallback scope or count differs"
                ),
            ):
                guard.parse_output(
                    self.root,
                    NATIVE,
                    (warning * count + "2\n").encode(),
                    65,
                    self.expected,
                    Counter({"legacy.bin": 1}),
                )

    def test_encoding_warning_bytes_are_checked_before_native_command(self):
        (self.root / "legacy.bin").write_bytes(b"\xff")
        self.manifest["encoding_warnings"] = [
            {"path": "legacy.bin", **self.pin("legacy.bin"), "count": 1}
        ]
        self.save_manifest()
        (self.root / "legacy.bin").write_bytes(b"\xfe")
        result, native = self.mocked_run()
        self.assertFalse(result["complete"])
        native.assert_not_called()
        self.assertEqual(result["input_checks"], [])

    def test_duplicate_encoding_warning_pin_is_rejected(self):
        (self.root / "legacy.bin").write_bytes(b"\xff")
        warning = {"path": "legacy.bin", **self.pin("legacy.bin"), "count": 1}
        self.manifest["encoding_warnings"] = [warning, dict(warning)]
        self.save_manifest()
        result, native = self.mocked_run()
        self.assertFalse(result["complete"])
        native.assert_not_called()


if __name__ == "__main__":
    unittest.main()
