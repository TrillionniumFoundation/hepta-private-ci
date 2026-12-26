from itertools import combinations
import unittest

from .summary import breakeven


class Price(unittest.TestCase):
    def test_unknown_relaunches(self):
        costs = [8, 2, 1, 6]
        for budget in range(-1, 20):
            value = breakeven([budget, 0, 0, 0], costs)
            good = [k for k in range(len(costs)+1) if
                    all(sum(items) < budget for items in combinations(costs, k))]
            self.assertEqual(value["any_strict_max_count"], max(good, default=None))
            self.assertEqual(value["uniform_threshold"], budget/17)
