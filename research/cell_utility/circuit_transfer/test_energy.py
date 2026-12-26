from fractions import Fraction as Q
import unittest

import numpy as np

from energy import D, DEN, check, leverage, pair_upper, partition
from wire_codec import F, STEP


def exact(z, v, n):
    # Invert 4I+n vv' by one rank-one update in rational arithmetic.
    z, v = [np.asarray(s, dtype=object) for s in (z, v)]
    return Q(int(z@z), 4)-Q(n*int(z@v)**2, 4*(4+n*int(v@v)))


class TestEnergy(unittest.TestCase):
    def test_rational_upper(self):
        rng = np.random.default_rng(6512)
        for n in (0, 1, 2, 257, 3133, 65536):
            v = rng.integers(2, size=D)
            g = n*np.outer(v, v)
            rows = rng.integers(2, size=(50, D))
            for x, upper in zip(rows, leverage(g, rows)):
                self.assertGreaterEqual(Q(int(upper), DEN), exact(x, v, n))
            r = rng.integers(-10**11, 10**11, size=(D, 5))
            c = pair_upper(g, r)
            for i, j in np.ndindex(c.shape):
                self.assertGreaterEqual(Q(c[i, j], 4), exact(r[:, i]-r[:, j], v, n))

    def test_decision(self):
        rng = np.random.default_rng(7575)
        examples = np.zeros((1, D), np.int64)
        examples[0, -1] = 1
        passed, mistakes = 0, 0
        for n in (1, 3, 9, 201, 1001):
            g = n*(examples.T@examples)
            y = np.zeros((D, 2), np.int64)
            y[-1] = [n//2, n-n//2]
            ref = np.zeros_like(y)
            ref[-1] = [round(Q((F//STEP)*int(v), n+4)) for v in y[-1]]
            for noise in (0., 1e-6, .001, .1):
                model = y/(n+4.)+rng.normal(0, noise, y.shape)
                if noise == .1:
                    model[-1] = [0.95, 0.05]
                q, t, r2, b, p = partition({0: (g, y)}, 0, 0, model[None])
                out = check(examples, q[0], t[0], r2, b, p, leverage(g, examples), ref)
                passed += out["paired"]
                mistakes += out["changed"]
                self.assertLessEqual(out["paired"]+out["changed"], 1)
        self.assertGreaterEqual(passed, 10)
        self.assertGreaterEqual(mistakes, 5)
