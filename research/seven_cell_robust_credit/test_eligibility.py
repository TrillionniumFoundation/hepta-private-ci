"""Regressions shared by the analytical, fixed-point and decision paths."""
from fractions import Fraction
import os
from pathlib import Path
import unittest

import numpy as np

from check_trace import link
from eligibility import BASE, Q, bounds, continuous, losses, select, validated
from rounding import compare, scalar
from time_family import grid, moments


class Eligibility(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old = link(Path(os.environ["TEMPORAL_LIBRARY"]))
        cls.fused = scalar(Path(os.environ["ELIGIBILITY_LIBRARY"]))
        cls.raw = Path(os.environ["RDATA_DIR"])

    def test_constant_abstains(self):
        series = [Q]*20
        self.assertEqual(moments(series), BASE)
        for arr in continuous(series):
            np.testing.assert_array_equal(arr, 0.)
        row = select(series, 8, 14, self.old)
        for proposal, adopted in row["decisions"].values():
            self.assertEqual((proposal, adopted), (BASE, BASE))

    def test_exact_counterexample(self):
        seq, _ = validated(self.raw, "CO2")
        _, bad, _ = compare(seq[:9], 32, self.old, self.fused)
        self.assertEqual([row[:2] for row in bad], [[8, 32]])
        self.assertGreater(bad[0][2], bad[0][3])
        self.assertLess(bad[0][2], bounds(32)[1])

    def test_grid_against_machine_code(self):
        seq = [-4*Q, 4*Q, -1, 1, 0, 1023, -321, 4*Q]
        actual = grid(seq, 3).tolist()
        self.assertEqual(actual, [losses(seq, 3, m, self.old) for m in range(32, 993)])

    def test_future_cannot_select(self):
        seq, info = validated(self.raw, "Nile")
        a, b = info["a"], info["b"]
        first = select(seq, a, b, self.old)
        self.assertEqual(first, select(seq[:b], a, b, self.old))
        self.assertEqual(first, select(seq[:b]+[4*Q]*len(seq[b:]), a, b, self.old))

    def test_moment_endpoints_and_interior(self):
        self.assertEqual(moments([1, 2, 3, 4]), 32)
        self.assertEqual(moments([1, -1, 1, -1]), 992)
        # First differences (2,0,-1,1) give E[d²]=3/2 and E[d_t*d_prev]=-1/3.
        m = moments([1, 3, 3, 2, 3])
        q, r = Fraction(5, 6), Fraction(1, 3)
        def derivative_sign(n):
            a = Fraction(n, 2048)
            return a*q-(1-a)**2*r
        self.assertTrue(32 < m < 992)
        self.assertLess(derivative_sign(2*m-1), 0)
        self.assertGreaterEqual(derivative_sign(2*m+1), 0)


if __name__ == "__main__":
    unittest.main()
