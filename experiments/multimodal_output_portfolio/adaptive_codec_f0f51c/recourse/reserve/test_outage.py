import unittest
from fractions import Fraction as Q

import numpy as np
from assessment import draws, nonlinear

from outage import curve, exact, isolate


class InterruptionTest(unittest.TestCase):
    def test_direct(self):
        rng = np.random.default_rng(6183)
        for n in (3, 17, 29):
            w = draws(n)[: n + 55]
            p = rng.random((n, 16))
            p[rng.random(p.shape) < 0.37] = 0.0
            p[:, -4:] = 0.0
            p /= p.sum(1, keepdims=True)
            s = rng.uniform(-0.06, 0.24, p.shape) * p
            now = rng.uniform(-0.06, 0.24, p.shape) * p
            c = p * rng.integers(0, 3, p.shape)
            a = curve((p, s, now, c), w)
            np.testing.assert_allclose(
                a[0], list(map(float, exact((p, s, now, c)))), atol=1e-15, rtol=0
            )
            for r in np.linspace(0, 1, 23):
                value = a @ np.array([r**i for i in range(5)])
                direct = nonlinear((p, s + r * (now - s), (1 - r) * c), w)
                np.testing.assert_allclose(value, direct, atol=3e-16, rtol=0)
                self.assertTrue(
                    (value + 1e-15 >= (1 - r) * a[:, 0] + r * a.sum(1)).all()
                )

    def test_roots(self):
        # (x-.125)^2 (x-.25) (x-.26) with all roots in a short range.
        p = np.polynomial.polynomial.polyfromroots(
            [Q(1, 8), Q(1, 8), Q(1, 4), Q(13, 50)]
        )
        d = isolate(p)
        self.assertEqual([r["multiplicity"] for r in d["cuts"]], [2, 1, 1])
        self.assertEqual(d["signs"], [1, 1, -1, 1])
        self.assertEqual(isolate([Q(0), Q(-1), Q(1)])["signs"], [-1])
        self.assertTrue(isolate([Q(0)] * 5)["identical"])
        self.assertEqual(isolate([Q(2)])["signs"], [1])


if __name__ == "__main__":
    unittest.main()
