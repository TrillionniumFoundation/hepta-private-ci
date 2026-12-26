from fractions import Fraction as F
from itertools import product
import json
import os
from pathlib import Path
import unittest

from .envelope import corners, enumerate_rules, guarantees
from .grid import report


class RobustRule(unittest.TestCase):
    def test_bruteforce_independent_fraction_check(self):
        a, b, q = F(7, 11), F(-3, 5), F(19, 61)
        for h, p, f, d in product((0, F(7, 13), 1), (F(5, 8), 1),
                                  (0, F(1, 3)), (0, F(1, 13), F(1, 3))):
            args = a, b, q, h, p, f, d
            table = list(corners(*args))
            for n in (1, 3, 8):
                values = {(i, j): min((i*x+j*y)/n for x, y in table)
                          for i, j in product(range(n+1), repeat=2)}
                free, paid = enumerate_rules(*args, intervals=n)
                self.assertEqual(free, max(values[i, i] for i in range(n+1)))
                self.assertEqual(paid, max(values.values()))
                for c in (0, F(1, 101)):
                    rule, optimum = guarantees(*args, c)
                    self.assertEqual(optimum, max(free, paid-c))
                    self.assertEqual(optimum, {"off": 0, "blind": values[n, n],
                                               "bit": values[n, 0]-c}[rule])

    def test_edges(self):
        args = 1, -1, F(1, 2)
        self.assertEqual(guarantees(*args, F(1, 2), 1, 0, 0, 0), ("bit", F(1, 4)))
        self.assertEqual(guarantees(*args, F(1, 2), 1, 0, 0, F(1, 4)), ("off", 0))
        self.assertEqual(guarantees(*args, 1, 1, 0, 0, 0), ("off", 0))
        self.assertEqual(guarantees(*args, 0, 1, 0, 0, 0), ("blind", F(1, 2)))
        self.assertRaises(TypeError, guarantees, *args, .5, 1, 0, 0, 0)
        self.assertRaises(ValueError, guarantees, *args, 0, 0, 1, 0, 0)
        self.assertRaises(ValueError, guarantees, *args, 0, 1, 0, 0, -1)
        self.assertRaises(ValueError, enumerate_rules, *args, 0, 1, 0, 0, 0)

    def test_selection_bias(self):
        # Positive marginal effect, yet the bit selects only harmful cases.
        outcomes = [(1, -1), (0, 3)]
        prior = sum(v for z, v in outcomes)/2
        self.assertEqual(prior, 1)
        self.assertEqual(sum(z*v for z, v in outcomes)/2, -.5)

    def test_different_law_each_step(self):
        # Endpoint-specific gains are both one, step-wise switches can lose.
        payoff = lambda i, j: 1 if i == j else -2
        self.assertEqual({payoff(i, i) for i in (0, 1)}, {1})
        self.assertEqual(sum(payoff(i, j) for i, j in product((0, 1), repeat=2))/4, -.5)

    @unittest.skipUnless(os.environ.get("HEPTA_MIXTURE_REPO"), "two pinned Git blobs required")
    def test_study(self):
        expected = json.loads(Path(__file__).with_name("results.json").read_bytes())
        self.assertEqual(report(os.environ["HEPTA_MIXTURE_REPO"]), expected)
