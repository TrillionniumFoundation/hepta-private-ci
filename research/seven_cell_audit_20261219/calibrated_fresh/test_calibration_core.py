"""Analytic and numerical fixtures; no formal study seed or teacher is opened."""

import unittest

import numpy as np
from calibration_core import (
    bce,
    ece,
    features,
    fit_alpha,
    fit_linear,
    linear_objective_gradient,
    metrics,
)


def episodes(seed, rows):
    rng = np.random.default_rng(seed)
    task = np.arange(rows) % 2
    return np.concatenate(
        (
            rng.normal(size=(rows, 6, 2)),
            np.broadcast_to(np.eye(3)[task, None], (rows, 6, 3)),
        ),
        axis=2,
    )


class CalibrationCoreTests(unittest.TestCase):
    def test_twenty_six_features_use_the_entire_episode_and_public_context(self):
        data = episodes(8258101, 2)
        actual = features(data, {}, "fixture")
        expected = np.zeros((2, 26))
        expected[0, :13] = [1, *data[0, :, :2].flatten()]
        expected[1, 13:] = [1, *data[1, :, :2].flatten()]
        np.testing.assert_array_equal(actual, expected)
        invalid = data.copy()
        invalid[0, :, 2:] = [0, 0, 1]
        with self.assertRaises(ValueError):
            features(invalid, {}, "fixture")
        invalid = data.copy()
        invalid[0, 5, 2:] = [0, 1, 0]
        with self.assertRaises(ValueError):
            features(invalid, {}, "fixture")

    def test_all_coordinates_match_independent_finite_differences_including_biases(
        self,
    ):
        rng = np.random.default_rng(8258102)
        x = features(episodes(8258103, 14), {}, "fixture")
        labels, beta, reg = rng.integers(0, 2, 14), rng.normal(size=26) / 5, 0.1
        _, gradient = linear_objective_gradient(x, labels, beta, reg, {}, "fixture")

        def objective(weights):
            z = x @ weights
            return float(
                np.mean(np.logaddexp(0.0, z) - labels * z)
                + reg * np.sum(weights**2) / 2
            )

        numerical = []
        for coordinate in range(26):
            plus, minus = beta.copy(), beta.copy()
            plus[coordinate] += 1e-6
            minus[coordinate] -= 1e-6
            numerical.append((objective(plus) - objective(minus)) / 2e-6)
        np.testing.assert_allclose(gradient, numerical, rtol=2e-7, atol=2e-9)

    def test_trace_bound_descends_and_charges_final_gradient_and_norm(self):
        data, meter = episodes(8258104, 88), {}
        labels = (data[:, 0, 0] + data[:, 5, 1] > 0).astype(int)
        beta, receipt = fit_linear(
            data, labels, {"l2_lambda": 0.1, "full_batch_updates": 256}, meter
        )
        history = np.array(
            [*receipt["objective_before_each_update"], receipt["final_objective"]]
        )
        self.assertTrue(np.all(np.diff(history) <= 2e-14))
        self.assertLess(history[-1], np.log(2))
        self.assertTrue(np.isfinite(beta).all())
        self.assertEqual(
            meter["replay_training_dense_mac"], 257 * (2 * 88 * 26 + 26) + 26
        )
        self.assertEqual(meter["replay_training_linear_gradient_calls"], 257)
        self.assertEqual(meter["replay_training_optimizer_row_visits"], 256 * 88)

    def test_alpha_boundary_optima_and_uniform_tie(self):
        labels = np.array([0, 1, 1, 0])
        good = (2 * labels - 1) * 2.0
        self.assertEqual(fit_alpha(good, labels, 64, {}, "fixture")["alpha"], 1.0)
        self.assertEqual(fit_alpha(-good, labels, 64, {}, "fixture")["alpha"], 0.0)
        zero = fit_alpha(np.zeros(4), labels, 64, {}, "fixture")
        self.assertEqual(
            (zero["alpha"], zero["search_trace"], zero["bisection_iterations"]),
            (0.0, [], 0),
        )

    def test_analytic_interior_and_exact_zero_derivative_bracket(self):
        labels = np.array([1, 1, 1, 0])
        result = fit_alpha(np.full(4, 2.0), labels, 64, {}, "fixture")
        self.assertAlmostEqual(result["alpha"], np.log(3) / 2, places=13)
        self.assertLessEqual(result["calibration_nll"], result["uniform_nll"])
        self.assertLessEqual(result["bisection_iterations"], 64)
        result = fit_alpha(np.full(4, 2 * np.log(3)), labels, 64, {}, "fixture")
        self.assertAlmostEqual(result["alpha"], 0.5, places=13)
        zeros = [
            row["alpha"]
            for row in result["search_trace"]
            if row["normalized_derivative"] == 0
        ]
        if zeros:
            self.assertEqual(result["bracket"], [zeros[-1], zeros[-1]])

    def test_maximum_finite_margins_do_not_overflow_average(self):
        margin = np.array([np.finfo(float).max, -np.finfo(float).max])
        labels = np.array([0, 1])
        with np.errstate(over="raise", invalid="raise"):
            value = bce(margin, labels, {}, "fixture")
            fitted = fit_alpha(margin, labels, 64, {}, "fixture")
        self.assertTrue(np.isfinite(value))
        self.assertEqual(fitted["alpha"], 0.0)
        self.assertAlmostEqual(fitted["calibration_nll"], np.log(2))

    def test_class_zero_ties_and_uniform_brier(self):
        labels = np.array([1, 0, 1])
        uniform = metrics(np.zeros(3), labels, {}, "fixture")
        self.assertEqual(uniform["brier"], 0.25)
        self.assertAlmostEqual(uniform["error"], 2 / 3)
        result = metrics(np.array([1.0, -1.0, 0.0]), labels, {}, "fixture")
        self.assertAlmostEqual(result["error"], 1 / 3)

    def test_seed_ece_pools_before_binning_and_includes_confidence_one(self):
        margin = np.full(4, np.log(3))
        labels = np.array([1, 1, 0, 0])
        pooled = ece(margin, labels, 10, {}, "fixture")["ece"]
        panel_mean = np.mean(
            [
                ece(margin[:2], labels[:2], 10, {}, "fixture")["ece"],
                ece(margin[2:], labels[2:], 10, {}, "fixture")["ece"],
            ]
        )
        self.assertAlmostEqual(pooled, 0.25)
        self.assertAlmostEqual(panel_mean, 0.5)
        end = ece(np.array([1000.0, -1000.0]), np.array([1, 0]), 10, {}, "fixture")
        self.assertEqual(
            end["bins"], [{"bin": 9, "rows": 2, "confidence": 1.0, "accuracy": 1.0}]
        )

    def test_nonfinite_nonbinary_and_unbounded_search_are_rejected(self):
        for margin, labels in (([np.nan], [1]), ([1], [2]), ([1, 2], [1]), ([], [])):
            with (
                self.subTest(margin=margin, labels=labels),
                self.assertRaises(ValueError),
            ):
                fit_alpha(margin, labels, 64, {}, "fixture")
        for count in (0, 65, 1.5, True):
            with self.subTest(count=count), self.assertRaises(ValueError):
                fit_alpha([1], [1], count, {}, "fixture")


if __name__ == "__main__":
    unittest.main()
