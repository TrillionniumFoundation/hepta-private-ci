from fractions import Fraction
import importlib.util
import math
from pathlib import Path
import unittest


specification = importlib.util.spec_from_file_location("fresh_stats_tested", Path(__file__).with_name("statistics.py"))
statistics = importlib.util.module_from_spec(specification)
specification.loader.exec_module(statistics)


class StatisticalBounds(unittest.TestCase):
    def test_hoeffding_constant_covers_union_family(self):
        lower_exponential = sum((Fraction(8 ** degree, math.factorial(degree)) for degree in range(21)), Fraction())
        self.assertGreater(lower_exponential, Fraction(96, 1) / Fraction(1, 20))
        radius = statistics.upward_root(Fraction(1, 128))
        self.assertGreaterEqual(radius * radius, Fraction(1, 128))
        self.assertLess(float(radius), 0.088388347648319)

    def test_exact_budget_boundary(self):
        baseline = {"mean": Fraction(1, 3), "pooled_CVaR95": Fraction(2), "calls": Fraction(4), "J": Fraction(-1)}
        candidate = dict(baseline, J=Fraction(-1) + Fraction(1, 1 << 100))
        self.assertTrue(all(statistics.budget(candidate, baseline).values()))
        candidate["mean"] -= Fraction(1, 1 << 100)
        self.assertFalse(statistics.budget(candidate, baseline)["mean"])


if __name__ == "__main__":
    unittest.main()
