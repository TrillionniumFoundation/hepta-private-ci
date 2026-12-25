"""Negative controls for the explicit historical producer mapping."""

import hashlib
from pathlib import Path
import shutil
import tempfile
import unittest

from .retained_source import JOINT_DDE_SNAPSHOT
from .retained_source import JOINT_DDE_SOURCE
from .retained_source import JOINT_DDE_SOURCE_SHA256
from .retained_source import retained_source_path


class RetainedSourceTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        source_root = Path(__file__).resolve().parents[2]
        for relative in (JOINT_DDE_SOURCE, JOINT_DDE_SNAPSHOT):
            target = self.root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source_root / relative, target)

    def resolve(self):
        return retained_source_path(
            self.root, JOINT_DDE_SOURCE, JOINT_DDE_SOURCE_SHA256
        )

    def test_known_producer_uses_existing_exact_snapshot_without_changing_current(self):
        current = self.root / JOINT_DDE_SOURCE
        before = current.read_bytes()
        selected = self.resolve()
        self.assertEqual(selected, self.root / JOINT_DDE_SNAPSHOT)
        self.assertEqual(
            hashlib.sha256(selected.read_bytes()).hexdigest(), JOINT_DDE_SOURCE_SHA256
        )
        self.assertEqual(current.read_bytes(), before)

    def test_edited_snapshot_cannot_validate_historical_identity(self):
        snapshot = self.root / JOINT_DDE_SNAPSHOT
        snapshot.write_bytes(snapshot.read_bytes() + b"\n# changed retained bytes\n")
        with self.assertRaisesRegex(ValueError, "bytes differ"):
            self.resolve()

    def test_missing_snapshot_does_not_fall_back_to_live_file(self):
        snapshot = self.root / JOINT_DDE_SNAPSHOT
        (self.root / JOINT_DDE_SOURCE).write_bytes(snapshot.read_bytes())
        snapshot.unlink()
        with self.assertRaises(FileNotFoundError):
            self.resolve()

    def test_unrecorded_producer_hash_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "unrecorded"):
            retained_source_path(self.root, JOINT_DDE_SOURCE, "0" * 64)

    def test_missing_current_producer_does_not_pass_retained_check(self):
        (self.root / JOINT_DDE_SOURCE).unlink()
        with self.assertRaises(FileNotFoundError):
            self.resolve()

    def test_other_sources_remain_bound_to_their_recorded_bytes(self):
        relative = "qualification/another-source.py"
        source = self.root / relative
        source.write_bytes(b"original\n")
        expected = hashlib.sha256(source.read_bytes()).hexdigest()
        self.assertEqual(retained_source_path(self.root, relative, expected), source)
        source.write_bytes(b"changed\n")
        with self.assertRaisesRegex(ValueError, "bytes differ"):
            retained_source_path(self.root, relative, expected)

    def test_paths_cannot_escape_repository(self):
        with self.assertRaisesRegex(ValueError, "canonical"):
            retained_source_path(self.root, "../source.py", "0" * 64)

    def test_symlinked_snapshot_is_rejected(self):
        snapshot = self.root / JOINT_DDE_SNAPSHOT
        target = self.root / "same-bytes.py"
        target.write_bytes(snapshot.read_bytes())
        snapshot.unlink()
        snapshot.symlink_to(target)
        with self.assertRaisesRegex(ValueError, "symbolic link"):
            self.resolve()


if __name__ == "__main__":
    unittest.main()
