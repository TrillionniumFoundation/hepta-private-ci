"""Targeted functional checks; synthetic cases only, no model-quality data."""

import unittest
from unittest.mock import patch

import numpy as np

from gaussian_decoupling_field import GaussianField, fit_readout
from gaussian_representation_transport import merge_exact_centers, fit_transported_readout


OBSERVATIONS = {}


def close(actual, expected):
    np.testing.assert_allclose(actual, expected, atol=2e-10, rtol=2e-10)


def fixture():
    centers = [[-1.2, .2]] * 3 + [[.3, -.7]] * 2 + [[1.4, .8]] * 2 + [[4, -3]]
    parent = GaussianField(centers, [0, 1, 2, .5, 1.5, 3, 1, 0],
                           np.arange(16).reshape(8, 2) / 7 - .8, .6, .7, .8, .9)
    x = np.array([[-1.5, 0], [-.8, .4], [-.2, -.5], [.1, .3],
                  [.7, -.4], [1.1, .9], [1.6, .2], [2, 1.1]])
    y = np.column_stack((x[:, 0] + .3 * x[:, 1]**2, np.sin(x[:, 0]) - .4 * x[:, 1]))
    return parent, x, y, np.array([1, .1, 0, 3, 2, .25, 1.5, .7])


def field_difference(first, second, inputs):
    maximum = 0.0
    for t in (0.0, .37, .9):
        for method in ("evaluate", "noise_fields"):
            left, right = getattr(first, method)(t, inputs), getattr(second, method)(t, inputs)
            for key in left:
                close(left[key], right[key])
                maximum = max(maximum, float(np.max(np.abs(left[key] - right[key]))))
    return maximum


class RepresentationTransportTests(unittest.TestCase):
    def test_nonuniform_rational_counterexample(self):
        parent = GaussianField([[0], [0]], [1, 2], [[0], [0]], 1, 1, 1, 1)
        candidate, lifted, report = fit_transported_readout(parent, [[0]], [[1]], 1)
        original, _ = fit_readout(parent, [[0]], [[1]], 1)
        merged, metadata = merge_exact_centers(parent)
        naive, _ = fit_readout(merged, [[0]], [[1]], 1)
        close(candidate.readout, [[5 / 14]])
        close(lifted.readout, [[3 / 14], [3 / 7]])
        close(lifted.readout, original.readout)
        close(naive.readout, [[1 / 2]])
        close(metadata["v"], [5 / 9])
        self.assertLess(report["reduced_stationarity_l2"], 1e-10)
        OBSERVATIONS["rational"] = {"correct": float(candidate.readout[0, 0]),
                                    "naive": float(naive.readout[0, 0]), "report": report}

    def test_nonzero_parent_weighted_mean_and_field_equivalence(self):
        parent, x, y, weights = fixture()
        merged, metadata = merge_exact_centers(parent)
        parent_error = field_difference(parent, merged, x[:4])
        candidate, lifted, report = fit_transported_readout(parent, x, y, .07, sample_weights=weights)
        direct, direct_report = fit_readout(parent, x, y, .07, sample_weights=weights)
        scaled, no_lift, _ = fit_transported_readout(parent, x, y, .07,
                                                    sample_weights=11 * weights, return_lift=False)
        close(lifted.readout, direct.readout)
        close(scaled.readout, candidate.readout)
        self.assertIsNone(no_lift)
        np.testing.assert_array_equal(lifted.readout[[0, 7]], parent.readout[[0, 7]])
        close(report["regularized_objective"], direct_report["regularized_objective"])
        close(report["transported_update_squared_norm"], direct_report["readout_change_l2"]**2)
        self.assertLess(report["lift_penalty_abs_residual"], 1e-10)
        self.assertLess(report["reduced_stationarity_l2"], 1e-10)
        self.assertEqual(metadata["groups"], [[0, 1, 2], [3, 4], [5, 6]])
        fitted_error = field_difference(lifted, candidate, x[:4])
        OBSERVATIONS["weighted"] = {"parent_field_max_abs": parent_error,
                                    "fitted_field_max_abs": fitted_error,
                                    "direct_lift_max_abs": float(np.max(np.abs(lifted.readout - direct.readout))),
                                    "report": report}

    def test_protection_and_zero_free_dimension(self):
        parent, x, y, weights = fixture()
        anchors = x[[1]]
        candidate, lifted, report = fit_transported_readout(
            parent, x, y, .07, sample_weights=weights, protected_inputs=anchors)
        direct, _ = fit_readout(parent, x, y, .07, sample_weights=weights, protected_inputs=anchors)
        close(lifted.readout, direct.readout)
        close(candidate.evaluate(0, anchors)["semantic_u"], parent.evaluate(0, anchors)["semantic_u"])
        self.assertEqual(report["free_basis_dimension"], 2)
        self.assertEqual(report["protection_rank_dimension_factor"], len(parent.masses))
        self.assertLess(report["protected_merged_semantic_max_abs_change"], 1e-10)
        self.assertLess(report["reduced_stationarity_l2"], 1e-10)
        merged, _ = merge_exact_centers(parent)
        # A strict test-local budget allows only the performed 3x3 protection SVD.
        with patch("numpy.linalg.svd", wraps=np.linalg.svd) as calls, \
                patch("gaussian_representation_transport.MAX_DENSE_WORK", 27):
            frozen, frozen_lift, frozen_report = fit_transported_readout(
                parent, x, y, .07, sample_weights=weights, protected_inputs=merged.centers)
        self.assertEqual(calls.call_count, 1)
        self.assertEqual(frozen_report["free_basis_dimension"], 0)
        self.assertEqual(frozen_report["readout_svd_count"], 0)
        np.testing.assert_array_equal(frozen.readout, merged.readout)
        np.testing.assert_array_equal(frozen_lift.readout, parent.readout)
        OBSERVATIONS["protected"] = {"partial": report, "fully_frozen": frozen_report}

    def test_exact_groups_zero_mass_and_rejected_numeric_domains(self):
        tiny = np.nextafter(0.0, 1.0)
        parent = GaussianField([[-0.0], [0.0], [tiny], [2], [2]],
                               [0, 1, 1, 0, 0], [[0], [3], [4], [5], [6]], 1, 1, 1, 1)
        merged, metadata = merge_exact_centers(parent)
        self.assertEqual(metadata["groups"], [[0, 1], [2]])
        self.assertEqual(metadata["original_to_merged"], [0, 0, 1, -1, -1])
        self.assertEqual(metadata["all_original_groups"], [[0, 1], [2], [3, 4]])
        self.assertEqual(metadata["all_group_to_merged"], [0, 1, -1])
        self.assertTrue(np.signbit(merged.centers[0, 0]))
        for masses in ([1e308, 1e308], [1e308, tiny]):
            with self.assertRaises(ValueError):
                merge_exact_centers(GaussianField([[0], [0]], masses, [[0], [0]], 1, 1, 1, 1))
        base, x, y, _ = fixture()
        for weights in (np.zeros(8), -np.ones(8), np.full(8, np.nan), np.full(8, 1e308)):
            with self.assertRaises(ValueError):
                fit_transported_readout(base, x, y, .1, sample_weights=weights)
        for ridge in (0, -1, True, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                fit_transported_readout(base, x, y, ridge)
        OBSERVATIONS["numeric_boundaries"] = {"exact_groups": metadata, "rejection_cases": 11}


if __name__ == "__main__":
    unittest.main(verbosity=2)
