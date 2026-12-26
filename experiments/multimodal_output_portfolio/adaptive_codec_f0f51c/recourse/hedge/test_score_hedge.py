"""Risk-cell counterexamples and independent checks of weighted randomized delivery."""

import unittest

import numpy as np
from blend_rule import sample_weights
from outcome import actual, utility
from policy_tree import MENU, PRICE, Tree
from recursive_value import Law

from market_joint import ARMS, BUY, STOP, UNIT, Asset, Book, route, worst
from score_hedge import bernstein, summaries


class TestScore(unittest.TestCase):
    def test_crossing_despite_both_wins(self):
        table = np.zeros((4, 4, len(MENU)))
        table[:, :, 0] = [0.09, 0.17, 0.09, 0.17]
        table[:, :, 5] = [0.25, 0.01, 0.25, 0.01]
        sets = {k: np.full_like(table, 0.129) for k in ARMS}
        sets["S"] = table
        book = Book(np.ones((4, 4)), sets)
        c = book.value({Asset(b, "M", STOP): UNIT for b in range(4)}) - book.base
        self.assertGreater(c[0], 0)
        self.assertGreater(sum(c), 0)
        v, p = worst(c)
        self.assertLess(v, 0)
        self.assertAlmostEqual(p, 0.5, places=12)

    def test_uniform_control(self):
        rng = np.random.default_rng(3112)
        d = rng.standard_normal((85, 5))
        sup = np.abs(d @ bernstein().T).max(axis=1)
        grid = np.abs(
            np.polynomial.polynomial.polyval(np.linspace(0, 1, 4097), d.T)
        ).max(axis=1)
        self.assertTrue((sup + 1e-13 >= grid).all())
        self.assertLess((sup - grid).max(), 0.01)

    def test_full_enumeration(self):
        n = 72
        rng = np.random.default_rng(2026)
        law = Law(np.arange(n) ** 2 % 11, rng.integers(0, 4, n), rng.integers(0, 4, n))
        weights = sample_weights(law.actor)
        grades = {k: rng.random((n, 5, 4)) for k in ARMS}
        u = {k: utility(g) for k, g in grades.items()}
        policy = {}
        for b in range(4):
            policy[Asset(b, "S", STOP)] = UNIT // 4
            policy[Asset(b, "M", BUY)] = UNIT // 2
            policy[Asset(b, "P", Tree(1, True, (Tree(5), Tree(10))))] = UNIT // 4
        _, _, s, arms = summaries(law, grades, u, policy)
        self.assertAlmostEqual(arms["M"], 0.5)
        for reg, p in (("ordinary", 0.0), ("stress", 0.25), ("outage", 1.0)):
            inner = np.zeros((4, 4))
            bit = np.zeros_like(inner)
            cost = weak = 0.0
            for a, count in policy.items():
                js, bits = route(a.tree)
                for t in np.flatnonzero(law.b == a.root):
                    z = law.z[t]
                    for j, prob, k in ((0, p, 0), (js[z], 1 - p, bits[z])):
                        w = weights[t] * prob * count / UNIT
                        inner[a.root, z] += w * u[a.arm][t, j]
                        bit[a.root, z] += w * k
                        cost += w * MENU[j].cost
                        weak += (
                            w * actual(grades[a.arm][t : t + 1], np.array([j])).min()
                        )
            total = 0.0
            for b in range(4):
                outer = 0.0
                for z in range(4):
                    m = weights[(law.b == b) & (law.z == z)].sum()
                    v = inner[b, z]
                    if m:
                        outer += v - v * v / m - PRICE * bit[b, z]
                total += outer - outer**2 / weights[law.b == b].sum()
            for key, expected in (
                ("J", total),
                ("weakest", weak),
                ("credits", cost),
                ("bits", bit.sum()),
            ):
                self.assertAlmostEqual(s[reg][key], expected, places=13)
