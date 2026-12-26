"""Budget isolation, penalty matching, decomposition and synthetic scoring."""
from types import SimpleNamespace
import unittest

import numpy as np

from .fit import ARMS, D, LAMBDA, N, inputs, routes, solve_heads
from .scoring import DRAWS, compare, effects, predictions, receiver, summarize


class Training(unittest.TestCase):
    def test_invisible_suffix(self):
        z = np.zeros((1, D))
        z[:, -1] = 1.
        panel = SimpleNamespace(local=np.arange(16)[None], data={0: (z, np.array([1.]))})
        for n in (0, 1):
            gram, rhs, profile = inputs({"one": panel}, n)
            self.assertAlmostEqual(gram[0, -1, -1], n)
            self.assertAlmostEqual(rhs[0, -1], n)
            np.testing.assert_array_equal(profile, 0.)
        self.assertIsNone(routes(0, None, None))

    def test_prior_linear_influence(self):
        rng = np.random.default_rng(105)
        z = rng.normal(size=(8, 5))
        y, u = rng.integers(0, 2, 8), rng.normal(size=(4, 3, 5))
        gram, rhs = z.T @ z, z.T @ y
        u[:, 0] = 0.
        for penalty in LAMBDA:
            out = solve_heads(gram, rhs, u, penalty)
            zero = np.linalg.solve(gram+penalty*np.eye(5), rhs)
            np.testing.assert_allclose(out, zero + penalty*u @ np.linalg.inv(gram+penalty*np.eye(5)))
            np.testing.assert_array_equal(solve_heads(gram*0, rhs*0, u, penalty), u)

    def test_selected_only_when_permitted(self):
        raw = np.zeros((3, len(ARMS), 4))
        raw[:, 3] = -2.
        raw[:, -1] = 4.
        alpha = np.array([0., .75, 1.])
        out = predictions(raw, alpha)
        np.testing.assert_allclose(out[:, -1], np.broadcast_to(alpha[:, None], (3, 4)))
        limited = predictions(raw[:, :-1], None)
        self.assertEqual(limited.shape, (3, 6, 4))

    def test_decomposition(self):
        rng = np.random.default_rng(106)
        values = rng.random((5, 2, 7))
        d = effects(values)
        self.assertAlmostEqual(d["prior"]+d["penalty"], d["original"])
        u = effects(np.repeat(values[:, :1], 2, axis=1))
        self.assertEqual(u["penalty"], 0.)
        values[:, :, 3] = values[:, :, 0]
        self.assertEqual(effects(values)["prior"], 0.)

    def test_synthetic_panel(self):
        beta = np.zeros((len(N), len(LAMBDA), 3, len(ARMS), 2))
        beta[:, :, :, 3] = .5
        seq = [(np.ones((k, 2)), np.ones(k)) for k in (1, 7, 3)]
        row = receiver(seq, beta, np.eye(2), np.ones(3))
        self.assertEqual(row["0"].shape, (2, 6))
        self.assertEqual(row["16"].shape, (2, 7))
        np.testing.assert_array_equal(row["0"], row["novice"])
        roster = [dict(panel="test", held=3, service=i) for i in range(3)]
        panel = summarize("test", roster, [row]*3)
        self.assertEqual(panel["stages"]["4"]["versus"]["0.5"]["wins"], 3)
        self.assertEqual(panel["stages"]["4"]["versus"]["0.5"]["gain"], 1.)
        self.assertGreater(panel["stages"]["16"]["brier"]["0.5"]["local"],
                           panel["stages"]["online"]["brier"]["0.5"]["local"])

    def test_nine_tails(self):
        counts = np.random.default_rng(109).multinomial(4, [.25]*4, DRAWS)
        gap = np.array([.03, .004, .01, -.001])
        result = compare(gap, counts)
        self.assertEqual(result["wins"], 3)
        self.assertAlmostEqual(result["lower"], np.quantile(counts @ gap/4, .05/9))
