import unittest
import numpy as np
from optical_cell import MAIN, SAFE, bank, predict, run, scans, shapes, MEM, P
from optical_eval import lock


class Optical(unittest.TestCase):
    def test_pin(self):
        self.assertEqual(len(lock()), 64)

    def test_shapes(self):
        for x in [np.zeros((61,),int), np.full((8,8), -1), np.full((8,8), 17),
                  np.zeros((8,8),float), np.zeros((8,8,3),int)]:
            with self.assertRaises(ValueError):
                predict(x)
        for value in [0, 8, 16]:
            self.assertEqual(predict(np.full((8,8), value)), -1)

    def test_manual_rasters(self):
        x, k = bank()
        self.assertEqual(len(x), 2648)
        pred, stats = run(x[k])
        self.assertEqual(stats["checked_output_integers"], 110)
        for tag in (MAIN, SAFE):
            self.assertEqual(pred[tag].tolist(), list(range(10)))

    def test_cavity(self):
        ring = np.zeros((1, 8, 8))
        ring[:, 2:6, 2:6] = 1.
        ring[:, 3:5, 3:5] = 0.
        self.assertEqual(shapes(ring)[0, -64:].sum(), 8.)
        ring[0, 2, 3] = 0.
        self.assertEqual(shapes(ring)[0, -64:].sum(), 0.)

    def test_theta(self):
        x = np.arange(64).reshape(1, 8, 8)/64.
        v = MEM.initial()
        y = []
        for p in x[0, 0]:
            v = MEM.lowpass_step(v, P["theta_dt"], value=float(p))
            y.append(MEM.output(v))
        np.testing.assert_allclose(scans(x)[1][0, :8], y, atol=1e-14, rtol=0)

    def test_isolation(self):
        x = np.random.default_rng(982).integers(0, 17, (4, 8, 8))
        a, _ = run(x)
        b, _ = run(x[::-1])
        for key in a:
            np.testing.assert_array_equal(a[key], b[key][::-1])
        self.assertEqual(predict(x[2]), a[MAIN][2])
