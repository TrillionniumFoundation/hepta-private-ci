import unittest

import numpy as np

from calibrate import ROUNDING, Bank, Model, Strategy, aggregate, fit, train


class FitChecks(unittest.TestCase):
    def test_due(self):
        fee = 5 / 128
        profits = np.array([0.02, 0.08, -0.02])
        y = np.array([0.48, 0.66, 0.23])
        z = np.tile(np.exp(-4 * y)[:, None], (1, 11))
        z[:, 10] = np.exp(-4 * (y + profits - fee))
        routes = np.array([10, 10, 0])
        data = Bank(None, z, np.arange(3), routes, "")
        r = aggregate([(data, routes)])
        limit = (
            np.log(np.exp(-4 * y[:2]).sum() / np.exp(-4 * (y[:2] + profits[:2])).sum())
            / 4
        )
        self.assertAlmostEqual(r["constant_price_limit"], limit, places=14)
        self.assertEqual(r["improvement"] > 0, limit > fee)
        never = aggregate([(data, np.zeros(3, dtype=int))])
        self.assertIsNone(never["constant_price_limit"])
        self.assertEqual(never["actor_win_tie_loss"], [0, 3, 0])

    def test_first_order(self):
        rng = np.random.default_rng(42)
        x = rng.normal(size=(81, 5))
        x[0, 0] = 100
        x[:, 3] = 1
        y = rng.normal(size=(81, 4))
        f = fit(x, y, 0.5)
        z = np.clip((x - f.center) / f.sd, -5.0, 5.0)
        r = f(x) - y
        np.testing.assert_allclose(r.mean(0), 0.0, atol=2e-15)
        np.testing.assert_allclose(z.T @ r / len(x) + 0.5 * f.weights, 0.0, atol=2e-15)

    def test_grant(self):
        root = Model(
            np.zeros(2),
            np.ones(2),
            np.zeros((2, 12)),
            np.array([0.5] * 10 + [0.1, 0.2]),
        )
        w = np.zeros((4, 5))
        w[3, 3] = 1
        tail = Model(np.zeros(4), np.ones(4), w, np.zeros(5))
        s = Strategy(root, (tail, tail))
        x = np.zeros((2, 3, 2))
        x[:, 1] = np.nan
        x[0, 2, -1] = 1
        self.assertEqual(s.execute(x, "feedback", 0.0).tolist(), [9, 6])
        self.assertEqual(s.execute(x, "feedback", 0.2).tolist(), [0, 0])
        x[:, 2] = np.nan
        self.assertEqual(s.execute(x, "commit", 0.0).tolist(), [1, 1])
        self.assertEqual(s.execute(x, "binary", 0.0).tolist(), [10, 10])

    def test_feedback(self):
        group = np.repeat(np.arange(1, 13), 4)
        x = np.zeros((len(group), 3, 2))
        x[:, 1, 0] = np.tile([-1, 1], len(group) // 2)
        m = np.empty((len(group), 11))
        m.fill(0.74)
        m[:, 0] = 0.5
        m[:, 2] = 0.5 + 0.2 * x[:, 1, 0]
        m[:, 5] = 0.5 - 0.2 * x[:, 1, 0]
        b = Bank(x, m, group, np.zeros(len(group), dtype=int), "")
        a = train(b, 0.25)
        self.assertEqual(
            a.execute(x, "commit", 0.0, ROUNDING).tolist(), [0] * len(group)
        )
        self.assertEqual(
            a.execute(x, "feedback", 0.0).tolist(), [2, 5] * (len(group) // 2)
        )


if __name__ == "__main__":
    unittest.main()
