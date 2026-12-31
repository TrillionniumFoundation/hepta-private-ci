"""Behavior checks for immutable Objective oracle loading."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import objective_original as original


class OriginalSourceTests(unittest.TestCase):
    def setUp(self):
        self.packed = (original.ROOT / original.ARCHIVE).read_bytes()
        self.manifest = (original.ROOT / original.MANIFEST).read_bytes()

    def test_full_source_inventory_loads_without_working_owner(self):
        expected, manifest = original.decode_original(self.packed, self.manifest)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for relative, raw in [
                (original.ARCHIVE, self.packed),
                (original.MANIFEST, self.manifest),
            ]:
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(raw)
            with patch.object(original, "ROOT", root):
                self.assertEqual(original.frozen_sources(), (expected, manifest))
                owner = root / "codex-rs/hepta-objective/src/feasibility.rs"
                owner.parent.mkdir(parents=True)
                owner.write_text("this working copy is deliberately not the oracle")
                self.assertEqual(original.frozen_sources(), (expected, manifest))
                (root / original.ARCHIVE).unlink()
                with self.assertRaises(FileNotFoundError):
                    original.frozen_sources()

    def test_changed_archive_is_rejected_before_decompression(self):
        with self.assertRaisesRegex(RuntimeError, "original archive differs"):
            original.decode_original(b"not a gzip stream", self.manifest)
        changed = bytearray(self.packed)
        changed[len(changed) // 2] ^= 1
        with self.assertRaisesRegex(RuntimeError, "original archive differs"):
            original.decode_original(changed, self.manifest)

    def test_manifest_cannot_rebind_the_original(self):
        changed = json.loads(self.manifest)
        changed["revision"] = "0" * 40
        with self.assertRaisesRegex(RuntimeError, "original manifest differs"):
            original.decode_original(self.packed, json.dumps(changed).encode())


if __name__ == "__main__":
    unittest.main()
