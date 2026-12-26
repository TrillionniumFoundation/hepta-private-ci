"""Unconstrained enumeration, analytic admissibility and simulation must agree."""
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import product
import unittest

from .limits import limits, prefix, random_order, witness
from .policy import Monitor


def direct(choices, caps):
    false = hits = blocked_false = blocked_hit = 0
    for outcome, cap in zip(choices, caps, strict=True):
        if outcome is not None:
            if false < cap:
                false += not outcome
                hits += outcome
            else:
                blocked_false += not outcome
                blocked_hit += outcome
        yield false, hits, blocked_false, blocked_hit


class Limits(unittest.TestCase):
    def test_all_short_paths(self):
        for t in range(9):
            for d in (1, 2, 3, 5, 9):
                cap = tuple(1+i//d for i in range(t))
                families = defaultdict(Counter)
                for path in product((None, False, True), repeat=t):
                    steps = prefix(path, cap)
                    self.assertEqual(steps, list(direct(path, cap)))
                    f, k = steps[-1][:2] if steps else (0, 0)
                    families[path.count(True), path.count(False)][f, k] += 1
                for (h, z), values in families.items():
                    support = limits(t, h, z, d)
                    self.assertEqual(set(values), {(f, k) for f, (lo, hi) in support.items()
                                                  for k in range(lo, hi+1)})
                    moments = random_order(t, h, z, d)
                    self.assertEqual(set(moments), set(support))
                    for f, (mass, mean) in moments.items():
                        amount = sum(n for (j, _), n in values.items() if j == f)
                        good = sum(k*n for (j, k), n in values.items() if j == f)
                        self.assertEqual(mass, Fraction(amount, values.total()))
                        self.assertEqual(mean, Fraction(good, amount))

    def test_construction(self):
        for t in (*range(11), 160):
            for d in (1, 2, 8, 16, 32):
                for h in range(0, t+1, 11 if t > 10 else 1):
                    for z in range(0, t+1-h, 9 if t > 10 else 1):
                        for f, (low, high) in limits(t, h, z, d).items():
                            for hits in {low, (high+low)//2, high}:
                                path = witness(t, h, z, d, f, hits)
                                self.assertEqual((path.count(True), path.count(False)), (h, z))
                                steps = prefix(path, (1+i//d for i in range(t)))
                                self.assertEqual(steps[-1] if steps else (0,)*4, (f, hits, z-f, h-hits))

    def test_live_prefix(self):
        for path in product((None, False, True), repeat=6):
            for d in (1, 3, 8):
                steps = prefix(path, (1+i//d for i in range(len(path))))
                monitor = Monitor("first", d)
                for value, result in zip(path, steps, strict=True):
                    monitor.open()
                    if value is not None:
                        monitor.propose((13, 4))
                        monitor.update((value, not value))
                    row = monitor.count
                    self.assertEqual(result, (row["false"], row["hits"],
                                              row["blocked"]-row["blocked_hit"], row["blocked_hit"]))

    def test_edges(self):
        for path in product((None, False, True), repeat=5):
            for caps in ((0, 0, 0, 0, 0), (2,)*5, (0, 0, 1, 1, 4), (4, 4, 4, 4, 4)):
                self.assertEqual(prefix(path, caps), list(direct(path, caps)))
        with self.assertRaises(ValueError):
            prefix([True, False], [2, 1])
        with self.assertRaises(ValueError):
            limits(10, 6, 5, 2)
        with self.assertRaises(ValueError):
            witness(160, 159, 1, 16, 1, 143)
        tight = limits(160, 159, 1, 16)
        self.assertEqual(tight, {1: (144, 159)})
        self.assertEqual(limits(160, 150, 10, 16)[10], (0, 150))
