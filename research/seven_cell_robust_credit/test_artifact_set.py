"""Regression checks for the delivery boundary using only the built research files."""
import json
import os
from pathlib import Path
import tempfile
import unittest

from artifact_set import HERE, Loaded, read, sealed_load


class Delivery(unittest.TestCase):
    def setUp(self):
        self.build = Path(os.environ["HIA_SET"])
        self.manifest = read("artifact_lock.json")
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def test_no_partial_candidate(self):
        (self.root/"manifest.json").write_bytes((HERE/"artifact_lock.json").read_bytes())
        with self.assertRaises(FileNotFoundError):
            Loaded(self.root, self.manifest)

    def test_wrong_bookkeeping_rejected_first(self):
        other = {**self.manifest, "files": 0}
        (self.root/"manifest.json").write_text(json.dumps(other))
        with self.assertRaisesRegex(ValueError, "manifest"):
            Loaded(self.root, self.manifest)

    def test_wrong_module_rejected_before_map(self):
        owned = []
        with self.assertRaisesRegex(ValueError, "load identity"):
            sealed_load(self.build/"read.so", self.manifest["artifacts"]["roles"], owned)
        self.assertEqual(owned, [])

    def test_loaded_source_stays_immutable(self):
        owned = []
        lib = self.build/"read.so"
        item = self.manifest["artifacts"]["read"]
        try:
            f = sealed_load(lib, item, owned)["read_gate"]
            before = f(16, 4, 2, 2)
            with self.assertRaises(PermissionError):
                os.ftruncate(owned[0], 0)
            self.assertEqual((before, f(16, 4, 2, 2)), (2, 2))
        finally:
            for fd in owned:
                os.close(fd)


if __name__ == "__main__":
    unittest.main()
