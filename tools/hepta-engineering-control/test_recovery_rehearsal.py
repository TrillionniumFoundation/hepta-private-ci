import hashlib
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from control_engineering_v2 import EngineeringStore, WorkEnvelope
from control_engineering_v2.control_plane import DENIED_AUTHORITIES
from control_engineering_v2.recovery_rehearsal import run_recovery_rehearsal


class RecoveryRehearsalTests(unittest.TestCase):
    def test_backup_restore_rehearsal_binds_snapshot_and_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            database = root / "engineering.sqlite3"
            backup = root / "backup.sqlite3"
            with EngineeringStore(database) as store:
                store.issue_work_envelope(
                    WorkEnvelope(
                        "env",
                        "a" * 40,
                        "b" * 40,
                        "c" * 64,
                        "d" * 64,
                        "developer-productivity",
                        ("src",),
                        tuple(sorted(DENIED_AUTHORITIES)),
                        1,
                        10_000_000_000,
                    ),
                    now_ns=1,
                )
            report = run_recovery_rehearsal(
                database,
                backup,
                source_commit="a" * 40,
                source_tree="b" * 40,
                predecessor_artifact_digest="e" * 64,
                now_ns=2,
            )
            self.assertTrue(report.passed)
            self.assertEqual(
                report.source_snapshot_digest,
                report.restored_snapshot_digest,
            )
            self.assertEqual(backup.stat().st_mode & 0o777, 0o600)
            self.assertFalse(report.deployment_accepted)
            with self.assertRaisesRegex(
                ValueError,
                "recovery_rehearsal_backup_exists",
            ):
                run_recovery_rehearsal(
                    database,
                    backup,
                    source_commit="a" * 40,
                    source_tree="b" * 40,
                    predecessor_artifact_digest="e" * 64,
                    now_ns=3,
                )


class RecoveryPublicationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.database = self.root / "engineering.sqlite3"
        self.backup = self.root / "backup.sqlite3"
        with EngineeringStore(self.database):
            pass

    def run_rehearsal(self):
        return run_recovery_rehearsal(
            self.database,
            self.backup,
            source_commit="a" * 40,
            source_tree="b" * 40,
            predecessor_artifact_digest="e" * 64,
            now_ns=2,
        )

    def test_preserves_unrelated_partial_and_binds_final_backup_bytes(self):
        partial = self.root / "backup.sqlite3.partial"
        partial.write_bytes(b"another backup owns this partial")
        report = self.run_rehearsal()
        self.assertEqual(partial.read_bytes(), b"another backup owns this partial")
        self.assertEqual(
            report.backup_digest, hashlib.sha256(self.backup.read_bytes()).hexdigest()
        )
        self.assertEqual(report.backup_bytes, self.backup.stat().st_size)
        self.assertEqual(self.backup.stat().st_nlink, 1)
        self.assertEqual(list(self.root.glob("*.partial")), [partial])

    def test_concurrent_backup_publication_is_not_overwritten(self):
        real_link = os.link

        def publish_other_backup(source, target):
            Path(target).write_bytes(b"concurrent backup")
            return real_link(source, target)

        with (
            patch(
                "control_engineering_v2.recovery_rehearsal.os.link",
                side_effect=publish_other_backup,
            ),
            self.assertRaisesRegex(ValueError, "recovery_rehearsal_backup_exists"),
        ):
            self.run_rehearsal()
        self.assertEqual(self.backup.read_bytes(), b"concurrent backup")
        self.assertEqual(list(self.root.glob("*.partial")), [])

    def test_existing_symlink_is_not_resolved_into_a_backup_destination(self):
        missing = self.root / "another-owner.sqlite3"
        try:
            self.backup.symlink_to(missing)
        except (NotImplementedError, OSError):
            self.skipTest("creating symlinks is unavailable on this platform")
        with self.assertRaisesRegex(ValueError, "recovery_rehearsal_backup_exists"):
            self.run_rehearsal()
        self.assertTrue(self.backup.is_symlink())
        self.assertFalse(missing.exists())

    def test_mismatched_restored_snapshot_is_not_published(self):
        with (
            patch(
                "control_engineering_v2.recovery_rehearsal.store_snapshot_digest",
                side_effect=["a" * 64, "b" * 64],
            ),
            self.assertRaisesRegex(ValueError, "recovery_rehearsal_mismatch"),
        ):
            self.run_rehearsal()
        self.assertFalse(self.backup.exists())
        self.assertEqual(list(self.root.glob("*.partial")), [])


if __name__ == "__main__":
    unittest.main()
