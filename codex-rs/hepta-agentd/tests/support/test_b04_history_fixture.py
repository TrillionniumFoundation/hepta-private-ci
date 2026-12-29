"""Run in this directory with python3 -BO -m unittest test_b04_history_fixture."""

import gzip
import json
import stat
import tempfile
import unittest
from pathlib import Path

import b04_history_fixture as fixture


class TestFixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workspace = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.workspace.cleanup)
        cls.root = Path(cls.workspace.name).resolve()
        archive = Path(__file__).with_name("b04_history_inputs_v1.json.gz")
        with gzip.open(archive, "rt", encoding="utf-8") as source:
            cls.inputs = json.load(source)["inputs"]
        if set(cls.inputs) != set(fixture.INPUTS):
            raise ValueError("historical fixture must contain exactly the pinned inputs")
        for name, text in cls.inputs.items():
            path = cls.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(text.encode("utf-8"))
        fixture.read_inputs(cls.root)

    def test_read_only_identity(self):
        before = fixture.read_inputs(self.root)
        data = fixture.make_patch(self.root)
        self.assertEqual(fixture.read_inputs(self.root), before)
        self.assertEqual(fixture.sha256(data), fixture.PATCH_SHA256)
        self.assertEqual(len(data), 2917)
        self.assertEqual(data.count(b"diff --git "), 2)

    def test_new_file_only(self):
        data = fixture.make_patch(self.root)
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

    def test_changed_driver_is_rejected_after_other_inputs_match(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            for name, text in self.inputs.items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(text.encode("utf-8"))
            driver = root / fixture.DRIVER
            driver.write_bytes(driver.read_bytes() + b"\n")
            with self.assertRaisesRegex(
                ValueError, "source identity mismatch .*native_app_server"
            ):
                fixture.make_patch(root)


if __name__ == "__main__":
    unittest.main()
