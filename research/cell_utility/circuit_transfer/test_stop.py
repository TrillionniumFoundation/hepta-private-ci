from itertools import product
from unittest.mock import patch
import unittest
import numpy as np

from flex_data import INF
from stop_model import (backward, crossfit, exhaustive, fold_id, immediate, measure, path,
                        predict, summarize)


class StopTests(unittest.TestCase):
    def setUp(self):
        gen = np.random.default_rng(661)
        self.x = gen.integers(0, 2, size=(50, 45), dtype=np.uint8)
        self.prices = gen.integers(40, 500, size=(50, 6))
        self.prices[self.prices > 380] = INF
        self.prices[0, :] = INF
        self.d = path(self.x, self.prices, {}, (0, 0, 0), list(range(6)))

    def test_future(self):
        for k in range(1, 6):
            visible = np.zeros_like(self.prices, dtype=bool)
            visible[:, :k] = True
            changed = np.where(visible, self.prices, 1)
            _, features = summarize(changed, visible, self.x)
            self.assertTrue(np.array_equal(features, self.d.features[:, k-1]))

    def test_advantage(self):
        for i in range(5):
            selected = np.zeros_like(self.d.win)
            selected[:, i] = True
            net, _, calls, _ = measure(self.d, selected)
            self.assertTrue(np.array_equal((net-4)[calls != 6], immediate(self.d)[calls != 6, i]))
            self.assertTrue((net[calls == 6] == 4).all())

    def test_enumeration(self):
        with patch("stop_model.THRESHOLDS", (0, 150, INF)):
            actual = exhaustive(self.d)
            def rank(cuts):
                net, _, calls, _ = measure(self.d, self.d.best <= cuts)
                return (-int(sum(net)), int(sum(calls)), cuts)
            oracle = min(product((0, 150, INF), repeat=5), key=rank)
            self.assertEqual(actual["step"], list(oracle))

    def test_folds(self):
        self.assertEqual(fold_id("x", "y"), fold_id("y", "x"))
        ids = np.arange(len(self.x)) % 5
        by_fold = crossfit(self.d, ids)
        self.assertEqual(by_fold.shape, (5, 65))
        self.assertTrue(np.array_equal(by_fold[-1], backward(self.d)[-1]))

    def test_empty(self):
        d = self.d.subset([0])
        net, ok, calls, _ = predict(d, np.ones((5, 65), dtype=np.int64))
        self.assertEqual((int(net[0]), bool(ok[0]), int(calls[0])), (4, True, 6))


if __name__ == "__main__":
    unittest.main()
