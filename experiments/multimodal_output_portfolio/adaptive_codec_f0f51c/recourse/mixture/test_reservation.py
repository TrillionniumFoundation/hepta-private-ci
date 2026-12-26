import unittest
from fractions import Fraction as F

import numpy as np
from policy_tree import AT, MENU, PRICE

from exact import Market, optimize
from reservation import active, audit, frontier, intercepts, threshold


class Boundary(unittest.TestCase):
    def test_pure_conflict(self):
        val = np.zeros((4, len(MENU)))
        left, right = AT[(1,)][:2]
        val[::2, left] = 0.25
        val[1::2, right] = 0.25
        # Deterministic commit yields 3/32. Private commit mixes to 7/64.
        row, all_values = audit([1] * 4, val)
        self.assertEqual(all_values["commit"], F(3, 32))
        self.assertEqual(all_values["private"], F(7, 64))
        self.assertEqual(row["deterministic_price"], 3 / 32)
        self.assertEqual(row["private_price"], 3 / 32)
        self.assertEqual(row["oracle_gap"], 3 / 32)
        self.assertEqual(row["unavailable_information"], 0)
        self.assertEqual(row["paid_gain"], 3 / 32 - PRICE)

    def test_causal_gap(self):
        val = np.zeros((4, len(MENU)))
        left, right = AT[(1,)][:2]
        val[:2, left] = 0.25
        val[2:, right] = 0.25
        row, _ = audit([1] * 4, val)
        self.assertEqual(row["oracle_gap"], 3 / 32)
        self.assertEqual(row["free_gain"], 0)
        self.assertEqual(row["private_price"], 0)
        self.assertEqual(row["deterministic_price"], 0)

    def test_weak_dominance(self):
        val = np.zeros((4, len(MENU)))
        val[:, 0] = 0.23
        for p in ([1, 0, 0, 0], [1, 3, 7, 13]):
            row, _ = audit(p, val)
            self.assertEqual(row["free_gain"], 0)
            self.assertEqual(row["private_price"], 0)
            self.assertEqual(row["oracle_gap"], 0)

    def test_price_curve(self):
        rng = np.random.default_rng(47261)
        difference = []
        for _ in range(18):
            q = rng.integers(-3, 13, (4, len(MENU))) / 64
            p = rng.integers(1, 32, 4)
            m = Market(p, q, "commit")
            _, base, _ = optimize(m)
            lines = frontier(intercepts(m), m.p)
            tangent = frontier(intercepts(m, base.q), m.p)
            a, b = threshold(lines), threshold(tangent)
            difference.append(a != b)
            for fee in (0, F(1, 64), F(1, 16)):
                full = Market(p, q, "flex", price=fee)
                det, mix, _ = optimize(full)
                self.assertEqual(det.h, active(lines, fee))
                self.assertEqual(det.h > lines[0], fee < a)
                self.assertEqual(mix.h > base.h, fee < b)
        self.assertTrue(any(difference))


if __name__ == "__main__":
    unittest.main()
