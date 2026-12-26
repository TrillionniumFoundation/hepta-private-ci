"""Synthetic screening, cross-fitting, score and mixture checks."""
from types import SimpleNamespace
import unittest

import numpy as np

from .gate import REG, decide, folds, moments
from .panels import G, screen
from .scoring import DRAWS, ROUNDS, audit, evaluate, loss, ranking


class TestGate(unittest.TestCase):
    def test_any_service_exclusion(self):
        blocked = {"B"}
        labels = {i: "A" for i in range(6)}
        labels[5] = "B"
        masks = {i: ({"A"}, {"A"}, {"A"}) for i in range(6)}
        for i in range(3):
            masks[i][i].add("B")
        result, audit = screen(labels, masks, blocked, {3})
        self.assertEqual(result["A"], [4])
        self.assertEqual(audit["removed_first"], 1)
        self.assertEqual(audit["removed_full"], 3)
        self.assertEqual(audit["later_call"], 1)
        self.assertEqual(audit["exact_exposure"], 0)

    def test_four_distinct_support_folds(self):
        data = {}
        for i in range(16):
            z = np.ones((1, 321))
            z[0, 0] = i
            data[i] = z, np.array([float(i % 2)])
        targets = dict(one=SimpleNamespace(local=np.arange(16)[None], data=data))
        held = []
        for f in folds(targets):
            x, _, w = f.holdout[0]
            ids = set(x[:, 0].astype(int))
            self.assertEqual(len(ids), 4)
            self.assertAlmostEqual(f.profile[0, 0], np.mean(sorted(set(range(16)) - ids)))
            self.assertAlmostEqual(w.sum(), .25)
            held.extend(ids)
        self.assertEqual(sorted(held), list(range(16)))

    def test_ridge_improvement(self):
        rng = np.random.default_rng(327)
        p, q = rng.uniform(size=20), rng.uniform(size=(G, 20))
        y = rng.integers(0, 2, 20)
        w = np.full(20, 1/20)
        h, g = moments(p, q, y, w)
        a = np.clip(h/(g+REG), 0., 1.)
        minimum = ((p + a[:, None]*(q-p) - y)**2) @ w + REG*a**2
        best = (p-y)**2 @ w - 2*a*h + (g+REG)*a**2
        np.testing.assert_allclose(minimum, best)
        for x in np.linspace(0, 1, 101):
            self.assertTrue((best <= ((p+x*(q-p)-y)**2) @ w + REG*x**2 + 1e-12).all())

    def test_decision_boundaries(self):
        h = np.zeros((3, G+1))
        g = np.ones_like(h)*.01
        h[1] = -.1
        h[2, [2, 4]] = .1
        h[2, -1] = .0001
        idx, a, scores, _ = decide(h, g, np.array([3, 4, 5]))
        np.testing.assert_array_equal(a[:2, :3], 0)
        self.assertEqual(a[2].tolist(), [1, 0, 1, 1])
        self.assertEqual(idx[2].tolist(), [2, 5, 2, 5])
        np.testing.assert_array_equal(scores[:2, :3], 0.)

    def test_synthetic_panel_preserves_sources(self):
        n = 3
        shape = (ROUNDS, 2, n)
        panel = SimpleNamespace(held=[[i] for i in range(n)], overlap={},
                                data={i: (np.ones((1, 1)), np.array([1.])) for i in range(n)})
        table = dict(weights=np.zeros((*shape, G+5, 1)),
                     selected=np.zeros((*shape, 4), dtype=int),
                     coefficients=np.ones((*shape, 4)),
                     predicted=np.zeros((*shape, 4)),
                     oof=np.zeros((*shape, G)))
        table["weights"][:, 0, :, 1, 0] = [0, .5, 1]
        result = evaluate(panel, table, 0)
        compare = result["metrics"]["no_group"]["versus"]
        np.testing.assert_allclose(compare["by_source"], [0., .375, .5])
        self.assertEqual(compare["wins"], 2)
        self.assertEqual(compare["ties"], 1)
        self.assertEqual(DRAWS, 10000)

    def test_mixing_after_clipping(self):
        models = np.zeros((1, G+5, 1))
        models[0, 0] = -10.
        models[0, 1] = 2.
        alphas = np.array([[0., .25, .75, 1.]])
        score, hit, gain = loss(np.ones((1, 1)), np.ones(1), np.ones(1),
                                models, np.zeros((1, 4), int), alphas)
        np.testing.assert_allclose(score[:, -4:], (1-alphas)**2)
        self.assertEqual(hit[0, -4:].tolist(), [0, 0, 1, 1])
        self.assertEqual(gain[0, 0], 1)
        self.assertIsNone(audit(np.zeros((1, 1)), np.zeros((1, 1)), np.zeros((1, 1)))["active_gain"])
        order = np.arange(13)[None, None, :]
        self.assertAlmostEqual(ranking(order, -order)["mean"], -1)
