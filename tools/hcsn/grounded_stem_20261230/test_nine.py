import unittest
from pathlib import Path
import json
import numpy as np
from scipy.ndimage import binary_fill_holes
import nine_cell as c


class Nine(unittest.TestCase):
    def test_exact_tiles(self):
        x = np.zeros((28, 28), "u1")
        self.assertEqual(int(c.tile(x).sum()), 0)
        x[2:10, 18] = 255
        x[2, 18:26] = 255
        x[9, 25] = 255
        expected = (x[2:10, 18:26] > 0)*16
        np.testing.assert_array_equal(c.tile(x), expected)
        y = np.zeros_like(x)
        y[:16, :16] = np.repeat(np.repeat(x[2:10, 18:26], 2, 0), 2, 1)
        np.testing.assert_array_equal(c.tile(y), expected)
        z = np.zeros_like(x)
        z[:, 0:7] = 255
        np.testing.assert_array_equal(c.tile(z)[:, 3:5], 16)
        self.assertEqual(int(c.tile(z).sum()), 8*2*16)
        with self.assertRaises(ValueError):
            c.tile(x.astype("i2"))

    def test_boundary_counterexample(self):
        # One grey level of a single outlier changes the support square.
        x = np.zeros((28, 28), "u1")
        x[10:18, 10:18] = 255
        x[0, 0] = 31
        a = c.tile(x)
        x[0, 0] = 32
        self.assertGreater(int(a.sum())-int(c.tile(x).sum()), 750)

    def test_flood(self):
        x = np.random.default_rng(81).integers(0, 17, size=(24, 8, 8))
        manual = np.stack([sum(binary_fill_holes(z >= h) & (z < h)
                               for h in range(1, 17)) for z in x])
        np.testing.assert_array_equal(c.cavity(x), manual)
        q = np.zeros((1, 8, 8), "u1")
        q[0, :4, 1:5] = 13
        q[0, 1:3, 2:4] = 2
        self.assertEqual(int(c.cavity(q)[0, 1, 2]), 11)

    def test_locality(self):
        b = np.arange(-1, 10)
        u, l = np.full(11, 4), np.zeros(11)
        old = {i: np.full(11, 100) for i in (3, 5)}
        v = np.full(11, 60)
        out = c.decide(b, (u, l, old, v))
        for z in out.values():
            idx = np.flatnonzero(z != b)
            self.assertTrue(set(b[idx]).issubset({3, 5}))
            np.testing.assert_array_equal(c.undo(z, idx, b[idx]), b)
        self.assertEqual(out["patch"].tolist(), [-1, 0, 1, 2, 9, 4, 9, 6, 7, 8, 9])
        l[:] = 2
        np.testing.assert_array_equal(c.decide(b, (u, l, old, v))["patch"], b)
        l[:] = 0
        v[:] = 121
        np.testing.assert_array_equal(c.decide(b, (u, l, old, v))["patch"], b)

    def test_cost(self):
        x = c.additions()[0][::31]
        _, costs = c.oc.classify_block(x)
        _, _, old, d = c.evidence(x)
        self.assertTrue(np.all(d >= 0))
        for k in (3, 5):
            np.testing.assert_array_equal(costs["static"][:, k], old[k])

    def test_results_if_available(self):
        for source in ("uci", "mnist"):
            path = Path(__file__).resolve().parent/f"nine_{source}_results.json"
            if not path.is_file():
                continue
            r = json.loads(path.read_bytes())
            for k, z in r["arms"].items():
                b = r["arms"][k.split(".")[0]+".base"]
                m = np.array(z["true_by_pred_then_reject"])
                self.assertEqual(int(m.trace()), z["correct"])
                self.assertEqual(int(m[:, -1].sum()), z["abstained"])
                self.assertEqual(int(m.sum()), z["correct"]+z["wrong"]+z["abstained"])
                self.assertEqual(z["correct"]-b["correct"], z["gained"]-z["lost"])
                self.assertEqual(z["changed"], z["gained"]+z["lost"]+z["wrong_to_wrong"]+z["suppressed_wrong"])
                self.assertTrue(np.all((m-np.array(b["true_by_pred_then_reject"]))[:, [0,1,2,4,6,7,8]] == 0))
                self.assertLessEqual(z["gained"], z["changed_by_truth"][9])


if __name__ == "__main__":
    unittest.main()
