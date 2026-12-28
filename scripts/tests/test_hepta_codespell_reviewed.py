"""Scope regressions; run with Codespell 2.4.3 installed in the Python environment."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from scripts import hepta_codespell_reviewed as reviewed


class ReviewedSpellingScopeTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name)
        self.repo = self.directory / "repo"
        self.repo.mkdir()
        self.projection = self.directory / "projection"
        self.manifest = self.directory / "review.json"
        self.bad_word = "".join(map(chr, (116, 101, 104)))
        self.original = f'identifier = "{self.bad_word}"\n'.encode()
        (self.repo / "approved.py").write_bytes(self.original)
        self.record = self.make_record()
        self.save_review()

    def make_record(self):
        raw = (self.repo / "approved.py").read_bytes()
        return {
            "version": 1,
            "reviewed_head": "fixture",
            "baseline": "fixture",
            "entries": [
                {
                    "path": "approved.py",
                    "git_blob": reviewed.git_blob_id(raw),
                    "kind": "text",
                    "reason": "code_api_or_path_identifier",
                    "lines": [
                        {
                            "number": 1,
                            "sha256": hashlib.sha256(
                                self.original.rstrip(b"\n")
                            ).hexdigest(),
                        }
                    ],
                }
            ],
        }

    def save_review(self):
        raw = (json.dumps(self.record, indent=2) + "\n").encode()
        self.manifest.write_bytes(raw)
        self.identity = hashlib.sha256(raw).hexdigest()

    def prepare(self):
        with mock.patch.object(reviewed, "REVIEWED_MANIFEST_SHA256", self.identity):
            return reviewed.project_reviewed(self.repo, self.manifest, self.projection)

    def scan(self, scope):
        # One checker invocation scans both roots, exactly as the official action.
        return subprocess.run(
            [
                sys.executable,
                "-m",
                "codespell_lib",
                "--skip",
                scope["skip"],
                ".",
                str(self.projection),
            ],
            cwd=self.repo,
            text=True,
            capture_output=True,
            check=False,
        )

    def assert_spelling_failure(self, result, path):
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(path, result.stdout)
        self.assertIn(self.bad_word + " ==> ", result.stdout)

    def test_reviewed_line_is_projected_without_modifying_original(self):
        (self.repo / "ordinary.py").write_text("value = 1\n", encoding="utf-8")
        scope = self.prepare()
        self.assertEqual((self.repo / "approved.py").read_bytes(), self.original)
        self.assertEqual((self.projection / "approved.py").read_bytes(), b"\n")
        result = self.scan(scope)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))

    def test_matching_line_in_unreviewed_path_still_fails(self):
        (self.repo / "unreviewed.py").write_bytes(self.original)
        self.assert_spelling_failure(self.scan(self.prepare()), "unreviewed.py:1")

    def test_unlisted_error_in_reviewed_file_still_fails(self):
        # This second line belongs to the bound blob, but has no line exception.
        (self.repo / "approved.py").write_bytes(
            self.original + f"# {self.bad_word}\n".encode()
        )
        self.record = self.make_record()
        self.save_review()
        self.assert_spelling_failure(self.scan(self.prepare()), "approved.py:2")

    def test_ordinary_source_error_still_fails(self):
        (self.repo / "ordinary.py").write_text(
            f"# ordinary source: {self.bad_word}\n", encoding="utf-8"
        )
        self.assert_spelling_failure(self.scan(self.prepare()), "ordinary.py:1")

    def test_source_drift_rejects_before_creating_projection(self):
        (self.repo / "approved.py").write_bytes(self.original + b"value = 1\n")
        with self.assertRaisesRegex(ValueError, "source identity changed"):
            self.prepare()
        self.assertFalse(self.projection.exists())

    def test_added_manifest_entry_is_not_automatically_authorized(self):
        self.record["entries"].append(dict(self.record["entries"][0], path="new.py"))
        self.manifest.write_text(json.dumps(self.record), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "manifest identity changed"):
            self.prepare()
        self.assertFalse(self.projection.exists())

    def test_missing_source_rejects_before_creating_projection(self):
        (self.repo / "approved.py").unlink()
        with self.assertRaises(FileNotFoundError):
            self.prepare()
        self.assertFalse(self.projection.exists())

    def test_original_line_digest_must_match_even_with_reviewed_blob(self):
        self.record["entries"][0]["lines"][0]["sha256"] = "0" * 64
        self.save_review()
        with self.assertRaisesRegex(ValueError, "original line changed"):
            self.prepare()
        self.assertFalse(self.projection.exists())

    def test_binary_fragment_is_only_skipped_at_its_bound_path(self):
        raw = b"PK\x03\x04\xff" + self.bad_word.encode()
        (self.repo / "archive.zip.part001").write_bytes(raw)
        self.record["entries"].append(
            {
                "path": "archive.zip.part001",
                "git_blob": reviewed.git_blob_id(raw),
                "kind": "binary",
                "reason": "binary_zip_parts",
                "lines": [],
            }
        )
        self.save_review()
        scope = self.prepare()
        self.assertEqual(scope["reviewed_binary_files"], 1)
        self.assertIn("./archive.zip.part001", scope["skip"].split(","))
        self.assertFalse((self.projection / "archive.zip.part001").exists())
        result = self.scan(scope)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))


if __name__ == "__main__":
    unittest.main()
