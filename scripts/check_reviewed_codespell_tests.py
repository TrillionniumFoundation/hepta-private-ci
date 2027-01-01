"""Behavioral controls for the real checker and the reviewed source boundary."""

from collections import Counter
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import check_reviewed_codespell as check


WORD = "".join(map(chr, (116, 101, 104)))
OTHER_WORD = "".join(map(chr, (114, 101, 99, 105, 101, 118, 101)))


class ReviewedSpellingTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="hepta-spelling-controls-")
        self.base = Path(self.temporary.name).resolve()
        self.root = self.base / "source"
        self.root.mkdir()
        self.original = self.root / "original.txt"
        self.original.write_text(WORD + "\n", encoding="utf-8")
        (self.root / ".codespellrc").write_text(
            "[codespell]\ncheck-hidden = true\nskip = .git*\n", encoding="utf-8"
        )
        (self.root / ".codespellignore").write_bytes(b"")
        self.entry = {
            "path": "original.txt",
            "bytes": self.original.stat().st_size,
            "git_blob_sha1": check.git_blob(self.original.read_bytes()),
            "reason": "Retain the exact historical input for this control.",
            "findings": [
                {
                    "line": 1,
                    "word_codepoints": list(map(ord, WORD)),
                    "suggestion_codepoints": list(map(ord, "the")),
                    "count": 1,
                }
            ],
        }
        self.document = {
            "schema": check.SCHEMA,
            "checker_version": check.VERSION,
            "reviewed_source_commit": "a" * 40,
            "files": [self.entry],
        }
        self.manifest = self.root / ".codespell-reviewed.json"
        self.save_manifest()

    def tearDown(self):
        self.temporary.cleanup()

    def save_manifest(self):
        self.manifest.write_text(json.dumps(self.document), encoding="utf-8")

    def invoke(self):
        logs = self.base / "logs"
        completed = subprocess.run(
            [
                sys.executable,
                str(Path(check.__file__).resolve()),
                "--repo",
                str(self.root),
                "--log-dir",
                str(logs),
            ],
            capture_output=True,
            timeout=60,
        )
        report = json.loads((logs / "result.json").read_text(encoding="utf-8"))
        return completed, report, logs

    def test_original_exit_and_bytes_remain_in_evidence(self):
        before = self.original.read_bytes()
        process, result, logs = self.invoke()
        self.assertEqual(process.returncode, 0, process.stderr)
        self.assertEqual(result["raw_checker_exit"], 65)
        self.assertEqual(result["reviewed_findings"], 1)
        self.assertIn(WORD.encode(), (logs / "checker.stdout").read_bytes())
        self.assertEqual(self.original.read_bytes(), before)

    def test_same_word_in_another_file_remains_an_error(self):
        (self.root / "new.txt").write_text(WORD + "\n", encoding="utf-8")
        process, result, _ = self.invoke()
        self.assertEqual(process.returncode, 65)
        self.assertEqual(result["unexpected"][0][0], "new.txt")

    def test_repository_module_cannot_replace_installed_checker(self):
        (self.root / "codespell_lib.py").write_text(
            'raise RuntimeError("repository module was imported")\n',
            encoding="utf-8",
        )
        process, result, _ = self.invoke()
        self.assertEqual(process.returncode, 0, process.stderr)
        self.assertEqual(result["raw_checker_exit"], 65)
        self.assertIn("-I", result["command"])

    def test_new_word_remains_an_error(self):
        (self.root / "new.txt").write_text(OTHER_WORD + "\n", encoding="utf-8")
        process, result, _ = self.invoke()
        self.assertEqual(process.returncode, 65)
        self.assertEqual(result["unexpected"][0][2], OTHER_WORD)

    def test_extra_occurrence_cannot_use_the_same_position_twice(self):
        self.original.write_text(WORD + " " + WORD + "\n", encoding="utf-8")
        self.entry["bytes"] = self.original.stat().st_size
        self.entry["git_blob_sha1"] = check.git_blob(self.original.read_bytes())
        self.save_manifest()
        process, result, _ = self.invoke()
        self.assertEqual(process.returncode, 65)
        self.assertEqual(result["unexpected"][0][-1], 1)

    def test_line_drift_requires_review(self):
        self.original.write_text("\n" + WORD + "\n", encoding="utf-8")
        self.entry["bytes"] = self.original.stat().st_size
        self.entry["git_blob_sha1"] = check.git_blob(self.original.read_bytes())
        self.save_manifest()
        process, result, _ = self.invoke()
        self.assertEqual(process.returncode, 65)
        self.assertEqual(result["unexpected"][0][1], 2)
        self.assertEqual(result["missing"][0][1], 1)

    def test_changed_source_cannot_silently_refresh_its_identity(self):
        self.original.write_text("the\n", encoding="utf-8")
        process, result, _ = self.invoke()
        self.assertEqual(process.returncode, 2)
        self.assertIn("source bytes changed", result["error"])

    def test_missing_source_is_rejected(self):
        self.original.unlink()
        process, result, _ = self.invoke()
        self.assertEqual(process.returncode, 2)
        self.assertFalse(result["accepted"])

    def test_linked_source_is_rejected(self):
        target = self.base / "outside.txt"
        self.original.rename(target)
        self.original.symlink_to(target)
        process, result, _ = self.invoke()
        self.assertEqual(process.returncode, 2)
        self.assertIn("symbolic link", result["error"])

    def test_duplicate_manifest_key_is_rejected(self):
        self.manifest.write_text('{"schema":"one","schema":"two"}', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "duplicate JSON key"):
            check.load_reviews(self.root, self.manifest)

    def test_checker_failure_without_findings_is_not_success(self):
        with self.assertRaisesRegex(ValueError, "checker failed"):
            check.assess(2, b"", b"", Counter())

    def test_unknown_output_is_not_swallowed(self):
        with self.assertRaisesRegex(ValueError, "unrecognized checker output"):
            check.assess(65, b"unexpected checker failure\n", b"", Counter())

    def test_encoding_fallback_is_preserved_but_must_be_complete(self):
        first = b'WARNING: Cannot decode file using encoding "utf-8": ./figure.pdf\n'
        raw = first + check.NEXT_ENCODING.encode("ascii") + b"\n"
        findings, diagnostics = check.parse_output(b"", raw)
        self.assertEqual(findings, Counter())
        self.assertEqual(len(diagnostics), 2)
        with self.assertRaises(ValueError):
            check.parse_output(b"", first)

    def test_success_exit_cannot_hide_reported_findings(self):
        raw = ("./original.txt:1: " + WORD + " ==> the\n").encode("utf-8")
        with self.assertRaisesRegex(ValueError, "exit and findings disagree"):
            check.assess(0, raw, b"", Counter())

    def test_duplicate_reviewed_location_is_rejected(self):
        self.entry["findings"] *= 2
        self.save_manifest()
        with self.assertRaisesRegex(ValueError, "duplicate reviewed finding"):
            check.load_reviews(self.root, self.manifest)


if __name__ == "__main__":
    unittest.main()
