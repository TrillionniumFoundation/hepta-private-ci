"""Local algebra and representation checks. No external simulation files needed."""
import unittest
import numpy as np

if __package__:
    from .interaction import pairs, gains, projection, readout
else:
    from interaction import pairs, gains, projection, readout


def objective(x, y, penalty):
    beta = np.linalg.solve(x.T@x+penalty*np.eye(x.shape[1]), x.T@y)
    return np.linalg.norm(x@beta-y)**2+penalty*np.linalg.norm(beta)**2


class InteractionTests(unittest.TestCase):
    def test_all_individual_gains(self):
        rng = np.random.default_rng(369)
        for n in (5, 31, 64):
            raw = rng.integers(0, 2, (n, 9), dtype=np.uint8)
            raw[:, -1] = 1
            x = raw.astype(float)
            y = np.eye(5)[rng.integers(0, 5, n)]
            ids, z = pairs(raw)
            self.assertEqual(len(ids), z.shape[1])
            for j, (a, b) in enumerate(ids):
                np.testing.assert_array_equal(z[:, j], x[:, a]*x[:, b])
            for penalty in (.25, 4, 100):
                loss = objective(x, y, penalty)
                brute = [loss-objective(np.column_stack([x, v]), y, penalty) for v in z.T]
                np.testing.assert_allclose(gains(x, y, z, penalty), brute, atol=2e-12, rtol=0)

    def test_distinct_and_padding(self):
        raw = np.array([[a,b,a,1] for a in range(2) for b in range(2)], dtype=np.uint8)
        x = raw.astype(float)
        y = np.eye(2)[raw[:, 0]*raw[:, 1]]
        u, info = projection(raw, x, y, 8, 4, False)
        self.assertEqual(info, {"distinct": 1, "pairs": [(0, 1)]})
        h = np.maximum(x@u, 0)
        np.testing.assert_array_equal(h[:, 0], y[:, 1])
        self.assertFalse(h[:, 1:].any())
        w, _, v = readout(x, y, u, 4)
        a = w*w
        computed = ((x@w+h@v-y)**2).sum()+4*(a.sum()+(v*v).sum())
        self.assertAlmostEqual(computed, objective(np.column_stack([x, h]), y, 4))
        with self.assertRaises(ValueError):
            pairs(raw*2)

    def test_constant_rows(self):
        raw = np.ones((13, 6), np.uint8)
        y = np.eye(4)[np.arange(13) % 4]
        u, info = projection(raw, raw.astype(float), y, 8, 4, True)
        self.assertEqual(info["pairs"], [])
        self.assertEqual(u.shape, (6, 8))
        self.assertFalse(u.any())

    def test_gain_sum_not_joint(self):
        raw = np.array([[a,b,c,1] for a in range(2) for b in range(2)
                        for c in range(2)], dtype=np.uint8)
        x = raw.astype(float)
        y = np.eye(2)[raw[:, 0]*raw[:, 1]]
        z = pairs(raw)[1]
        delta = objective(x, y, 4)-objective(np.column_stack([x,z]), y, 4)
        self.assertGreater(gains(x, y, z, 4).sum(), delta)


if __name__ == "__main__":
    unittest.main()
