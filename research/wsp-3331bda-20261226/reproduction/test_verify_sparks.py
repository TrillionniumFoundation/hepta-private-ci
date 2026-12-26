"""Tests use tiny synthetic tensors, with no downloads."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
if __package__:
    from . import verify_sparks as v
else:
    import verify_sparks as v


class ReproductionTests(unittest.TestCase):
    def test_support_and_dose(self):
        W = np.array([[3., 7., 11.], [4., 8., 12.]])
        expected = W.copy()
        expected[1, 1] = -40.
        edited = v.sparse_direction_edit(W, [0., 1.], [1], 6.)
        np.testing.assert_array_equal(edited, expected)
        self.assertEqual(W[1, 1], 8.)
        for cols in ([-1], [1, 1], [3], [1.5], []):
            with self.assertRaises(ValueError):
                v.sparse_direction_edit(W, [0., 1.], cols, 1.)
        for u in ([0., 0.], [1., 1.], [np.nan, 0.]):
            with self.assertRaises(ValueError):
                v.sparse_direction_edit(W, u, [0], 1.)

    def test_read_replay_restore_and_bad_hash(self):
        source = np.arange(6, dtype="<u2").reshape(3, 2)
        header = json.dumps({"X": {"shape": [3, 2], "dtype": "BF16",
                                    "data_offsets": [0, 12]}}).encode()
        edited = source.copy()
        edited[1, 1] = 9
        meta = {"name": "X", "shape": [3, 2],
                "base_sha256": hashlib.sha256(source.tobytes()).hexdigest(),
                "edited_sha256": hashlib.sha256(edited.tobytes()).hexdigest()}
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "mock.safetensors"
            file.write_bytes(len(header).to_bytes(8, "little") + header + source.tobytes())
            x = v.read_bf16(file, meta)
            v.replay_and_revert(x, [3], [9], meta)
            with self.assertRaises(ValueError):
                v.replay_and_revert(x, [3], [7], meta)
            np.testing.assert_array_equal(x, source.ravel())
            with self.assertRaises(ValueError):
                v.read_bf16(file, dict(meta, base_sha256="bad"))

    def test_reject_substitution_before_parsing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paths = [v.P + s for s in ("edit/edit.npz", "edit/manifest.json",
                                      "work_notes/frozen_weights_manifest.json")]
            for run in v.RUNS:
                paths += [f"eval/{run}/merged.json", *(v.part(run, i) for i in range(10))]
            for file in paths:
                (root / file).parent.mkdir(parents=True, exist_ok=True)
                (root / file).write_bytes(b"untrusted")
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                v.load_release(root)


if __name__ == "__main__":
    unittest.main()
