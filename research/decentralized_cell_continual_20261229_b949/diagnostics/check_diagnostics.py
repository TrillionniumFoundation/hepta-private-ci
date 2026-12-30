"""Algebra/contract checks only; fixtures are not real-task performance evidence."""
from fractions import Fraction
from pathlib import Path
import tempfile
import unittest

import numpy as np
from run_diagnostics import lookup_validation, npz_report
from sufficiency import (checked_q24, collision_floor, disjoint_partition_ids,
                         exact_linear_floor, numeric_linear_residual,
                         numeric_moment_residual, refinement_gain)


def as_fraction(value):
    return Fraction(int(value["numerator"]), int(value["denominator"]))


class SufficiencyChecks(unittest.TestCase):
    def test_collision_identity(self):
        result = collision_floor([(1,), (1,), (2,)], [0, 1, 1], 2)
        self.assertEqual(as_fraction(result["empirical_brier_floor"]), Fraction(1, 3))
        self.assertEqual(as_fraction(result["empirical_accuracy_ceiling"]), Fraction(2, 3))
        self.assertEqual(result["records_in_conflicting_keys"], 2)
        probabilities = [(Fraction(1, 2), Fraction(1, 2))] * 2 + [(Fraction(0), Fraction(1))]
        direct = sum(sum((p[k] - int(k == y)) ** 2 for k in range(2))
                     for p, y in zip(probabilities, [0, 1, 1])) / 3
        self.assertEqual(direct, as_fraction(result["empirical_brier_floor"]))

    def test_xor_information_and_readout_are_distinct(self):
        x, y = [[-1, -1], [-1, 1], [1, -1], [1, 1]], [0, 1, 1, 0]
        self.assertEqual(as_fraction(collision_floor(map(tuple, x), y, 2)["empirical_brier_floor"]), 0)
        result = exact_linear_floor(x, y, 2)
        self.assertEqual(result["exact_rank"], 3)
        self.assertEqual(as_fraction(result["raw_linear_squared_error_floor"]), Fraction(1, 2))
        expanded = [row + [row[0] * row[1]] for row in x]
        self.assertEqual(as_fraction(exact_linear_floor(expanded, y, 2)["raw_linear_squared_error_floor"]), 0)

    def test_raw_linear_floor_does_not_bound_projected_probabilities(self):
        x, y = np.array([[-1], [0], [1]]), [0, 0, 1]
        floor = exact_linear_floor(x, y, 2)["raw_linear_squared_error_floor"]
        self.assertEqual(as_fraction(floor), Fraction(1, 9))
        p = np.clip(x.ravel(), 0, 1)
        self.assertEqual(float(np.mean(2 * (p - y) ** 2)), 0)

    def test_fraction_svd_and_moments_match_independent_least_squares(self):
        rng = np.random.default_rng(2949)
        x = rng.integers(-3, 4, (19, 3))
        x = np.column_stack((x, x[:, 0] + 2 * x[:, 1], np.ones(19, dtype=int)))
        y = rng.integers(0, 3, 19)
        target, design = np.eye(3)[y], np.column_stack((x, np.ones(19)))
        weights = np.linalg.lstsq(design, target, rcond=None)[0]
        oracle = np.sum((design @ weights - target) ** 2) / len(x)
        exact = exact_linear_floor(x, y, 3)
        numeric = numeric_linear_residual(x, y, 3)
        moments = numeric_moment_residual(len(x), x.sum(0), x.T @ x, x.T @ target,
                                         target.sum(0), x.min(0), x.max(0))
        self.assertEqual(exact["exact_rank"], 4)
        self.assertAlmostEqual(float(as_fraction(exact["raw_linear_squared_error_floor"])), oracle, places=12)
        self.assertAlmostEqual(numeric["retained_subspace_residual"], oracle, places=12)
        self.assertAlmostEqual(moments["raw_affine_retained_subspace_residual"], oracle, places=12)
        self.assertFalse(numeric["exact_linear_lower_bound_claimed"])
        self.assertFalse(moments["collision_floor_available"])

    def test_refinement_and_generator_labels(self):
        result = refinement_gain([0, 0, 0, 0], [0, 1, 0, 1], iter([0, 1, 0, 1]), 2)
        self.assertEqual(as_fraction(result["empirical_oracle_gain"]), Fraction(1, 2))
        self.assertFalse(result["generalization_gain_claimed"])
        with self.assertRaises(ValueError):
            refinement_gain([0, 1], [0, 0], [0, 1], 2)

    def test_invalid_contracts(self):
        with self.assertRaises(ValueError):
            checked_q24([[1.5]])
        with self.assertRaises(ValueError):
            collision_floor([0, 1], [0.0, 1], 2)
        with self.assertRaises(ValueError):
            disjoint_partition_ids({"fit": ["event"], "evaluation": ["event"]})
        with self.assertRaises(ValueError):
            numeric_linear_residual([[float("nan")]], [0], 2)

    def test_npz_without_pickle_and_q24_exact_path(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "algebra_fixture.npz"
            np.savez(path, features_q24=np.array([[1 << 24], [1 << 24], [2 << 24]]), target=[0, 1, 1])
            result = npz_report(path, 2)
        self.assertEqual(as_fraction(result["collision"]["empirical_brier_floor"]), Fraction(1, 3))
        self.assertEqual(as_fraction(result["exact_linear"]["raw_linear_squared_error_floor"]), Fraction(1, 3))
        self.assertFalse(result["complete_observable_state_verified"])

    def test_unseen_history_falls_back_to_training_byte_only(self):
        result = lookup_validation([(1, 2), (1, 2), (2, 3)], [0, 0, 1], [(9, 2)], [1])
        probabilities = np.full(256, 0.1)
        probabilities[0] += 2
        probabilities /= probabilities.sum()
        self.assertAlmostEqual(result["brier"], 1 + probabilities @ probabilities - 2 * probabilities[1])
        self.assertEqual(result["seen_train_context_fraction"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
