"""Storage controls for the original fixed-byte solver contracts."""

import copy
import gzip
import hashlib
import importlib.util
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest import mock


REPO = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "_solver_frozen_inputs_test",
    REPO / "scripts/memory_cell_evaluation/frozen_inputs.py",
)
FROZEN = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(FROZEN)


class FrozenInputStorageTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        paths = [
            FROZEN.READER,
            *(row["stored_path"] for row in FROZEN.INPUTS.values()),
        ]
        for relative in paths:
            destination = self.root / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(REPO / relative, destination)
        self.relative = "scripts/memory_cell_evaluation/codec_contract_v2.json"

    def test_original_bytes_and_hashes_are_preserved(self):
        for relative, entry in FROZEN.INPUTS.items():
            with self.subTest(relative=relative):
                raw = FROZEN.original_bytes(relative, repo=self.root)
                self.assertEqual(len(raw), entry["original_bytes"])
                self.assertEqual(
                    hashlib.sha256(raw).hexdigest(), entry["original_sha256"]
                )

    def test_corrupted_stored_bytes_are_rejected(self):
        path = self.root / FROZEN.INPUTS[self.relative]["stored_path"]
        raw = bytearray(path.read_bytes())
        raw[len(raw) // 2] ^= 1
        path.write_bytes(raw)
        with self.assertRaises(ValueError):
            FROZEN.original_bytes(self.relative, repo=self.root)

    def test_corrupt_plain_file_cannot_fall_back_to_valid_storage(self):
        path = self.root / self.relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"corrupt original")
        with self.assertRaises(ValueError):
            FROZEN.original_bytes(self.relative, repo=self.root)

    def test_concatenated_gzip_is_rejected_even_with_matching_storage_hash(self):
        entries = copy.deepcopy(FROZEN.INPUTS)
        entry = entries[self.relative]
        path = self.root / entry["stored_path"]
        raw = path.read_bytes() + gzip.compress(b"", mtime=0)
        path.write_bytes(raw)
        entry["stored_bytes"] = len(raw)
        entry["stored_sha256"] = hashlib.sha256(raw).hexdigest()
        with mock.patch.dict(FROZEN.INPUTS, entries, clear=True):
            with self.assertRaises(ValueError):
                FROZEN.original_bytes(self.relative, repo=self.root)


if __name__ == "__main__":
    unittest.main()
