"""Exact affine checks on ties, subnormals, ordinary states and invalid masks."""
from fractions import Fraction
import unittest

import numpy as np

from .encoder import External40, Q, identity
from .guard import L, CheckedACT, checked_rankings, exact_vector, rank, upper_norm


class TestGuard(unittest.TestCase):
    def setUp(self):
        self.w = np.zeros((4, 1024), np.float32)
        self.b = np.zeros(4, np.float32)
        self.x = np.zeros((1, 1024), np.float32)
        self.z = np.zeros((1, 40), "<i8")
        self.legal = np.ones((1, 4), bool)

    def test_norm_and_exact_scaling(self):
        tiny = np.nextafter(np.float32(0), np.float32(1))
        row = np.array([0., -0., tiny, -tiny, 1., -.75, 2.25, 2.**100], np.float32)
        self.assertEqual(exact_vector(row), [0, 0, 1, -1, L, -3*L//4, 9*L//4, L << 100])
        self.assertEqual(upper_norm([0, 0]), 0)
        self.assertEqual(upper_norm([3, -4]), 5)
        self.assertEqual(upper_norm([1, 1]), 2)

    def test_exact_reference(self):
        rng = np.random.default_rng(6043)
        w = rng.uniform(-1., 1., self.w.shape).astype("f4")
        h = rng.uniform(-1., 1., self.x.shape[1]).astype("f4")
        b = rng.uniform(-1., 1., 4).astype("f4")
        scores = CheckedACT(w, b, [1.]*4).exact(exact_vector(h))
        for j, row in enumerate(w):
            ref = sum(Fraction(float(t))*Fraction(float(z)) for t, z in zip(row, h))
            self.assertEqual(Fraction(scores[j], L*L), ref+Fraction(float(b[j])))

    def test_subnormal_fallback(self):
        self.b[2] = np.nextafter(np.float32(0), np.float32(1))
        a = CheckedACT(self.w, self.b, [1.]*4)
        self.assertEqual(a._compare(self.x, self.z, self.legal), [(0, False, 3)])
        self.legal[0, 2] = False
        self.assertEqual(a._compare(self.x, self.z, self.legal), [(0, False, 0)])
        self.legal.fill(False)
        self.assertEqual(a._compare(self.x, self.z, self.legal, True), [(0, True, 0)])

    def test_ties_and_order(self):
        self.assertEqual(rank([1, 1, 1, 1], [False, True, True, True]), 2)
        self.assertEqual(rank([0, 0, 0, 0], [True]*4), 0)
        self.assertEqual(rank([-1, 2, 4, 4], [True]*4), 3)

    def test_invalid_inputs(self):
        a = CheckedACT(self.w, self.b, [1.]*4)
        with self.assertRaises(ValueError):
            a._compare(self.x, self.z, self.legal.astype("u1"))
        with self.assertRaises(ValueError):
            a._compare(self.x, self.z[:, :-1], self.legal)
        with self.assertRaises(ValueError):
            a._compare(self.x.astype(float), self.z, self.legal)
        with self.assertRaises(ValueError):
            checked_rankings(External40(2048, identity(1)), None, self.x, self.w,
                             self.b, [1.]*4, self.legal)
        self.w[0, 1] = np.nan
        with self.assertRaises(ValueError):
            CheckedACT(self.w, self.b, [1.]*4)

    def test_wrong_projection_detected_by_audit(self):
        # Internal helper only. The public path computes z itself.
        a = CheckedACT(self.w, self.b, [1.]*4)
        self.z[0, 12] = 2*Q
        with self.assertRaises(ValueError):
            a._compare(self.x, self.z, self.legal, True)


if __name__ == "__main__":
    unittest.main()
