import unittest
from fractions import Fraction as F

import numpy as np
from policy_tree import AT, MENU, PRICE, lookup
from recursive_value import ERROR, Table, solve

from exact import Market, global_value, linear_system, optimize


def opposite():
    q = np.zeros((4, len(MENU)))
    q[:2, AT[(1,)][0]] = 0.25
    q[2:, AT[(2,)][0]] = 0.25
    return q


class Exact(unittest.TestCase):
    def test_analytic_case(self):
        for mode in ("commit", "one", "flex"):
            m = Market([1] * 4, opposite(), mode)
            base, result, gaps = optimize(m)
            self.assertEqual(base.h, F(3, 32))
            self.assertEqual(result.weight, (F(1, 2),) * 2)
            self.assertEqual(result.h, F(7, 64))
            self.assertEqual(result.q, (F(1, 8),) * 4)
            self.assertEqual(result.n, 0)
            self.assertEqual(gaps, (F(1, 16), 0))
            # If the draw is revealed inside the conditional mean, no benefit.
            public = sum(
                w * m.mix((t,), (F(1),)).h
                for w, t in zip(result.weight, result.support, strict=True)
            )
            self.assertEqual(public, base.h)

    def test_basis(self):
        q = np.zeros((4, len(MENU)))
        q[np.arange(4), np.arange(4)] = 0.25
        a, b, g = optimize(Market([1] * 4, q, "commit"))
        self.assertEqual(len(b.support), 4)
        self.assertEqual(b.weight, (F(1, 4),) * 4)
        self.assertEqual(b.h, F(15, 256))
        self.assertEqual(a.h, F(3, 64))
        self.assertEqual(g[-1], 0)
        self.assertIsNone(linear_system([[F(2), F(1)], [F(4), F(2)]], [F(2), F(3)]))

    def test_paid_feedback(self):
        q = np.zeros((4, len(MENU)))
        for i in range(4):
            q[i, AT[(1, 2)][i]] = 0.25
        p = [1, 1, 1, 1]
        _, a, _ = optimize(Market(p, q, "commit"))
        _, b, _ = optimize(Market(p, q, "flex"))
        self.assertEqual(b.h, F(3, 16) - 2 * F(PRICE))
        self.assertEqual(b.n, 2)
        self.assertGreater(b.h, a.h)
        j, n = lookup(b.support[0].tree)
        np.testing.assert_array_equal(j, AT[(1, 2)][:4])
        np.testing.assert_array_equal(n, 2)

    def test_degeneracies(self):
        q = opposite()
        for p in ([2, 0, 0, 0], [1, 0, 7, 0]):
            for chi in (0, 1):
                a, b, g = optimize(Market(p, q, chi=chi, price=0))
                self.assertEqual(a, b)
                self.assertEqual(g, (0,))
        for p in ([0] * 4, [1, 2, -1, 1], [1] * 3):
            with self.assertRaises(ValueError):
                Market(p, q)
        with self.assertRaises(ValueError):
            Market([1] * 4, q + 1)
        with self.assertRaises(ValueError):
            Market([1] * 4, q, "bad")

    def test_equal_linear_and_dynamic_bounds(self):
        rng = np.random.default_rng(151)
        p = rng.uniform(1, 10, (4, 4))
        q = rng.uniform(-0.071, 0.25, (4, 4, 99))
        table = Table(p / p.sum(), q)
        for chi in (0.0, 1.0):
            d, r, roots = global_value(table, "flex", chi=chi)
            ref, _ = solve(table, "flex", chi=chi)
            self.assertIsInstance(r, F)
            self.assertLessEqual(abs(float(d) - ref), ERROR)
            self.assertGreaterEqual(r, d)
            self.assertTrue(all(block[-1][-1] == 0 for block in roots))
            if chi == 0:
                self.assertEqual(d, r)


if __name__ == "__main__":
    unittest.main()
