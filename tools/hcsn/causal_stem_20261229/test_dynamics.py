"""Analytic cross-checks for the causal stem. SciPy is test-only."""
import math
import unittest

import numpy as np
from scipy.linalg import expm

if __package__:
    from .stem import Q, law, step, word
else:
    from stem import Q, law, step, word


def oracle(drive, clock):
    # Direct 3x3 augmented linear ODE exponential, independent of blend.
    u = 0.825 - float(drive)
    x = max(0., u)
    call = ((1 - math.exp(-x))**2 * (
        (469/2474)*(2 + math.exp(-x))
        + (2944/11133)*(3 + 2*math.exp(-x) + math.exp(-2*x))
    ) + (640/3711) * (x * math.exp(-4*x) - 1 + math.exp(-x)))
    put = (1+3*x)*math.exp(-3*x)
    f = ((5/8 + x/2)*math.exp(-2*x) if u >= 0
         else 1 - (3/8)*math.exp(2*u))
    dt = .05 + .95/(1 + math.exp(-min(50, max(-50, float(clock)))))
    aug = np.array([[-.75, 3*f/16, 3*(3*call+9*put)/64],
                    [0., -.5-f, .5], [0., 0., 0.]])
    m = expm(dt * aug)
    return m[0, 0], m[0, 1], m[0, 2], m[1, 1], m[1, 2]


class FlowTests(unittest.TestCase):
    def test_affine_flow_matches_matrix_exponential(self):
        from scipy.optimize import brentq
        root = brentq(lambda x: (.625 + .5*x)*math.exp(-2*x) - .25, 0, 5)
        corners = (-8., -.25, .825, .825 + 1e-7, .825 - 1e-7, 6.,
                   .825 - root, .825 - root - 1e-9, .825 - root + 1e-9)
        for drive in corners:
            for clock in (-52., -2., 0., 3., 52.):
                with self.subTest(drive=drive, clock=clock):
                    expected = oracle(drive, clock)
                    for dtype, atol in [(np.float64, 3e-14), (np.float32, 4e-7)]:
                        got = law(dtype(drive), dtype(clock))
                        np.testing.assert_allclose(got, expected, rtol=0., atol=atol)

    def test_same_coefficients_q24_error_and_invariance(self):
        rng = np.random.default_rng(88121)
        b, a = rng.uniform(size=(2, 256))
        bq, aq = word(b), word(a)
        for _ in range(256):
            drive, clock = rng.uniform(-7., 7., (2, 256))
            db, g, rb, da, ra = law(drive, clock)
            self.assertLessEqual(np.max(np.maximum(db + g, da)), .976)
            b, a = db*b + g*a + rb, da*a + ra
            coeff = tuple(word(v) for v in (db, g, rb, da, ra))
            bq, aq = step(coeff, bq, aq)
            self.assertGreaterEqual(min(bq.min(), aq.min()), 0)
            self.assertLessEqual(max(bq.max(), aq.max()), Q)
            self.assertLessEqual(max(abs(bq/Q-b).max(), abs(aq/Q-a).max()), 4/(Q*.024))


if __name__ == "__main__":
    unittest.main()
