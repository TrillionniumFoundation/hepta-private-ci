"""Synthetic custody-path regressions; no model, download, or Rust execution."""

import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import native_ci_support


class NativeArchiveLocationTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.repo = Path(self.directory.name)
        self.package = self.repo / "scripts/memory_cell_native"
        self.fixtures = self.package / "fixtures"
        self.fixtures.mkdir(parents=True)
        self.original = self.fixtures / "source-inputs.tar.gz"
        self.retained = (
            self.repo
            / "qualification/main-consolidation/memory-native-preparation-503d2860"
            / "original-tree/scripts/memory_cell_native/fixtures/source-inputs.tar.gz"
        )
        self.retained.parent.mkdir(parents=True)
        self.data = b"synthetic retained source fixture"
        self.retained.write_bytes(self.data)
        self.manifest = {
            "archive": "source-inputs.tar.gz",
            "archive_bytes": len(self.data),
            "archive_sha256": hashlib.sha256(self.data).hexdigest(),
        }
        self.write_manifest(self.fixtures)
        patcher = mock.patch.object(
            native_ci_support, "__file__", str(self.package / "native_ci_support.py")
        )
        patcher.start()
        self.addCleanup(patcher.stop)

    def write_manifest(self, root):
        (root / "source-inputs.json").write_text(json.dumps(self.manifest))

    def tearDown(self):
        self.assertNotIn("torch", sys.modules)

    def test_exact_existing_custody_retains_original_pin(self):
        manifest, archive = native_ci_support.validate_inputs(self.fixtures)
        self.assertEqual(manifest, self.manifest)
        self.assertEqual(archive, self.retained)
        self.assertEqual(archive.read_bytes(), self.data)
        self.assertFalse(self.original.exists())

    def test_present_corrupt_original_is_never_replaced(self):
        self.original.write_bytes(b"wrong")
        with self.assertRaisesRegex(ValueError, "archive differs"):
            native_ci_support.validate_inputs(self.fixtures)
        self.assertEqual(self.retained.read_bytes(), self.data)

    def test_corrupt_custody_archive_keeps_the_original_rejection(self):
        self.retained.write_bytes(b"wrong")
        with self.assertRaisesRegex(ValueError, "archive differs"):
            native_ci_support.validate_inputs(self.fixtures)

    def test_unrelated_fixture_directory_does_not_select_custody(self):
        other = self.repo / "other"
        other.mkdir()
        self.write_manifest(other)
        with self.assertRaises(FileNotFoundError):
            native_ci_support.validate_inputs(other)

    def test_dangling_original_link_does_not_select_custody(self):
        self.original.symlink_to(self.repo / "missing")
        with self.assertRaises(FileNotFoundError):
            native_ci_support.validate_inputs(self.fixtures)

    def test_different_manifest_archive_name_does_not_select_custody(self):
        self.manifest["archive"] = "different.tar.gz"
        self.write_manifest(self.fixtures)
        with self.assertRaises(FileNotFoundError):
            native_ci_support.validate_inputs(self.fixtures)

    def test_both_paths_absent_remains_a_failure(self):
        self.retained.unlink()
        with self.assertRaises(FileNotFoundError):
            native_ci_support.validate_inputs(self.fixtures)


if __name__ == "__main__":
    unittest.main()
