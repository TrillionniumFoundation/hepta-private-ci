"""Cross-check private, population-weighted interruption evaluation independently."""

import unittest
from types import SimpleNamespace

import assessment as ev
import numpy as np
from blend_rule import sample_weights
from outcome import actual, utility
from policy_tree import MENU, PRICE, Tree
from recursive_value import Law, routing

import freeze_guard as freeze
import score_guard as report


class TestGuardScore(unittest.TestCase):
    def test_population(self):
        rng = np.random.default_rng(9175)
        n = 81
        law = Law(np.arange(n) ** 2 % 13, rng.integers(0, 4, n), rng.integers(0, 4, n))
        grades = rng.random((n, 5, 4))
        table = utility(grades)
        w = sample_weights(law.actor)
        plan = ev.plan_for(freeze.rule(law, grades, "M"), "repriced")
        # Include paid reads even if the training optimum chooses to commit.
        branch = Tree(1, True, (Tree(5), Tree(5)))
        plan = (branch, *plan[1:])
        actions, bits = routing(plan)
        a = actions[law.b, law.z]
        k = bits[law.b, law.z]
        detail, mat = report.estimate(
            law, grades, plan, ev.draws(len(np.unique(law.actor)))[:100]
        )
        for regime, p in freeze.REGIMES.items():
            row = detail[regime]
            total = 0.0
            for b in range(4):
                mass = w[law.b == b].sum()
                h = 0.0
                for z in range(4):
                    inside = (law.b == b) & (law.z == z)
                    prob = w[inside].sum()
                    if not prob:
                        continue
                    value = 0.0
                    for i in np.flatnonzero(inside):
                        value += (
                            w[i] / prob * ((1 - p) * table[i, a[i]] + p * table[i, 0])
                        )
                    h += prob / mass * (value - value**2 - (1 - p) * PRICE * bits[b, z])
                total += mass * (h - h * h)
            self.assertAlmostEqual(row["J"], total, places=13)
            self.assertAlmostEqual(row["mean_bits"], (1 - p) * w @ k)
            self.assertAlmostEqual(
                row["mean_credits"],
                (1 - p) * sum(w[i] * MENU[j].cost for i, j in enumerate(a)),
            )
            q = actual(grades, a)
            r = grades[:, 0]
            np.testing.assert_allclose(row["quality"], w @ ((1 - p) * q + p * r))
            self.assertAlmostEqual(
                row["weakest"], w @ ((1 - p) * q.min(1) + p * r.min(1))
            )
        d = report.comparison(mat, mat, len(np.unique(law.actor)))
        for row in d.values():
            self.assertEqual(row["J"], 0.0)
            self.assertEqual(row["paired"], [0.0, 0.0])

    def test_guard_report(self):
        old = freeze.tg
        try:
            freeze.tg = SimpleNamespace(STEPS=1)
            row = {
                "index": 0,
                "online": 0.1,
                "offline": 0.2,
                "stress": 0.16,
                "supervised": 1.0,
                "initial_dot": -1.0,
                "projection": 1.0,
                "scale": 0.5,
                "acceptance": [[1.0, 0.2, 0.199], [0.5, 0.102, 0.201]],
            }
            doc = {
                "history": [row, dict(row, index=1)],
                "deviation": [0.0],
                "trial": "G",
                "parent": "",
                "weight": "",
                "cpu": 0.0,
                "wall": 0.0,
            }
            self.assertEqual(freeze.training_summary(doc, "G")["scales"], [0.5])
            row["acceptance"][0][2] = 0.201
            with self.assertRaises(ValueError):
                freeze.training_summary(doc, "G")
        finally:
            freeze.tg = old
