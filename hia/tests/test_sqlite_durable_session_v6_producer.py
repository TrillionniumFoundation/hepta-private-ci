"""Admission controls for the original v6 source capsule."""
from pathlib import Path
import shutil
import stat
import sys
import tempfile
import unittest

HIA = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HIA))
import sqlite_durable_session_v6_producer as F


class FrozenSourceAdmission(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name) / "source"
        shutil.copytree(F.CAPSULE, self.root)
        self.contract = F.P.preparation.decode(
            (HIA / "sqlite_durable_session_v6.package_contract.json").read_bytes())

    def test_original_reference_materialization_keeps_all_frozen_bytes(self):
        manifest, rows, _ = F.sources(self.root)
        names = F.original_layout_names(rows, self.contract)
        frozen = F.P.preparation.decode((self.root / "candidate-freeze-identities.json").read_bytes())
        self.assertEqual(len(frozen["files"]), 28)
        inverse = {target: stored for stored, target in names.items()}
        for row in frozen["files"]:
            actual = F.P.regular(self.root / inverse["candidate/" + row["path"]])
            self.assertEqual((actual["bytes"], actual["sha256"]), (row["bytes"], row["sha256"]))
        self.assertEqual(len(manifest["files"]), len(names))

    def test_modified_native_source_is_rejected(self):
        path = self.root / "candidate/native/hia_sqlite_bridge.c"
        path.write_bytes(path.read_bytes() + b"\n")
        with self.assertRaisesRegex(ValueError, "frozen v6 source differs"):
            F.sources(self.root)

    def test_extra_source_is_rejected(self):
        (self.root / "unexpected.c").write_text("int extra;\n")
        with self.assertRaisesRegex(ValueError, "missing or additional files"):
            F.sources(self.root)

    def test_missing_original_reference_is_rejected(self):
        path = self.root / self.contract["original_rust_references"][0]["stored"]
        path.unlink()
        with self.assertRaises(FileNotFoundError):
            F.sources(self.root)

    def test_source_mode_change_is_rejected(self):
        path = self.root / "candidate/native/hia_sqlite_bridge.c"
        path.chmod(stat.S_IMODE(path.stat().st_mode) ^ stat.S_IXUSR)
        with self.assertRaisesRegex(ValueError, "frozen v6 source differs"):
            F.sources(self.root)

    def test_reference_symlink_is_rejected(self):
        path = self.root / self.contract["original_rust_references"][0]["stored"]
        kept = Path(self.temporary.name) / "original"
        path.rename(kept)
        path.symlink_to(kept)
        with self.assertRaisesRegex(ValueError, "not canonical or contains a symlink"):
            F.sources(self.root)


if __name__ == "__main__":
    unittest.main()
