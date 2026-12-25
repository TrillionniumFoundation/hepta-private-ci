"""Check missing-only archive storage without weakening original inspection."""

import contextlib
import io
import importlib.util
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "runtime_codex_storage_inspection",
    ROOT / ".github/scripts/inspect_runtime_codex_archive.py",
)
inspection = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(inspection)

RETAINED = Path("archive/branch-convergence-20261113/retained-16d1/originals")
VALID = ".github/runtime_codex_closure_original.py.gz.b64"
CORRUPT = ".github/runtime_codex_closure.py.gz.b64"
FIXTURES = {path: (ROOT / RETAINED / path).read_bytes() for path in inspection.PAYLOADS}


class RuntimeCodexArchiveStorageTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        for path, data in FIXTURES.items():
            target = self.root / RETAINED / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        self.patch = mock.patch.object(inspection, "ROOT", self.root)
        self.patch.start()
        self.addCleanup(self.patch.stop)

    def result(self, relative=VALID, digest=None):
        return inspection.inspect_payload(
            self.root / relative, digest or inspection.PAYLOADS[relative]
        )

    def original(self, relative=VALID, data=None):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(FIXTURES[relative] if data is None else data)
        return path

    def test_missing_registered_input_reads_original_retained_bytes(self):
        result = self.result()
        self.assertEqual(result["status"], "VALID_PYTHON_SOURCE_ONLY")
        self.assertEqual(result["encoded_sha256"], inspection.PAYLOADS[VALID])
        self.assertFalse(result["source_applied"])
        self.assertFalse(result["source_executed"])

    def test_corrupt_original_retains_exact_hash_and_failure(self):
        result = self.result(CORRUPT)
        self.assertEqual(result["status"], "INVALID_ARCHIVE")
        self.assertEqual(result["encoded_sha256"], inspection.PAYLOADS[CORRUPT])
        self.assertIn("error_type", result)

    def test_present_original_has_priority_over_invalid_carrier(self):
        self.original()
        (self.root / RETAINED / VALID).write_bytes(b"damaged carrier")
        self.assertEqual(self.result()["status"], "VALID_PYTHON_SOURCE_ONLY")

    def test_wrong_original_hash_cannot_fall_back_to_valid_carrier(self):
        self.original(data=b"wrong original")
        result = self.result()
        self.assertEqual(result["status"], "INVALID_ARCHIVE")
        self.assertEqual(result["error"], "encoded historical payload hash differs")

    def test_original_symlink_cannot_fall_back(self):
        path = self.root / VALID
        path.parent.mkdir(parents=True)
        path.symlink_to(self.root / RETAINED / VALID)
        self.assertEqual(
            self.result()["error"], "payload is not a regular non-symlink file"
        )

    def test_dangling_original_symlink_cannot_fall_back(self):
        path = self.root / VALID
        path.parent.mkdir(parents=True)
        path.symlink_to(self.root / "absent")
        self.assertEqual(
            self.result()["error"], "payload is not a regular non-symlink file"
        )

    def test_original_directory_cannot_fall_back(self):
        (self.root / VALID).mkdir(parents=True)
        self.assertEqual(
            self.result()["error"], "payload is not a regular non-symlink file"
        )

    def test_original_symlink_parent_cannot_fall_back(self):
        other = self.root / "other"
        other.mkdir()
        (self.root / ".github").symlink_to(other, target_is_directory=True)
        self.assertEqual(self.result()["error"], "payload ancestor is a symlink")

    def test_retained_symlink_is_rejected(self):
        retained = self.root / RETAINED / VALID
        data = self.root / "bytes"
        data.write_bytes(retained.read_bytes())
        retained.unlink()
        retained.symlink_to(data)
        self.assertEqual(
            self.result()["error"], "payload is not a regular non-symlink file"
        )

    def test_retained_symlink_parent_is_rejected(self):
        parent = self.root / RETAINED / ".github"
        other = self.root / "other"
        shutil.move(parent, other)
        parent.symlink_to(other, target_is_directory=True)
        self.assertEqual(
            self.result()["error"], "retained payload ancestor is a symlink"
        )

    def test_wrong_retained_hash_is_rejected(self):
        (self.root / RETAINED / VALID).write_bytes(b"wrong carrier")
        self.assertEqual(
            self.result()["error"], "encoded historical payload hash differs"
        )

    def test_wrong_expected_digest_never_enables_retained_resolution(self):
        self.assertEqual(
            self.result(digest="0" * 64)["error"],
            "payload is not a regular non-symlink file",
        )

    def test_unregistered_path_never_enables_retained_resolution(self):
        relative = "different/" + Path(VALID).name
        carrier = self.root / RETAINED / relative
        carrier.parent.mkdir(parents=True)
        carrier.write_bytes(FIXTURES[VALID])
        result = inspection.inspect_payload(
            self.root / relative, inspection.PAYLOADS[VALID]
        )
        self.assertEqual(result["error"], "payload is not a regular non-symlink file")

    def test_cli_keeps_original_fail_exit_and_exclusive_report(self):
        report = self.root / "report.json"
        with (
            mock.patch.object(sys, "argv", ["inspect", "--report", str(report)]),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(inspection.main(), 1)
        value = json.loads(report.read_text())
        self.assertEqual(value["status"], "FAIL_ARCHIVE_INTEGRITY")
        self.assertFalse(value["qualification"])
        self.assertFalse(value["source_executed"])
        self.assertFalse(value["source_applied"])
        self.assertEqual(len(value["payloads"]), 2)
        self.assertEqual(value["payloads"][0]["status"], "INVALID_ARCHIVE")
        self.assertEqual(value["payloads"][1]["status"], "VALID_PYTHON_SOURCE_ONLY")
        before = report.read_bytes()
        with (
            mock.patch.object(sys, "argv", ["inspect", "--report", str(report)]),
            self.assertRaises(FileExistsError),
        ):
            inspection.main()
        self.assertEqual(report.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
