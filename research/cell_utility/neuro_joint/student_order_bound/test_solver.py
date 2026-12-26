from fractions import Fraction as F
from hashlib import sha256
import json
import unittest

from . import solver as s, verify


class Schedules(unittest.TestCase):
    def test_prices(self):
        self.assertEqual(s.means((2, 1, 1)), (F(11, 4), F(7, 4)))
        self.assertEqual(s.means((3, 1)), (F(13, 4), F(5, 4)))
        self.assertEqual(s.means((1, 2, 1)), (F(11, 4), F(2)))
        self.assertEqual(set(s.cut_points()), {"1/3", "1", "3"})
        with self.assertRaises(ArithmeticError):
            s.dynamic(4, 5, F(2))

    def test_intermediate(self):
        for n in range(1, 8):
            for q in (F(1, 20), F(2, 3), F(7, 4), F(20)):
                for b in range(1, n+1):
                    best, target = s.optima(n, b, q)
                    for fn in (s.dynamic, s.marginal):
                        plan, score = fn(n, b, q)
                        self.assertEqual(score, target)
                        self.assertIn(list(plan), best)

    def test_nonuniform_prior(self):
        probs = [F(7,10), F(1,10), F(1,10), F(1,10)]
        self.assertEqual(sum(probs), 1)
        sequential = sum(i*p for i, p in enumerate(probs, start=1))
        self.assertEqual(sequential, F(8, 5))
        self.assertLess(sequential, s.dynamic(4, 4, F(0))[1])

    def test_integrity(self):
        x = json.loads((verify.HERE/"proof.json").read_bytes())
        self.assertEqual(x["pairs"], 14560)
        self.assertEqual(x["exhaustive"], 385)
        self.assertEqual(x["switches"], s.cut_points())
        for name, stamp in x["sources"].items():
            self.assertEqual(sha256((verify.HERE/name).read_bytes()).hexdigest(), stamp)
