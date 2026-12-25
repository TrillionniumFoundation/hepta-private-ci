"""Small exact checks for causality, switches and convex mixture ceilings."""
from fractions import Fraction as F
from itertools import product
import unittest

from capacity import oracle_switches, two_parent_limit
from swap import BASE, Q, Step, panel, track


class Swaps(unittest.TestCase):
    def test_tradeoff(self):
        cases = [(F(-2), F(1)), (F(3), F(-1)), (F(-1), F(-2))]
        result = two_parent_limit(cases)
        self.assertEqual(F(result["exact"]), F(1, 7))
        self.assertFalse(two_parent_limit([(F(0), F(0))])["positive"])

    def test_switch_cost(self):
        rows = [([0, 3, 7, 1, 8, 2, 5], y) for y in (0, 3, 7, 0)]
        costs = [(sum(abs(r[i]-y) for (r, y), i in zip(rows, path, strict=True)),
                  sum(i != j for i, j in zip(path, path[1:])))
                 for path in product(range(7), repeat=len(rows))]
        for threshold in range(20):
            want = min((k for c, k in costs if c < threshold), default=None)
            self.assertEqual(oracle_switches(rows, threshold), want)

    def test_output_cannot_use_current_feedback(self):
        data = [1, -3, -1, 4, 8, 2, 3, 6, 7, 1, -1, 4]
        for k in range(3, len(data)):
            left = list(panel(data[:k+1], 2, Step()))
            right = list(panel(data[:k]+[3*Q], 2, Step()))
            self.assertEqual(left[-1][0], right[-1][0])
            self.assertEqual(track(left, 0, BASE, Step())[2], track(right, 0, BASE, Step())[2])
