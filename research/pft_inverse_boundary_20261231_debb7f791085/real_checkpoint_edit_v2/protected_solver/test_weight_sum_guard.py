"""One regression for finite weights whose global sum overflows."""
import unittest
import numpy as np
from protected_row import array_id, local_statistics


class WeightSumGuardTests(unittest.TestCase):
    def test_finite_weights_with_overflowing_sum_are_rejected(self):
        basis = np.ones((1, 1), dtype=np.float64)
        weights = np.array([1e308, 1e308], dtype=np.float64)
        original = weights.copy()
        self.assertTrue(np.isfinite(weights).all())
        context = dict(parent="fixed-parent", features="zero-features",
                       targets="zero-residual", protection="fixed-protection",
                       basis=array_id(basis))
        with self.assertRaisesRegex(ValueError, "Nonfinite global weight sum"):
            local_statistics(basis, np.zeros((1, 2)), np.zeros((1, 2)), weights,
                             ["sample-a", "sample-b"], context, "worker")
        np.testing.assert_array_equal(weights, original)
