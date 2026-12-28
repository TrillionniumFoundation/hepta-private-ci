"""Only synthetic controls. No corpus, readout or runtime integration."""
import unittest
import numpy as np

if __package__:
    from .strong_readout import LinearTrial, softmax_ce
else:
    from strong_readout import LinearTrial, softmax_ce


class Controls(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(912)
        self.x = rng.normal(size=(12, 3))
        self.z = rng.normal(size=(12, 3))
        self.y = np.arange(12) % 3
        self.y[:4] = self.z[:4].argmax(axis=1)
        self.g = np.arange(12) % 4
        self.ctrl = [self.z + 0.05 * np.eye(3)[self.y], self.z - 2]
        self.engine = LinearTrial(self.x, self.z, self.y, self.g, 4, self.ctrl)
        self.d = rng.normal(size=(4, 3)) / 16

    def test_gradient_hessian(self):
        obj = self.engine
        _, g, h, w = obj.smooth(self.d, 0.25, True)
        eps = 1e-5
        self.assertAlmostEqual(w.sum(), 1)
        for i in range(self.d.size):
            shift = np.zeros_like(self.d)
            shift.flat[i] = eps
            a, ga, _, _ = obj.smooth(self.d + shift, 0.25, True)
            b, gb, _, _ = obj.smooth(self.d - shift, 0.25, True)
            self.assertAlmostEqual((a - b) / (2 * eps), g.flat[i], places=7)
            np.testing.assert_allclose((ga-gb).ravel()/(2*eps), h[:, i], atol=1e-7, rtol=1e-6)
        self.assertGreater(np.linalg.eigvalsh(h)[0], 0)

    def test_translation(self):
        _, a = softmax_ce(self.z, self.y)
        _, b = softmax_ce(self.z - 100, self.y)
        np.testing.assert_allclose(a, b, atol=1e-12)

    def test_previous_winner_constraints(self):
        obj = self.engine
        f = obj.values(np.zeros_like(self.d))[0]
        self.assertEqual(len(f), 9 + int(obj.correct.sum()) * 2)
        self.assertLessEqual(f[9:].max(), 0)
        self.assertGreater(f[5:9].min(), 0)

    def test_limited_final_iterate(self):
        d, w, record = self.engine.propose()
        self.assertTrue(np.isfinite(d).all())
        self.assertEqual(len(record["steps"]), 7)
        self.assertLessEqual(sum(x["moves"] for x in record["steps"]), 105)
        self.assertLessEqual(sum(x["probes"] for x in record["steps"]), 105*24)
        self.assertAlmostEqual(float(w.sum()), 1)

    def test_missing_group(self):
        with self.assertRaises(ValueError):
            LinearTrial(self.x, self.z, self.y, self.g, 5, self.ctrl)

    def test_finite_control(self):
        with self.assertRaises(ValueError):
            LinearTrial(self.x, self.z, self.y, self.g, 4, [self.z * np.nan])

    def test_target_shape(self):
        with self.assertRaises(ValueError):
            LinearTrial(self.x, self.z, self.y, self.g, 4, [self.z[1:]])

    def test_outside_class_domain(self):
        with self.assertRaises(ValueError):
            LinearTrial(self.x, self.z, self.y - 1, self.g, 4, self.ctrl)


if __name__ == "__main__":
    unittest.main()
