"""Independent all-vocabulary Fraction oracle and preservation edge cases."""

from fractions import Fraction
import json
import unittest

import numpy as np

from preservation_interval import PreservationRejection, preservation_interval


def full_vocabulary_fraction_oracle(hidden, logits, classes, direction, epsilon, tau):
    """Enumerate every competitor exactly; no compression and no BLAS."""
    h, z, delta = np.asarray(hidden), np.asarray(logits), np.asarray(direction)
    rows, vocabulary = z.shape
    eps = [epsilon] * rows if np.ndim(epsilon) == 0 else list(epsilon)
    targets = [tau] * rows if np.ndim(tau) == 0 else list(tau)
    exact = lambda x: Fraction(float(x))
    dense = [[Fraction(0) for _ in range(vocabulary)] for _ in range(h.shape[1])]
    for column, class_id in enumerate(classes):
        for feature in range(h.shape[1]):
            dense[feature][int(class_id)] = exact(delta[feature, column])
    lower, upper = Fraction(0), Fraction(1)
    for row in range(rows):
        parent = [exact(value) for value in z[row]]
        winner = max(range(vocabulary), key=lambda c: parent[c])
        if parent.count(parent[winner]) != 1:
            raise ValueError("oracle requires unique parent winner")
        for competitor in range(vocabulary):
            if competitor == winner:
                continue
            a = sum((exact(h[row, feature]) *
                     (dense[feature][competitor] - dense[feature][winner])
                     for feature in range(h.shape[1])), Fraction(0))
            b = parent[winner] - parent[competitor] - 2 * exact(eps[row]) - exact(targets[row])
            if a > 0:
                upper = min(upper, b / a)
            elif a < 0:
                lower = max(lower, b / a)
            elif b < 0:
                return None
    return None if lower > upper else (lower, upper)


class PreservationIntervalTests(unittest.TestCase):
    def test_positive_slope_upper_bound_and_active_witness(self):
        result = preservation_interval([[1]], [[2, 0]], [1], [[2]], 0, 1)
        self.assertEqual(result["interval"], [0.0, 0.5])
        self.assertEqual(result["active_constraints"]["upper"][0]["competitor"], 1)
        self.assertEqual(result["active_constraints"]["upper"][0]["slope"], 2)
        self.assertEqual(result["endpoint_minimum_slack"], {"lower": 1.0, "upper": 0.0})

    def test_negative_budget_creates_positive_lower_bound_not_zero_clip(self):
        result = preservation_interval([[1]], [[1, 0]], [0], [[2]], 0, 2)
        self.assertEqual(result["interval"], [0.5, 1.0])
        active = result["active_constraints"]["lower"][0]
        self.assertEqual((active["slope"], active["budget"]), (-2.0, -1.0))
        self.assertEqual(active["kind"], "nonwritable_max")

    def test_numerically_zero_slope_checks_negative_budget(self):
        passing = preservation_interval([[0]], [[2, 0]], [1], [[3]], 0, 1)
        failing = preservation_interval([[0]], [[2, 0]], [1], [[3]], 0, 3)
        self.assertEqual(passing["interval"], [0.0, 1.0])
        self.assertFalse(failing["feasible"])
        self.assertIsNone(failing["interval"])
        self.assertEqual(failing["infeasibility_witnesses"][0]["reason"], "zero_slope_negative_budget")

    def test_nonwritable_group_excludes_nonwritable_parent_winner(self):
        result = preservation_interval([[1]], [[0, 2, 4, 3]], [0], [[2]], 0, 1)
        self.assertEqual(result["interval"], [0.0, 1.0])
        self.assertEqual(result["parent_winners"], [2])
        group = result["active_constraints"]["constant_tight"][0]
        self.assertEqual((group["competitor"], group["represented_competitors"]), (3, 2))
        self.assertEqual((result["full_constraint_count"], result["compressed_constraint_count"]), (3, 2))

    def test_nonwritable_max_is_the_binding_competitor(self):
        result = preservation_interval([[1]], [[4, 0, 3]], [0], [[-4]], 0, 0.5)
        self.assertEqual(result["interval"], [0.0, 0.125])
        group = result["active_constraints"]["upper"][0]
        self.assertEqual((group["competitor"], group["represented_competitors"]), (2, 2))

    def test_tied_losing_competitors_are_allowed_and_compressed(self):
        result = preservation_interval([[1]], [[4, 3, 3]], [0], [[-2]], 0, 0.5)
        self.assertEqual(result["interval"], [0.0, 0.25])
        group = result["active_constraints"]["upper"][0]
        self.assertEqual((group["competitor"], group["represented_competitors"]), (1, 2))

    def test_row_intersection_and_singleton_interval(self):
        args = ([[1], [-1]], [[2, 0], [2, 0]], [1], [[2]], [0, 0])
        singleton = preservation_interval(*args, [1, 3])
        self.assertEqual(singleton["interval"], [0.5, 0.5])
        empty = preservation_interval(*args, [1, 3.5])
        self.assertFalse(empty["feasible"])
        self.assertEqual(empty["intersection_bounds"], {"lower": 0.75, "upper": 0.5})
        self.assertEqual(empty["infeasibility_reason"], "incompatible_bounds")

    def test_a_single_constraint_can_exclude_entire_domain(self):
        for direction in ([[1]], [[-0.25]]):
            with self.subTest(direction=direction):
                result = preservation_interval([[1]], [[1, 0]], [1], direction, 0, 2)
                self.assertIsNone(result["interval"])
                self.assertEqual(result["infeasibility_reason"], "constraint_excludes_domain")

    def test_all_writable_and_supplied_class_order(self):
        # Columns are class 2, then class 0, then class 1; do not sort them.
        result = preservation_interval([[1]], [[3, 0, 1]], [2, 0, 1], [[4, 0, 0]], 0, 1)
        self.assertEqual(result["interval"], [0.0, 0.25])
        self.assertEqual(result["nonwritable_group_count"], 0)
        self.assertEqual(result["active_constraints"]["upper"][0]["competitor"], 2)

    def test_empty_writable_set_and_single_class_vocabulary(self):
        empty = preservation_interval([[1]], [[2, 0]], [], np.empty((1, 0)), 0, 1)
        self.assertEqual(empty["interval"], [0.0, 1.0])
        single = preservation_interval([[1]], [[2]], [0], [[9]], 100, 100)
        self.assertEqual(single["interval"], [0.0, 1.0])
        self.assertEqual(single["compressed_constraint_count"], 0)
        self.assertIsNone(single["endpoint_minimum_slack"])

    def test_fixed_epsilon_and_tau_broadcast_matches_row_vectors(self):
        args = ([[1], [2]], [[2, 0], [2, 0]], [1], [[1]])
        scalar = preservation_interval(*args, 0.125, 0.25)
        per_row = preservation_interval(*args, [0.125, 0.125], [0.25, 0.25])
        self.assertEqual(scalar, per_row)
        self.assertEqual(scalar["interval"], [0.0, 0.75])

    def test_direction_magnitude_is_used_without_a_basis_norm_substitution(self):
        first = preservation_interval([[1]], [[2, 0]], [1], [[1]], 0, 1)
        rescaled = preservation_interval([[1]], [[2, 0]], [1], [[2]], 0, 1)
        self.assertEqual(first["interval"], [0.0, 1.0])
        self.assertEqual(rescaled["interval"], [0.0, 0.5])

    def test_tiny_nonzero_slope_is_not_discarded_by_a_tolerance(self):
        result = preservation_interval([[1]], [[1e-300, 0]], [1], [[1e-300]], 0, 5e-301)
        self.assertEqual(result["interval"], [0.0, 0.5])

    def test_strict_tau_lost_in_budget_rounding_is_rechecked(self):
        tau = np.nextafter(0.0, 1.0)
        result = preservation_interval([[1]], [[1, 0]], [1], [[1]], 0, tau)
        self.assertEqual(result["interval"], [0.0, np.nextafter(1.0, 0.0)])
        self.assertEqual(result["inward_bound_adjustments"], 1)
        self.assertGreaterEqual(result["endpoint_minimum_slack"]["upper"], 0)

    def test_endpoint_postcheck_is_not_a_real_arithmetic_certificate(self):
        result = preservation_interval([[1]], [[2, 0]], [1], [[10]], 0, 1)
        upper = result["interval"][1]
        self.assertEqual(upper, 0.1)
        self.assertEqual(result["endpoint_minimum_slack"]["upper"], 0.0)
        exact_slack = Fraction(1) - 10 * Fraction.from_float(upper)
        self.assertLess(exact_slack, 0)
        self.assertFalse(result["rounding_certified"])
        self.assertEqual(result["scope"], "floating-point diagnostic")

    def test_parent_ties_rejected(self):
        with self.assertRaises(PreservationRejection) as caught:
            preservation_interval([[1]], [[1, 1, 0]], [0], [[1]], 0, 0.1)
        self.assertEqual(caught.exception.diagnostics, {"tie_rows": [0]})

    def test_class_identity_and_shape_errors_rejected(self):
        for classes in ([0, 0], [0.0], [True], [-1], [2], [[0]]):
            with self.subTest(classes=classes), self.assertRaises(PreservationRejection):
                preservation_interval([[1]], [[2, 0]], classes, [[1]], 0, 1)
        invalid = (
            ([1], [[2, 0]], [[1]], 0, 1),
            ([[1]], [[2, 0], [3, 0]], [[1]], 0, 1),
            ([[1]], [[2, 0]], [[1, 2]], 0, 1),
            ([[1]], [[2, 0]], [[1]], [[0]], 1),
            ([[1]], [[2, 0]], [[1]], 0, [1, 2]),
        )
        for case, (hidden, logits, direction, epsilon, tau) in enumerate(invalid):
            with self.subTest(case=case), self.assertRaises(PreservationRejection):
                preservation_interval(hidden, logits, [1], direction, epsilon, tau)

    def test_nonfinite_or_invalid_real_domain_rejected(self):
        base = ([[1]], [[2, 0]], [1], [[1]], 0, 1)
        invalid = [(0, [[np.nan]]), (1, [[np.inf, 0]]), (3, [[-np.inf]]),
                   (4, np.nan), (4, -1), (5, 0), (5, -1), (5, np.inf),
                   (0, [[1j]]), (3, [["1"]])]
        for position, value in invalid:
            args = list(base)
            args[position] = value
            with self.subTest(position=position, value=value), self.assertRaises(PreservationRejection):
                preservation_interval(*args)

    def test_overflow_is_rejected_not_returned_as_a_feasible_result(self):
        invalid = (
            ([[1e308]], [[2, 0]], [1], [[1e308]], 0, 1),
            ([[1]], [[1e308, -1e308]], [1], [[1]], 0, 1),
            ([[1]], [[2, 0]], [1], [[1]], 1e308, 1e308),
            ([[1]], [[2, 0]], [0, 1], [[1e308, -1e308]], 0, 1),
        )
        for args in invalid:
            with self.subTest(args=args), self.assertRaises(PreservationRejection):
                preservation_interval(*args)

    def test_full_vocabulary_exact_fraction_oracle(self):
        rng = np.random.default_rng(20261219)
        for case in range(96):
            n, d, vocabulary = int(rng.integers(1, 4)), int(rng.integers(1, 4)), int(rng.integers(2, 8))
            hidden = rng.integers(-3, 4, (n, d)) / 2
            logits = rng.integers(-3, 4, (n, vocabulary)) + np.arange(vocabulary) / 16
            classes = rng.permutation(vocabulary)[:int(rng.integers(0, vocabulary + 1))]
            direction = rng.integers(-4, 5, (d, len(classes))) / 4
            epsilon = rng.integers(0, 4, n) / 8
            tau = rng.integers(1, 9, n) / 4
            expected = full_vocabulary_fraction_oracle(hidden, logits, classes, direction, epsilon, tau)
            with self.subTest(case=case):
                result = preservation_interval(hidden, logits, classes, direction, epsilon, tau)
                self.assertEqual(result["feasible"], expected is not None)
                if expected is not None:
                    np.testing.assert_allclose(result["interval"], [float(v) for v in expected], rtol=0, atol=2e-15)
                    self.assertGreaterEqual(min(result["endpoint_minimum_slack"].values()), 0)

    def test_no_input_mutation_and_json_safe_diagnostic_scope(self):
        hidden, logits, classes, direction = np.array([[1.]]), np.array([[2., 0.]]), np.array([1]), np.array([[2.]])
        originals = [value.copy() for value in (hidden, logits, classes, direction)]
        result = preservation_interval(hidden, logits, classes, direction, 0, 1)
        for actual, original in zip((hidden, logits, classes, direction), originals):
            np.testing.assert_array_equal(actual, original)
        self.assertEqual(result["scope"], "floating-point diagnostic")
        self.assertFalse(result["rounding_certified"])
        self.assertFalse(result["new_quality_claim"])
        json.dumps(result, allow_nan=False)


if __name__ == "__main__":
    unittest.main(verbosity=2)
