"""CPU smoke, invariance and rejection tests for the local research profile."""
from pathlib import Path
import shutil
import tempfile
import unittest

import numpy as np

from . import scale_cold as cold
from . import scale_replay as replay


class ScaleTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_pins(self):
        files = replay.source_gate(replay.HCSN)
        for name in files:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(replay.HCSN / name, path)
        self.assertEqual(replay.source_gate(self.root), files)
        for name in files:
            path = self.root / name
            original = path.read_bytes()
            path.write_bytes(original + b" ")
            with self.assertRaises(ValueError):
                replay.source_gate(self.root)
            path.write_bytes(original)

    def test_controller(self):
        x, n, held = replay.data()
        self.assertEqual(n, 7)
        self.assertEqual(len(held), 56)
        self.assertTrue(np.all(x[:, -1] == x[0, -1]))
        self.assertLess(replay.numerical_check(), 1e-9)

    def test_smoke_physical_cold_and_wrong_bytes(self):
        folder = self.root / "smoke"
        folder.mkdir()
        p = replay.program_for("smoke")
        report = {}
        replay.evaluate(p, report, folder)
        self.assertEqual(report["parameters"], 37212)
        self.assertEqual(report["verified_rollback_count"], 2)
        self.assertEqual(report["unchanged_other_head_coordinates"], 27)
        self.assertLess(report["projected"]["neutral_max_abs"], 0.01)
        child = cold.one_scale(self.root, "smoke", report, None)
        self.assertEqual(child["trit_correct"], 21)
        self.assertFalse(child["eligible_as_replacement"])
        self.assertEqual([r["equal_to_canonical"] for r in child["child_projections"]], [21, 21])
        for which in ("projected.ACT0", "blocks.1.time.weight", "input_projection.bias"):
            path = folder / (which + ".npy")
            original = path.read_bytes()
            path.write_bytes(original[:-1] + bytes([original[-1] ^ 1]))
            with self.assertRaises(ValueError):
                cold.load_manifest(folder, report, p)
            path.write_bytes(original)

    def test_sensor_domain(self):
        projection = np.ones((64, 32), dtype=np.float32)
        for cue, orientation in [(0, 1), (31, 1), (8, 0), (8, True), (8.0, 1)]:
            with self.assertRaises(ValueError):
                cold.transport(projection, cue, orientation)


if __name__ == "__main__":
    unittest.main()
