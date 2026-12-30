"""Full smoke-model interventions on a disk-backed row edit."""
from pathlib import Path
import tempfile
import unittest

import numpy as np

from . import physical_refresh as f
from .scale_signed import signed_child


class PhysicalRefreshTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.p = f.r.program_for("smoke")
        report = {}
        f.r.evaluate(self.p, report, root)
        old, _ = f.parent.load_manifest(root, report, self.p)
        self.w = signed_child(old, self.p.config)
        self.path = root / "rows.npz"
        self.digest = f.save_rows(self.path, self.p, self.w)
        self.rows = f.read_rows(self.path, self.digest, self.p, self.w)

    def run_model(self):
        return f.forward(self.p, self.w, self.rows, f.parent.streams(), f.parent.controls())

    def test_lifecycle(self):
        a = self.run_model()
        y, valid = a["y"], a["valid"]
        self.assertEqual(valid.sum(), 378)
        self.assertEqual(a["conflicts"], [(3, 20)])
        self.assertFalse(valid[3, 20])
        self.assertTrue(y[3, 21] > 0.2)
        self.assertTrue(abs(y[3, 40]) < 0.2)
        self.assertTrue(y[3, 50] < -0.2)
        self.assertFalse(valid[3, 65:75].any())
        self.assertTrue(abs(y[3, 75]) < 0.2)
        self.assertTrue(y[3, 76] > 0.2)
        self.assertTrue(0.1 < a["lost"][0] < 0.9)
        self.assertFalse(valid[4, 12:23].any())
        self.assertTrue(y[4, 24] < -0.2)
        np.testing.assert_array_equal(np.sign(y[[0, 2], -1]), [-1, 1])

    def test_physical_interventions(self):
        self.assertGreater(self.run_model()["y"][2, -1], 0.2)
        row = self.rows["blocks.1.out.weight"]
        before = row.copy()
        row.fill(0)
        self.assertLess(float(abs(self.run_model()["y"]).max()), 0.2)
        row[:] = before
        self.w["input_projection.weight"][-2].fill(0)
        self.assertLess(float(abs(self.run_model()["y"]).max()), 0.2)

    def test_disk_identity(self):
        raw = self.path.read_bytes()
        self.path.write_bytes(raw[:-1] + bytes([raw[-1] ^ 1]))
        with self.assertRaises(ValueError):
            f.read_rows(self.path, self.digest, self.p, self.w)


if __name__ == "__main__":
    unittest.main()
