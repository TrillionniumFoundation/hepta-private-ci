from decimal import Decimal, localcontext
from fractions import Fraction as Q
from itertools import product
import unittest

import numpy as np

from track import RULES, ballot, blend, guarantee, log_upper, path


class Routing(unittest.TestCase):
    def test_log_bound(self):
        with localcontext() as ctx:
            ctx.prec = 75
            for n in range(1, 25):
                for d in range(1, n+1):
                    r = log_upper(n, d)
                    e = Decimal(r.numerator)/Decimal(r.denominator)-(Decimal(n)/d).ln()
                    self.assertGreaterEqual(e, 0)
                    self.assertLess(e, Decimal("1e-15"))
        with self.assertRaises(ValueError):
            log_upper(1, 2)

    def test_future_invariance(self):
        logits = np.tile(np.eye(2, dtype=np.int64), (7, 1, 1))
        history = {}
        for seq in product(range(2), repeat=7):
            methods, probabilities, info = path(logits, [12, 12], seq)
            self.assertEqual(info["multiplications_once"], 10)
            self.assertEqual(info["multiplications_full"], 14)
            weights = [12, 12]
            for j, y in enumerate(seq):
                key = seq[:j]
                choices = [methods[k][j] for k in RULES]
                self.assertEqual(history.setdefault(key, choices), choices)
                self.assertEqual(probabilities[j], Q(weights[y], sum(weights)))
                weights[y] *= 2
            self.assertEqual(len(set(methods["once"][3:])), 1)
        self.assertEqual(len(history), 127)

    def test_arithmetic(self):
        logits = np.array([[-27, 13, 9], [7, -12, 8]], np.int64)
        for n in (0, 1, 29, 128, 500):
            weights = [19 << n, 17 << n]
            ref = [sum(int(v)*w for v, w in zip(c, weights)) for c in logits.T]
            self.assertEqual(blend(logits, weights), ref.index(max(ref)))
        self.assertEqual(ballot([0, 2, 2], [12, 9, 3], 3), 0)
        with self.assertRaises(ValueError):
            guarantee([1, 1], [1, 2], 1, Q(1, 2), Q(1))
        with self.assertRaises(ValueError):
            guarantee([1, 1], [1, 3], 2, Q(1, 2), Q(1, 2))

    def test_constant_expert(self):
        logits = np.tile(np.eye(2, dtype=np.int64), (120, 1, 1))
        methods, p, info = path(logits, [23, 1], [1]*120)
        self.assertTrue(info["bound_shorter"])
        self.assertEqual(p[0], Q(1, 24))
        self.assertEqual(methods["track_vote"][:6], [0]*5+[1])
        self.assertEqual(methods["once"], [0]*120)
        self.assertLess(sum(1-v for v in p), 2*log_upper(24, 1))
