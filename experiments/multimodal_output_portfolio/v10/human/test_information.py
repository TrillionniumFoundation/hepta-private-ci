"""调和信息时钟在小型树上的逐层枚举。"""
import itertools
import json
from pathlib import Path
import sys
import unittest

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import generated as g
import information as h
import clock_scope as c
import settlement as st


class Timing(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(9111)
        self.raw = [rng.integers(1, 6, size=(31, 2, 3)) for _ in range(2)]
        self.data = tuple(map(g.joint, self.raw))

    def test_jensen(self):
        prob = np.array([.4, .35, .25, 0.])
        rows = np.eye(5)[[0, 0, 1, 1]]
        same = prob * .97
        a, b = h.values(same, prob, rows)
        self.assertAlmostEqual(a, b, places=14)
        hidden = np.array([.76, 1.08, 1.72, 1.])
        a, b = h.values(prob * hidden, prob, rows)
        self.assertGreater(a, b)
        manual = .42 + .58 / hidden
        cond = [.42 + .58 / ((.4 / manual[0] + .35 / manual[1]) / .75), .42 + .58 * manual[2]]
        expected = .42 + .58 / (.75 / cond[0] + .25 / cond[1])
        self.assertAlmostEqual(a, expected, places=14)

    def test_brute_force(self):
        mass = g.estimate(*self.data, np.ones((5, 5)))
        z = h.moments(self.data, 3, .005)
        # 直接保留原效用 Y，逐层按条件期望取调和均值。
        best = 0.
        for t, p in ((z, mass), (z.transpose(2, 3, 0, 1, 5, 4), mass.transpose(2, 3, 0, 1, 5, 4))):
            idle = 1 / t[2, 0, 2, 0].min()
            for _ in range(3):
                idle = .42 + .58 * idle
            best = max(best, idle)
            for i in range(2):
                for second in itertools.product(range(3), repeat=5):
                    root = 0.
                    for s, j in enumerate(second):
                        weight = 0.
                        q = 0.
                        for r in (range(1) if j == 2 else range(5)):
                            n = p[i, s, j, r, 0, 0]
                            y = .42 + .58 * n / t[i, s, j, r].min()
                            weight += n
                            q += n / y
                        root += weight / (.42 + .58 * weight / q)
                    best = max(best, .42 + .58 / root)
        _, fitted = h.solve(z, mass, True)
        self.assertAlmostEqual(1 / h.aggregate(fitted), best, places=12)

    def test_order(self):
        same = [(0, s, 1, t, 0, 1) for s in range(5) for t in range(5)]
        idle = [(2, 0, 2, 0, 0, 1)]
        rows = []
        for plan in (("image", same), ("video", same), ("image", idle)):
            w, p, group, stats = h.conditionals(self.data, plan, 0., (0, 1))
            self.assertAlmostEqual(stats["changed"], 0.)
            rows.append(h.values(w.mean(0), p.mean(0), group))
        np.testing.assert_allclose(np.asarray(rows)[:, 1], rows[0][1], rtol=0., atol=1.e-13)
        self.assertGreater(rows[0][0], rows[2][0])
        self.assertGreater(rows[1][0], rows[2][0])

    def test_information_set(self):
        x, y = (z[:, :1] for z in self.raw)
        n = len(x)
        boot = np.ones((5, n)) / n
        result = c.fixed_scope(st.reserve(x, "replacement"), st.reserve(y, "replacement"), boot)
        for k, v in result["pairs"].items():
            if k.startswith("separate"):
                self.assertLess(np.abs(v).max(), 1.e-12)
        permutations = np.tile(np.arange(n), (7, 1))
        check = c.slot_scope(x[:, 0], y[:, 0], permutations)
        for param in check["results"].values():
            self.assertAlmostEqual(param["observed"], param["permutation_mean"])

    def test_archive(self):
        z = json.loads((HERE / "information_results.json").read_text())
        flat = [p["flat"] for p in z["audit"]["point"].values()]
        self.assertLess(max(flat) - min(flat), 1.e-12)
        for key, cap in (("audit", 2), ("priced", 3), ("free", 4)):
            for row in z[key]["point"].values():
                self.assertLessEqual(row["max_generated"], cap)
                self.assertGreaterEqual(row["timing"], -1.e-12)


if __name__ == "__main__":
    unittest.main()
