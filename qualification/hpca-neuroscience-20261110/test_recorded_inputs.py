import gzip
import hashlib
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import recorded_inputs as storage


class RetainedInputTests(unittest.TestCase):
    def fixture(self, raw=b"retained original bytes\n", stored=None):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        if stored is None:
            stored = gzip.compress(raw, mtime=0)
        (root / "sample.evidence.gz").write_bytes(stored)
        binding = {"stored_path": "sample.evidence.gz", "storage": "gzip",
                   "stored_bytes": len(stored),
                   "stored_sha256": hashlib.sha256(stored).hexdigest(),
                   "original_bytes": len(raw),
                   "original_sha256": hashlib.sha256(raw).hexdigest()}
        root_patch = mock.patch.object(storage, "INPUT_ROOT", root)
        map_patch = mock.patch.object(storage, "INPUTS", {"sample.json": binding})
        root_patch.start()
        map_patch.start()
        self.addCleanup(root_patch.stop)
        self.addCleanup(map_patch.stop)
        return root, binding

    def test_all_nine_originals_reuse_exact_retained_bytes_without_materialization(self):
        self.assertEqual(len(storage.INPUTS), 9)
        for logical, binding in storage.INPUTS.items():
            with self.subTest(logical=logical):
                path = storage.INPUT_ROOT / logical
                before = path.exists()
                raw = storage.read_recorded_input(path)
                self.assertEqual(len(raw), binding["original_bytes"])
                self.assertEqual(hashlib.sha256(raw).hexdigest(),
                                 binding["original_sha256"])
                self.assertEqual(path.exists(), before)

    def test_valid_gzip_is_read_without_creating_the_logical_path(self):
        root, _ = self.fixture()
        self.assertEqual(storage.read_recorded_input(root / "sample.json"),
                         b"retained original bytes\n")
        self.assertFalse((root / "sample.json").exists())

    def test_arbitrary_regular_cli_input_remains_readable(self):
        root, _ = self.fixture()
        path = root / "external.json"
        path.write_bytes(b'{"negative_fixture": true}')
        self.assertEqual(storage.read_recorded_input(path), path.read_bytes())

    def test_unknown_missing_input_is_not_replaced_by_a_registered_carrier(self):
        root, _ = self.fixture()
        with self.assertRaises(FileNotFoundError):
            storage.read_recorded_input(root / "unknown.json")

    def test_wrong_existing_logical_input_never_falls_back_to_valid_archive(self):
        root, _ = self.fixture()
        (root / "sample.json").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "original length or checksum"):
            storage.read_recorded_input(root / "sample.json")

    def test_missing_carrier_and_changed_carrier_are_rejected(self):
        root, _ = self.fixture()
        path = root / "sample.evidence.gz"
        original = path.read_bytes()
        path.unlink()
        with self.assertRaises(FileNotFoundError):
            storage.read_recorded_input(root / "sample.json")
        path.write_bytes(original[:-1] + bytes([original[-1] ^ 1]))
        with self.assertRaisesRegex(ValueError, "carrier length or checksum"):
            storage.read_recorded_input(root / "sample.json")

    def test_truncated_concatenated_and_oversized_gzip_are_rejected(self):
        raw = b"original"
        cases = [gzip.compress(raw, mtime=0)[:-2],
                 gzip.compress(raw, mtime=0) + gzip.compress(b"second", mtime=0),
                 gzip.compress(raw + b"expanded", mtime=0)]
        for data in cases:
            with self.subTest(data=data):
                root, _ = self.fixture(raw, data)
                with self.assertRaisesRegex(ValueError, "gzip|original length"):
                    storage.read_recorded_input(root / "sample.json")

    def test_wrong_original_checksum_is_rejected_after_valid_decompression(self):
        root, binding = self.fixture()
        binding["original_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "original length or checksum"):
            storage.read_recorded_input(root / "sample.json")

    def test_symlink_and_directory_inputs_are_rejected(self):
        root, _ = self.fixture()
        (root / "linked").symlink_to(root / "sample.evidence.gz")
        (root / "directory").mkdir()
        for path in [root / "linked", root / "directory"]:
            with self.subTest(path=path), self.assertRaises(ValueError):
                storage.read_recorded_input(path)

    def test_symlink_parent_and_hardlinked_carrier_are_rejected(self):
        root, _ = self.fixture()
        (root / "linkdir").symlink_to(root, target_is_directory=True)
        with self.assertRaises(ValueError):
            storage.read_recorded_input(root / "linkdir" / "sample.evidence.gz")
        os.link(root / "sample.evidence.gz", root / "second-link")
        with self.assertRaises(ValueError):
            storage.read_recorded_input(root / "sample.json")

    def test_finite_byte_limit_cannot_be_bypassed(self):
        root, _ = self.fixture()
        for limit in [-1, True, storage.MAX_BYTES + 1, 2]:
            with self.subTest(limit=limit), self.assertRaises(ValueError):
                storage.read_recorded_input(root / "sample.json", limit=limit)
        (root / "external").write_bytes(b"abc")
        with self.assertRaises(ValueError):
            storage.read_recorded_input(root / "external", limit=2)

    def test_carrier_paths_must_be_canonical_and_contained(self):
        root, binding = self.fixture()
        for name in ["../escape", "/absolute", "folder/../escape", "bad\\name", "x\0y"]:
            with self.subTest(name=name):
                binding["stored_path"] = name
                with self.assertRaises(ValueError):
                    storage.read_recorded_input(root / "sample.json")

    def test_file_replacement_before_open_is_rejected(self):
        root, _ = self.fixture()
        target = root / "sample.evidence.gz"
        replacement = root / "replacement"
        replacement.write_bytes(target.read_bytes())
        real_open = os.open
        def replace_then_open(path, flags, *args, **kwargs):
            if Path(path) == target:
                os.replace(replacement, target)
            return real_open(path, flags, *args, **kwargs)
        with mock.patch.object(storage.os, "open", side_effect=replace_then_open):
            with self.assertRaisesRegex(ValueError, "changed before reading"):
                storage.read_recorded_input(root / "sample.json")


if __name__ == "__main__":
    unittest.main()
