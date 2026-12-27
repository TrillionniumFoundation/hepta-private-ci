"""Current source checks for the actual original SQLite fixture generator."""
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "hia"))
import sqlite_owned_resource_v7_fixtures as F


class OriginalMigrationControls(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix="sqlite-v7-fixture-source-")
        self.root = Path(self.directory.name).resolve()
        self.addCleanup(self.directory.cleanup)
        original = ROOT / F.TESTS / "schema-inputs.json"
        self.metadata = self.root / F.TESTS / "schema-inputs.json"
        self.metadata.parent.mkdir(parents=True)
        shutil.copyfile(original, self.metadata)
        self.rows = json.loads(original.read_text())["files"]
        for row in self.rows:
            target = self.root / row["path"]
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / row["path"], target)

    def rebuild(self):
        return F.schema_bytes(self.root, F.P.Build(self.root / "not-an-execution-output"))

    def test_current_original_migrations_reproduce_exact_frozen_schema(self):
        raw = self.rebuild()
        self.assertEqual({"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}, F.ORIGINAL_SCHEMA)

    def test_changed_migration_is_not_hidden_by_existing_generated_sql(self):
        (self.root / "current-memory-schema.sql").write_bytes(self.rebuild())
        path = self.root / self.rows[0]["path"]
        path.write_bytes(path.read_bytes() + b"\n-- changed original\n")
        with self.assertRaisesRegex(ValueError, "original migration bytes differ"):
            self.rebuild()

    def test_added_and_missing_migrations_fail_the_closed_source_inventory(self):
        extra = self.root / F.MIGRATIONS / "unlisted.sql"
        extra.write_bytes(b"SELECT 1;\n")
        with self.assertRaisesRegex(ValueError, "current migration inventory differs"):
            self.rebuild()
        extra.unlink()
        (self.root / self.rows[-1]["path"]).unlink()
        with self.assertRaises(FileNotFoundError):
            self.rebuild()

    def test_migration_order_and_git_object_identity_are_bound(self):
        original = self.metadata.read_bytes()
        metadata = json.loads(original)
        metadata["files"].reverse()
        self.metadata.write_text(json.dumps(metadata))
        with self.assertRaisesRegex(ValueError, "unordered migration"):
            self.rebuild()
        metadata = json.loads(original)
        metadata["files"][0]["git_blob"] = "0" * 40
        self.metadata.write_text(json.dumps(metadata))
        with self.assertRaisesRegex(ValueError, "migration Git object differs"):
            self.rebuild()

    def test_identical_bytes_through_external_symlink_are_rejected(self):
        path = self.root / self.rows[0]["path"]
        outside = self.root / "outside.sql"
        outside.write_bytes(path.read_bytes())
        path.unlink()
        path.symlink_to(outside)
        with self.assertRaisesRegex(ValueError, "canonical or contains a symlink"):
            self.rebuild()


if __name__ == "__main__":
    unittest.main()
