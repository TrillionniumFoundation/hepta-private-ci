"""Run in this directory with python3 -BO -m unittest test_b04_history_fixture."""

import stat
import tempfile
import unittest
from pathlib import Path

import b04_history_fixture as fixture

ROOT = Path(__file__).resolve().parents[4]


class TestFixture(unittest.TestCase):
    def test_read_only_identity(self):
        before = fixture.read_inputs(ROOT)
        data = fixture.make_patch(ROOT)
        self.assertEqual(fixture.read_inputs(ROOT), before)
        self.assertEqual(fixture.sha256(data), fixture.PATCH_SHA256)
        self.assertEqual(len(data), 2917)
        self.assertEqual(data.count(b"diff --git "), 2)

    def test_new_file_only(self):
        data = fixture.make_patch(ROOT)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve() / "checkout"
            root.mkdir()
            output = root.parent / "case.patch"
            fixture.save_once(root, output, data)
            self.assertEqual(output.read_bytes(), data)
            self.assertEqual(stat.S_IMODE(output.stat().st_mode) & 0o077, 0)
            with self.assertRaises(FileExistsError):
                fixture.save_once(root, output, data)

    def test_no_output_under_selected_root(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            target = root / "local.patch"
            with self.assertRaises(ValueError):
                fixture.save_once(root, target, b"")
            self.assertFalse(target.exists())

    def test_source_drift(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            source = root / next(iter(fixture.INPUTS))
            source.parent.mkdir(parents=True)
            source.write_bytes(b"not a matching checkout")
            with self.assertRaisesRegex(ValueError, "source identity mismatch"):
                fixture.make_patch(root)


if __name__ == "__main__":
    unittest.main()
