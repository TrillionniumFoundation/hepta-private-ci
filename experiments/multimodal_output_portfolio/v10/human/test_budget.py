"""逐路径预算、可选停止与价格在指数内累计的独立验证。"""
import itertools
import json
from pathlib import Path
import sys
import unittest

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import budget as b
import generated as g


class Budget(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(9125)
        self.raw = tuple(rng.integers(1, 6, (19, size, 3)) for size in (2, 2))
        self.data = tuple(map(g.joint, self.raw))
        self.train = b.train(self.raw)

    def test_optional_stopping(self):
        # 首次回答的每个分支可选停、查询第二通道 0、查询第二通道 1。
        for cap in (2, 3, 4):
            tab = b.priced(self.train, cap, .001, .004, g.ETA)
            optimum = tab[2, 0, 2, 0].min()
            solved = b.solve(tab, cap)
            for order in (tab, tab.transpose(2, 3, 0, 1, 5, 4)):
                for i in range(2):
                    for seconds in itertools.product(range(3), repeat=5):
                        cost = sum(order[i, s, j, t].min() for s, j in enumerate(seconds)
                                   for t in (range(5) if j < 2 else range(1)))
                        optimum = min(optimum, cost)
            self.assertAlmostEqual(optimum, b.value(tab, solved["dynamic"]), places=13)
            for tree in solved.values():
                self.assertLessEqual(b.score(self.data, tree, cap, .001, .004)[1]["maximum"], cap)

    def test_threshold(self):
        for cap in (2, 3, 4):
            tab = b.priced(self.train, cap, .001, .004, g.ETA)
            actual = b.order(tab)["rule"]
            optimum = tab[2, 0, 2, 0].min()
            for i, a, v, j, d in itertools.product(range(2), repeat=5):
                for r in range(6):
                    low = sum(tab[i, s, 2, 0, a, v] for s in range(r))
                    optimum = min(optimum, low + sum(tab[i, s, 2, 0, i, j] for s in range(r, 5)))
                    for u in range(6):
                        high = sum(tab[i, s, j, t, i, d if t < u else j]
                                   for s in range(r, 5) for t in range(5))
                        optimum = min(optimum, low + high)
            self.assertAlmostEqual(optimum, b.value(tab, actual), places=13)

    def test_pathwise_charge(self):
        plans = b.fit(self.train, 4, 0., .001)
        for eta in (0., g.ETA):
            for tree in plans.values():
                direct = np.zeros(len(self.raw[0]))
                for i, s, j, t, a, v in tree:
                    charge = .02 * len({z for z in ((0, i), (1, j)) if z[1] < 2})
                    charge += .01 * (int(i < 2 and a != i) + int(j < 2 and v != j))
                    total = g.loss(0.) + charge
                    if eta:
                        total = np.expm1(total * eta) / eta
                    direct += ((self.data[0][:, i, s, a] @ total) * self.data[1][:, j, t, v]).sum(1)
                actual, _ = b.score(self.data, tree, 4, .02, .01, eta)
                np.testing.assert_allclose(actual, direct, atol=1.e-13, rtol=0.)
        with self.assertRaises(ValueError):
            b.score(self.data, [(0, 0, 0, 0, 1, 1)], 3, 0., 0.)

    def test_summary(self):
        doc = json.loads((HERE / "budget_results.json").read_text())
        grid = doc["grid"]
        self.assertEqual(len(grid), 48)
        for row in grid:
            self.assertLessEqual(max(row["maximum"].values()), row["cap"])
            self.assertEqual(row["test"]["selected"], row["test"][row["choice"]])
            if row["cap"] == 3 and row["query_fee"] == row["extra_fee"] == .005:
                self.assertEqual(row["test"], doc["main"]["test"])
            if row["cap"] == 2:
                self.assertEqual(max(row["extra"].values()), 0.)


if __name__ == "__main__":
    unittest.main()
