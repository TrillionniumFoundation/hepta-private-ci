"""Mathematical and failure-contract tests for the observable readout inverse."""
import unittest
import numpy as np
from .observable_readout import ObservationMismatchError, solve_observable_readout


def log_probability(scores):
    scores = np.asarray(scores, dtype=np.float64)
    shifted = scores - scores.max(axis=1, keepdims=True)
    return shifted - np.log(np.exp(shifted).sum(axis=1, keepdims=True))


def centered(field):
    return field - field.mean(axis=0, keepdims=True)


class ObservableReadoutTests(unittest.TestCase):
    def test_full_rank_identifies_centered_weights_only(self):
        hidden = np.array([[1., 0.], [0., 1.], [1., -1.]])
        weight = np.array([[1., -2.], [3., 1.], [-1., 4.]])
        result = solve_observable_readout(hidden, log_probability(hidden @ weight.T))
        np.testing.assert_allclose(result.field, centered(weight), atol=2e-12, rtol=0)
        self.assertEqual(result.diagnostics["numerical_rank"], 2)
        self.assertEqual(result.diagnostics["retained_observable_parameter_dimensions"], 4)
        self.assertEqual(result.diagnostics["remaining_parameter_dimensions"], 2)
        self.assertTrue(result.diagnostics["consistent_at_tolerance"])
        self.assertFalse(result.diagnostics["original_weight_uniqueness_claimed"])

    def test_rank_one_prior_preserves_gauge_and_nullspace(self):
        hidden = np.array([[1., 2.], [2., 4.], [3., 6.]])
        weight = np.array([[1., -2.], [3., 1.], [-1., 4.]])
        prior = np.array([[2., 3.], [-1., -2.], [.4, .5]])
        projector = np.array([[1., 2.], [2., 4.]]) / 5
        expected = prior + centered(weight - prior) @ projector
        result = solve_observable_readout(hidden, log_probability(hidden @ weight.T),
                                         prior=prior)
        np.testing.assert_allclose(result.field, expected, atol=3e-12, rtol=0)
        np.testing.assert_allclose(result.field.mean(0), prior.mean(0), atol=2e-14, rtol=0)
        np.testing.assert_allclose(result.field @ (np.eye(2) - projector),
                                   prior @ (np.eye(2) - projector), atol=2e-14, rtol=0)
        self.assertEqual(result.diagnostics["numerical_rank"], 1)
        self.assertEqual(result.diagnostics["remaining_parameter_dimensions"], 4)

    def test_zero_design_requires_uniform_observations(self):
        hidden = np.zeros((3, 2))
        prior = np.array([[2., 3.], [-1., -2.], [.4, .5]])
        uniform = np.full((3, 3), -np.log(3.))
        result = solve_observable_readout(hidden, uniform, prior=prior)
        np.testing.assert_array_equal(result.field, prior)
        self.assertEqual(result.diagnostics["numerical_rank"], 0)
        self.assertEqual(result.diagnostics["update_frobenius_norm"], 0)
        nonuniform = log_probability(np.array([[1., 0., -1.]] * 3))
        with self.assertRaises(ObservationMismatchError):
            solve_observable_readout(hidden, nonuniform)

    def test_inconsistent_observations_are_explicit(self):
        hidden = np.array([[1., 0.], [1., 0.]])
        probabilities = log_probability([[2., 0., -1.], [-2., 1., 2.]])
        with self.assertRaises(ObservationMismatchError):
            solve_observable_readout(hidden, probabilities)
        projected = solve_observable_readout(hidden, probabilities, require_consistent=False)
        self.assertFalse(projected.diagnostics["consistent_at_tolerance"])
        self.assertGreater(projected.diagnostics["centered_log_probability_max_abs_residual"], .1)

    def test_truncation_reports_unfitted_direction(self):
        hidden = np.diag([1., 1e-3])
        weight = np.array([[1., -2.], [3., 1.], [-1., 4.]])
        probabilities = log_probability(hidden @ weight.T)
        with self.assertRaises(ObservationMismatchError):
            solve_observable_readout(hidden, probabilities, rcond=1e-2,
                                     atol=1e-12, rtol=1e-12)
        truncated = solve_observable_readout(hidden, probabilities, rcond=1e-2,
                                            require_consistent=False)
        np.testing.assert_allclose(truncated.field[:, 1], 0, atol=0, rtol=0)
        self.assertEqual(truncated.diagnostics["numerical_rank"], 1)
        full = solve_observable_readout(hidden, probabilities, rcond=1e-6)
        np.testing.assert_allclose(full.field, centered(weight), atol=1e-12, rtol=0)
        self.assertEqual(full.diagnostics["numerical_rank"], 2)

    def test_minimum_change_pythagorean_identity(self):
        a = np.array([1., -2., .5, 0., 2.])
        b = np.array([.5, 1., -1., 2., .3])
        hidden = np.column_stack((a, b, a + 2 * b))
        prior = np.arange(12, dtype=np.float64).reshape(4, 3) / 13
        weight = np.array([[1., -2., .5], [3., 1., 1.], [-1., 4., -2.], [.2, .3, .4]])
        probabilities = log_probability(hidden @ weight.T)
        result = solve_observable_readout(hidden, probabilities, prior=prior)
        null = np.array([-1., -2., 1.])
        perturbation = (np.array([[1.], [-1.], [2.], [-2.]]) @ null[None, :]
                        + np.ones((4, 1)) @ np.array([[.1, .2, -.4]]))
        alternate = result.field + perturbation
        np.testing.assert_allclose(log_probability(hidden @ alternate.T), probabilities,
                                   atol=2e-12, rtol=0)
        left = np.linalg.norm(alternate - prior) ** 2
        right = np.linalg.norm(result.field - prior) ** 2 + np.linalg.norm(perturbation) ** 2
        self.assertAlmostEqual(left, right, delta=2e-11)

    def test_least_squares_stationarity_without_consistency(self):
        hidden = np.array([[1., 0., 1.], [0., 1., 2.], [1., 1., 3.],
                           [2., -1., 0.], [-1., .5, 0.]])
        scores = np.array([[1., .2, -.3, 0.], [0., 2., -1., .1],
                           [1., -1., .4, .5], [.7, .8, -.1, .3], [-.2, .5, 1., -2.]])
        probability = log_probability(scores)
        result = solve_observable_readout(hidden, probability, require_consistent=False)
        target = probability - probability.mean(axis=1, keepdims=True)
        residual = target - hidden @ centered(result.field).T
        self.assertGreater(np.linalg.norm(residual), .1)
        np.testing.assert_allclose(residual.T @ hidden, 0, atol=2e-11, rtol=0)
        np.testing.assert_allclose(result.field.mean(0), 0, atol=2e-14, rtol=0)

    def test_idempotence_and_input_immutability(self):
        hidden = np.array([[1., 0.], [0., 1.], [1., 1.]], dtype=np.float32)
        weight = np.array([[1., -2.], [3., 1.], [-1., 4.]])
        probability = log_probability(hidden @ weight.T)
        prior = np.array([[2., .1], [-3., .5], [.2, .7]])
        saved = [value.copy() for value in (hidden, probability, prior)]
        result = solve_observable_readout(hidden, probability, prior=prior)
        again = solve_observable_readout(hidden, probability, prior=result.field)
        np.testing.assert_allclose(again.field, result.field, atol=2e-13, rtol=0)
        self.assertEqual(result.field.dtype, np.dtype("float64"))
        for value, original in zip((hidden, probability, prior), saved):
            np.testing.assert_array_equal(value, original)
        shifted = solve_observable_readout(hidden, probability,
                                          prior=prior + np.array([[.4, -.7]]))
        np.testing.assert_allclose(shifted.field, result.field + np.array([[.4, -.7]]),
                                   atol=2e-13, rtol=0)

    def test_invalid_inputs_fail_before_returning_a_field(self):
        hidden = np.array([[1., 0.], [0., 1.]])
        probability = log_probability([[1., 0., -1.], [0., 1., -1.]])
        cases = [
            ("nan_hidden", np.array([[np.nan, 0.], [0., 1.]]), probability, {}),
            ("complex_hidden", hidden.astype(complex) + 1j, probability, {}),
            ("empty_hidden", np.empty((0, 2)), np.empty((0, 3)), {}),
            ("wrong_rows", hidden[:1], probability, {}),
            ("one_outcome", hidden, np.zeros((2, 1)), {}),
            ("onehot", hidden, np.array([[0., -np.inf, -np.inf]] * 2), {}),
            ("unnormalized", hidden, probability + .1, {}),
            ("negative_cutoff", hidden, probability, {"rcond": -.1}),
            ("unit_cutoff", hidden, probability, {"rcond": 1.}),
            ("nan_cutoff", hidden, probability, {"rcond": float("nan")}),
            ("bool_cutoff", hidden, probability, {"rcond": True}),
            ("negative_atol", hidden, probability, {"atol": -1.}),
            ("infinite_rtol", hidden, probability, {"rtol": float("inf")}),
            ("nonboolean_fit_flag", hidden, probability, {"require_consistent": 1}),
            ("wrong_prior_shape", hidden, probability, {"prior": np.zeros((2, 3))}),
            ("nan_prior", hidden, probability, {"prior": np.full((3, 2), np.nan)}),
        ]
        for name, h, lp, options in cases:
            with self.subTest(name=name):
                with self.assertRaises(ValueError):
                    solve_observable_readout(h, lp, **options)

    def test_unrepresentable_diagnostics_are_rejected(self):
        hidden = np.eye(2) * 1e-300
        probability = log_probability([[1., 0., -1.], [0., 1., -1.]])
        with self.assertRaises(ValueError):
            solve_observable_readout(hidden, probability, require_consistent=False)


if __name__ == "__main__":
    unittest.main()
