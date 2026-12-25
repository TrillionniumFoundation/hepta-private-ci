"""Synthetic checks of physical-unit fitting and fixed factorial attribution."""
from fractions import Fraction
import unittest

import numpy as np

from adapter import Q
from metro_analysis import FACTORS, condition, contrasts, integer_reference, measures, weighted_ridge


class MetroAnalysisTests(unittest.TestCase):
    def test_weighted_normalized_fit_matches_augmented_physical_unit_least_squares(self):
        x = np.array([[-.9, .1], [-.5, .3], [.2, -.6], [.7, .8], [.8, -.2]])
        center = np.array([10., 11., 9., 12., 8.])
        scale = np.array([.5, 1., 2., .75, 1.5])
        target = center[:, None] + scale[:, None] * np.array([[.3, .1], [.2, .4], [.8, -.1], [.1, .6], [.2, .7]])
        variance = np.array([.3, .7])
        actual, _ = weighted_ridge(x, center, scale, target, variance)
        augmented = np.column_stack((x, np.ones(len(x))))
        ridge_rows = np.column_stack((np.eye(x.shape[1]), np.zeros(x.shape[1])))
        for h in range(2):
            physical_design = scale[:, None] * augmented / np.sqrt(variance[h])
            physical_target = (target[:, h] - center) / np.sqrt(variance[h])
            expected = np.linalg.lstsq(np.vstack((physical_design, ridge_rows)),
                                      np.r_[physical_target, np.zeros(x.shape[1])], rcond=None)[0]
            np.testing.assert_allclose(actual[h], expected, rtol=1e-12, atol=1e-12)

    def test_factorial_effects_keep_prespecified_interactions(self):
        scores = {}
        for s, n, p, c in FACTORS:
            loss = 10 + 2 * s + 3 * n + 5 * p + 7 * c + .5 * s * n + .75 * n * p + 1.25 * p * c
            scores[condition((s, n, p, c))] = {"normalized_mse": loss}
        result = contrasts(scores)
        self.assertEqual(result["main_effect_one_minus_zero"], {"S": 2.25, "N": 3.625, "P": 6., "C": 7.625})
        self.assertEqual(result["difference_in_differences"], {"SxN": .5, "NxP": .75, "PxC": 1.25})

    def test_signed_integer_reference_preserves_negative_half_ties_and_large_values(self):
        weights = np.array([[1, -2 * Q], [3, 3 * Q], [-1, 0], [-3, 0]], dtype=np.int64)
        inputs = np.array([[Q // 2], [-Q // 2], [Q]], dtype=np.int64)
        expected = [[round(Fraction(int(h[-1])) + Fraction(int(h[0]) * int(row[0]), Q))
                     for h in weights] for row in inputs]
        np.testing.assert_array_equal(integer_reference(weights, inputs), expected)

    def test_bias_and_centered_error_recombine_in_physical_units(self):
        truth = np.array([[1., 2.], [4., 5.], [7., 8.]])
        prediction = truth + np.array([[1., -1.], [2., 0.], [3., 1.]])
        result = measures(prediction, truth, np.array([2., 3.]))
        recombined = np.array(result["squared_mean_error"]) + result["centered_mse_source_units"]
        np.testing.assert_allclose(recombined, np.mean((prediction - truth) ** 2, axis=0), atol=1e-14)


if __name__ == "__main__":
    unittest.main()
