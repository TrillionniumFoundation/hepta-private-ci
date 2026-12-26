from fractions import Fraction
from types import SimpleNamespace
import unittest

import numpy as np
import projection as p
import projection_ray as r
import teachers as tr


class Ray(unittest.TestCase):
    def test_line_bounds(self):
        rng = np.random.default_rng(526)
        for _ in range(100):
            b, v = rng.integers(-4, 5, (2, 12, 5))
            labels = rng.integers(0, 5, 12)
            lo, hi = r.bounds(b, v, labels, 25, unit=7, scale=1)
            for j in range(26):
                expected = (7*b + j*v).argmax(1) == labels
                np.testing.assert_array_equal((lo <= j) & (hi >= j), expected)
        self.assertRaises(ValueError, r.bounds, b*1.e16, v, labels, 64)

    def test_sweep(self):
        rng = np.random.default_rng(6)
        for _ in range(200):
            low, high = rng.integers(0, 14, (2, 20))
            mass = rng.integers(1, 40, 13).tolist()
            cap = int(rng.integers(2, 8))
            out = r.pick((low[:13], high[:13]), (low[13:], high[13:]), mass, 13, 5, cap)
            choices = []
            for j in range(14):
                ok = (low <= j) & (high >= j)
                changes = int(7-ok[13:].sum())
                if changes <= cap:
                    choices.append((-int(ok[:13] @ mass), changes, abs(j-5), j))
            if not choices:
                self.assertIsNone(out)
            else:
                f, n, _, j = min(choices)
                self.assertEqual((out["grid"], out["changed"], out["fraction"], out["eligible"]),
                                 (j, n, str(Fraction(-f, sum(mass))), len(choices)))

    def test_weights(self):
        study = SimpleNamespace(cluster={"x": 1, "y": 1, "z": 4})
        seq = [SimpleNamespace(source=k, y=1) for k in "xyyyzzzzz"]
        mass = r.weights(study, seq)
        for i in range(len(seq)):
            scores = tr.metric(study, seq, [int(j == i) for j in range(len(seq))])
            self.assertEqual(Fraction(mass[i], sum(mass)), tr.mean(scores))

    def test_matched(self):
        rng = np.random.default_rng(26)
        x, h = rng.normal(size=(64, 15)), rng.normal(size=(64, 12))
        a = p.Batch.raw(x, h, rng.integers(0, 8, 64))
        u, z = rng.normal(size=(8, 12)), rng.normal(size=(28, 15))
        for penalty, reg in p.GRIDS["direct"]:
            v = p.direct(a, u, z, penalty, reg)
            left, slope = r.contrast(a, u, z, penalty, reg)
            np.testing.assert_allclose(left+2*slope, v, atol=1.e-11)
            info, gd, cg = r.matched_objective(a, z, p.targets(a, u), penalty, reg, v)
            np.testing.assert_allclose(cg, v, atol=1.e-11)
            self.assertLess(info["direct"]["gradient"], 1.e-10)
            self.assertLess(np.linalg.norm(gd-v), np.linalg.norm(v))
