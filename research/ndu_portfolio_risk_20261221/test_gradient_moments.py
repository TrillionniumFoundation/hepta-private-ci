"""Independent finite enumeration checks for vector gradient moments."""

from fractions import Fraction
import itertools
import math
import unittest

import numpy as np

from gradient_moments import (
    gradient_moments,
    iid_mean_moments,
    optimal_stratified_allocation,
    stratified_mean_moments,
)


def enumerate_joint_moments(probabilities, gradients, families, draw_allocation):
    """Enumerate every joint sample using rational arithmetic, without moment formulas."""
    probabilities = tuple(Fraction(str(value)) for value in probabilities)
    total_mass = sum(probabilities)
    probabilities = tuple(value / total_mass for value in probabilities)
    gradients = tuple(tuple(Fraction(str(value)) for value in row) for row in gradients)
    draw_supports, draw_masses, draw_weights = [], [], []
    for family, draw_count in zip(families, draw_allocation):
        family_mass = sum(probabilities[index] for index in family)
        if family_mass == 0:
            continue
        draw_supports.extend([family] * draw_count)
        draw_masses.extend([family_mass] * draw_count)
        draw_weights.extend([family_mass / draw_count] * draw_count)
    estimates = []
    for selected in itertools.product(*draw_supports):
        selection_mass = math.prod(probabilities[index] / mass
                                   for index, mass in zip(selected, draw_masses))
        estimate = tuple(sum(weight * gradients[index][coordinate]
                             for index, weight in zip(selected, draw_weights))
                         for coordinate in range(len(gradients[0])))
        estimates.append((selection_mass, estimate))
    if sum(mass for mass, _ in estimates) != 1:
        raise AssertionError("Joint enumeration must have exactly unit mass")
    mean = tuple(sum(mass * estimate[coordinate] for mass, estimate in estimates)
                 for coordinate in range(len(gradients[0])))
    variance = tuple(sum(mass * (estimate[coordinate] - mean[coordinate]) ** 2
                         for mass, estimate in estimates)
                     for coordinate in range(len(gradients[0])))
    return np.array(mean, dtype=float), np.array(variance, dtype=float), float(sum(variance))


class GradientMomentsTests(unittest.TestCase):
    def assert_moments(self, actual, expected):
        np.testing.assert_allclose(actual.mean, expected[0], rtol=2e-14, atol=2e-14)
        np.testing.assert_allclose(actual.coordinate_variance, expected[1], rtol=2e-14, atol=2e-14)
        np.testing.assert_allclose(actual.covariance_trace, expected[2], rtol=2e-14, atol=2e-14)

    def test_population_and_iid_match_every_joint_sample(self):
        for probabilities in ([1, 2, 3], [0, 1, 4], [1, 1, 1]):
            gradients = [[-3, 2, 5], [1, -4, 2], [5, 6, -1]]
            family = [list(range(len(probabilities)))]
            self.assert_moments(gradient_moments(probabilities, gradients),
                                enumerate_joint_moments(probabilities, gradients, family, [1]))
            for draw_count in (1, 2, 3):
                with self.subTest(probabilities=probabilities, draw_count=draw_count):
                    self.assert_moments(
                        iid_mean_moments(probabilities, gradients, draw_count),
                        enumerate_joint_moments(probabilities, gradients, family, [draw_count]),
                    )

    def test_noncontiguous_strata_and_unequal_allocations_match_joint_enumeration(self):
        probabilities = [1, 2, 4, 3]
        gradients = [[-2, 3, 1], [4, -1, 6], [5, 2, -4], [0, 7, 3]]
        families = [[2, 0], [3, 1]]
        for allocation in ([1, 1], [2, 3], [3, 1]):
            with self.subTest(allocation=allocation):
                self.assert_moments(
                    stratified_mean_moments(probabilities, gradients, families, allocation),
                    enumerate_joint_moments(probabilities, gradients, families, allocation),
                )

    def test_single_family_and_singleton_families(self):
        probabilities, gradients = [1, 2, 3], [[-2, 4], [3, -1], [7, 8]]
        actual = stratified_mean_moments(probabilities, gradients, [[0, 1, 2]], [4])
        expected = iid_mean_moments(probabilities, gradients, np.int64(4))
        self.assert_moments(actual, (expected.mean, expected.coordinate_variance, expected.covariance_trace))
        self.assert_moments(
            stratified_mean_moments(probabilities, gradients, [[0], [1], [2]], [2, 1, 3]),
            enumerate_joint_moments(probabilities, gradients, [[0], [1], [2]], [2, 1, 3]),
        )

    def test_imbalanced_family_mass_can_increase_variance_at_equal_draw_count(self):
        probabilities, gradients = [0.495, 0.495, 0.01], [[-1, -2], [1, 2], [0, 0]]
        iid = iid_mean_moments(probabilities, gradients, 2)
        stratified = stratified_mean_moments(probabilities, gradients, [[0, 1], [2]], [1, 1])
        self.assert_moments(iid, enumerate_joint_moments(probabilities, gradients, [[0, 1, 2]], [2]))
        self.assert_moments(stratified, enumerate_joint_moments(probabilities, gradients, [[0, 1], [2]], [1, 1]))
        self.assertAlmostEqual(iid.coordinate_variance[0], 0.495)
        self.assertAlmostEqual(stratified.coordinate_variance[0], 0.9801)
        self.assertGreater(stratified.covariance_trace, iid.covariance_trace)

    def test_equal_mass_strata_remove_between_family_variance(self):
        probabilities, gradients = [1, 1, 1, 1], [[-4, 0], [-2, 2], [3, 5], [5, 7]]
        stratified = stratified_mean_moments(probabilities, gradients, [[0, 1], [2, 3]], [1, 1])
        iid = iid_mean_moments(probabilities, gradients, 2)
        self.assert_moments(stratified, enumerate_joint_moments(probabilities, gradients, [[0, 1], [2, 3]], [1, 1]))
        self.assertTrue(np.all(stratified.coordinate_variance < iid.coordinate_variance))

    def test_zero_probability_outcomes_and_zero_mass_families(self):
        probabilities = [0, 3, 0, 1, 0]
        gradients = [[1e308, -1e308], [2, -1], [-1e308, 1e308], [6, 3], [1e308, 1e308]]
        families, allocation = [[0, 2], [4], [1, 3]], [0, 0, 3]
        self.assert_moments(
            stratified_mean_moments(probabilities, gradients, families, allocation),
            enumerate_joint_moments(probabilities, gradients, families, allocation),
        )
        np.testing.assert_array_equal(
            optimal_stratified_allocation(probabilities, gradients, families, 3), allocation)

    def test_centering_preserves_variance_under_large_translation(self):
        gradients = np.array([[1e16, -1e16], [1e16 + 2, -1e16 + 4]])
        actual = gradient_moments([1, 1], gradients)
        np.testing.assert_array_equal(actual.coordinate_variance, [1, 4])
        self.assertEqual(actual.covariance_trace, 5)
        self.assert_moments(actual, enumerate_joint_moments([1, 1], gradients, [[0, 1]], [1]))

    def test_normalization_avoids_overflow_and_does_not_modify_inputs(self):
        gradients = np.array([[0.0, 0.0], [2.0, 4.0], [1e308, -1e308]])
        original_gradients = gradients.copy()
        for magnitude in (1e308, np.nextafter(0.0, 1.0)):
            probabilities = np.array([magnitude, magnitude, 0.0])
            original_probabilities = probabilities.copy()
            self.assert_moments(gradient_moments(probabilities, gradients), ([1, 2], [1, 4], 5))
            np.testing.assert_array_equal(probabilities, original_probabilities)
        np.testing.assert_array_equal(gradients, original_gradients)

    def test_tiny_weight_and_large_gradient_have_finite_weighted_moments(self):
        actual = gradient_moments([1.0, 1e-300], [[0.0], [1e300]])
        np.testing.assert_allclose(actual.mean, [1.0], rtol=1e-14)
        np.testing.assert_allclose(actual.coordinate_variance, [1e300], rtol=1e-14)

    def test_allocator_matches_exhaustive_allocations_and_joint_sample_moments(self):
        probabilities, families = [1, 3, 2, 1, 2, 1], [[0, 1], [2, 3], [4, 5]]
        for final_gradient in ([4, 1], [-8, 6]):
            gradients = [[-3, 2], [5, -2], [1, 7], [-2, -5], [4, 1], final_gradient]
            for total_draws in range(3, 8):
                allocation = optimal_stratified_allocation(probabilities, gradients, families, total_draws)
                actual = enumerate_joint_moments(probabilities, gradients, families, allocation)[2]
                candidates = (
                    candidate for candidate in itertools.product(range(1, total_draws), repeat=3)
                    if sum(candidate) == total_draws
                )
                minimum = min(enumerate_joint_moments(probabilities, gradients, families, candidate)[2]
                              for candidate in candidates)
                self.assertEqual(int(allocation.sum()), total_draws)
                self.assertTrue(np.all(allocation >= 1))
                self.assertAlmostEqual(actual, minimum, places=12)

    def test_allocator_zero_variance_and_ties_are_deterministic(self):
        np.testing.assert_array_equal(
            optimal_stratified_allocation([0, 2, 3], [[9], [4], [4]], [[0], [1], [2]], 7),
            [0, 6, 1],
        )
        np.testing.assert_array_equal(
            optimal_stratified_allocation([1, 1, 1, 1], [[-1], [1], [-1], [1]], [[0, 1], [2, 3]], 3),
            [2, 1],
        )

    def test_trace_optimal_allocation_need_not_minimize_a_direction(self):
        probabilities, gradients, families = [1, 1, 1, 1], [[-3, 0], [3, 0], [0, -1], [0, 1]], [[0, 1], [2, 3]]
        allocation = optimal_stratified_allocation(probabilities, gradients, families, 4)
        np.testing.assert_array_equal(allocation, [3, 1])
        optimal = stratified_mean_moments(probabilities, gradients, families, allocation)
        balanced = stratified_mean_moments(probabilities, gradients, families, [2, 2])
        self.assertLess(optimal.covariance_trace, balanced.covariance_trace)
        self.assertGreater(optimal.coordinate_variance[1], balanced.coordinate_variance[1])
        projected = np.asarray(gradients) @ np.array([1.0, -2.0])
        self.assert_moments(
            gradient_moments(probabilities, projected[:, None]),
            enumerate_joint_moments(probabilities, projected[:, None], [[0, 1, 2, 3]], [1]),
        )

    def test_equal_coordinate_variances_do_not_determine_direction_variance(self):
        positive_correlation = np.array([[-1, -1], [1, 1]])
        negative_correlation = np.array([[-1, 1], [1, -1]])
        first = gradient_moments([1, 1], positive_correlation)
        second = gradient_moments([1, 1], negative_correlation)
        np.testing.assert_array_equal(first.coordinate_variance, second.coordinate_variance)
        self.assertEqual(first.covariance_trace, second.covariance_trace)
        for gradients, expected in ((positive_correlation, 4), (negative_correlation, 0)):
            projected = gradients @ np.array([1, 1])
            actual = gradient_moments([1, 1], projected[:, None])
            self.assert_moments(actual, enumerate_joint_moments([1, 1], projected[:, None], [[0, 1]], [1]))
            self.assertEqual(actual.covariance_trace, expected)

    def test_invalid_laws_and_gradients_are_rejected(self):
        invalid_probabilities = ([], [0, 0], [-1, 2], [np.nan, 1], [np.inf, 1],
                                 [[1, 1]], [1j, 1], [True, False], ["1", "2"])
        for probabilities in invalid_probabilities:
            with self.subTest(probabilities=probabilities), self.assertRaises(ValueError):
                gradient_moments(probabilities, [[0], [1]])
        invalid_gradients = ([1, 2], [[1]], [[], []], [[[1]], [[2]]],
                             [[np.nan], [1]], [[np.inf], [1]], [[1j], [2]], [["1"], ["2"]])
        for gradients in invalid_gradients:
            with self.subTest(gradients=gradients), self.assertRaises(ValueError):
                gradient_moments([0, 1], gradients)

    def test_invalid_counts_and_budgets_are_rejected(self):
        for draw_count in (0, -1, 1.5, 2.0, True, np.bool_(True), np.nan, np.inf, None, 2 ** 63):
            with self.subTest(draw_count=draw_count):
                with self.assertRaises(ValueError):
                    iid_mean_moments([1, 1], [[0], [1]], draw_count)
                with self.assertRaises(ValueError):
                    optimal_stratified_allocation([1, 1], [[0], [1]], [[0], [1]], draw_count)
        with self.assertRaises(ValueError):
            optimal_stratified_allocation([1, 1], [[0], [1]], [[0], [1]], 1)

    def test_invalid_partitions_are_rejected(self):
        invalid_partitions = (None, [], [[0, 1]], [[0, 1], [1, 2]], [[0, 0], [1, 2]],
                              [[-1], [0, 1, 2]], [[0, 1], [2, 3]], [[], [0, 1, 2]],
                              [[0.0], [1, 2]], [[True], [0, 2]], [[False, 1], [2]],
                              [[[0]], [1, 2]], "abc")
        for families in invalid_partitions:
            with self.subTest(families=families):
                with self.assertRaises(ValueError):
                    stratified_mean_moments([1, 1, 0], [[0], [1], [2]], families, [1, 1])
                with self.assertRaises(ValueError):
                    optimal_stratified_allocation([1, 1, 0], [[0], [1], [2]], families, 4)

    def test_invalid_allocations_and_zero_mass_draws_are_rejected(self):
        invalid_allocations = ([0, 1], [-1, 1], [1.0, 1.0], [True, True], [1], [[1, 1]],
                               [True, 1], [1, np.bool_(True)], [np.nan, 1], [np.inf, 1],
                               [1j, 1], [2 ** 63, 1])
        for allocation in invalid_allocations:
            with self.subTest(allocation=allocation), self.assertRaises(ValueError):
                stratified_mean_moments([1, 1, 1], [[0], [1], [2]], [[0, 1], [2]], allocation)
        with self.assertRaises(ValueError):
            stratified_mean_moments([0, 1], [[0], [1]], [[0], [1]], [1, 1])

    def test_nonrepresentable_output_is_rejected(self):
        with self.assertRaises(ValueError):
            gradient_moments([1, 1], [[-1e308], [1e308]])
        with self.assertRaises(ValueError):
            gradient_moments([1, 1], [[-1e154, -1e154], [1e154, 1e154]])


if __name__ == "__main__":
    unittest.main()
