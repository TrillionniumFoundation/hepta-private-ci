"""Small deterministic development fixtures; no qualification seeds or reverse."""

import copy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "qvi_dynamic_v1"))
import run_training as training

import forward_fit


class ForwardFitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.template, _inputs, _initial, _boundaries = training.fixture(steps=6)
        cls.template["Z"][:] = 0.
        cls.truth = np.array([.9, .8, .75, .5, .6])
        synthetic = training.with_parameters(cls.template, cls.truth)
        observed, _counts = training.observations(synthetic, np.random.default_rng(20261221), 2, 6)
        cls.data = training.learner_data(observed)
        cls.bounds = np.array([[-2., 3.], [-2., 3.], [.05, 1.5], [.01, 2.], [.01, 2.]])
        cls.starts = [[.7, .6, .65, .65, .4], [1.1, .9, .9, .3, .8]]
        cls.options = {"max_nfev": 40, "ftol": 1e-12, "xtol": 1e-12, "gtol": 1e-12}

    def test_analytic_jacobian_finite_difference_and_shared_cache(self):
        parameters = np.array([.85, .78, .73, .55, .58])
        evaluator = forward_fit.ForwardResiduals(training, self.template, self.data)
        with patch.object(training.model, "reverse", side_effect=AssertionError("reverse forbidden")):
            residual = evaluator.fun(parameters)
            jacobian = evaluator.jac(parameters)
            counts = dict(evaluator.counts)
            np.testing.assert_array_equal(evaluator.fun(parameters.copy()), residual)
            np.testing.assert_array_equal(evaluator.jac(parameters.copy()), jacobian)
            self.assertEqual(evaluator.counts, counts)
            self.assertEqual((counts["forward_trajectories"], counts["tangent_trajectories"],
                              counts["scalar_qvi_solves"], counts["local_tangent_steps"]), (2, 10, 36, 180))
            finite_difference = np.empty_like(jacobian)
            for index in range(5):
                shift = np.zeros(5)
                shift[index] = 1e-6
                finite_difference[:, index] = (evaluator.fun(parameters + shift) - evaluator.fun(parameters - shift)) / 2e-6
            reference = training.objective(self.template, parameters, self.data, training.counters())
        np.testing.assert_allclose(jacobian, finite_difference, rtol=2e-5, atol=2e-8)
        self.assertEqual(jacobian.shape, (24, 5))
        self.assertAlmostEqual(.5 * float(residual @ residual), reference["loss"], places=14)

    def test_small_noise_fit_is_reproducible_and_all_starts_charged(self):
        data = copy.deepcopy(self.data)
        generator = np.random.default_rng(20261222)
        for row in data:
            row["target"] += generator.normal(0., 1e-8, row["target"].shape)
        with patch.object(training.model, "reverse", side_effect=AssertionError("reverse forbidden")), patch.object(
                training, "objective", side_effect=AssertionError("training.objective forbidden")):
            results = [forward_fit.fit_forward(training, self.template, data, self.starts, self.bounds, self.options)
                       for repetition in range(2)]
        first, second = results
        self.assertEqual(first["status"], "candidate")
        self.assertEqual([attempt["status"] for attempt in first["attempts"]], ["candidate", "candidate"])
        np.testing.assert_allclose(first["parameters"], second["parameters"], rtol=0., atol=1e-12)
        self.assertLess(first["train_loss"], 1e-11)
        self.assertEqual(first["selected_attempt"], min(range(2), key=lambda index: first["attempts"][index]["train_loss"]))
        self.assertTrue(np.all(first["parameters"] >= self.bounds[:, 0]) and np.all(first["parameters"] <= self.bounds[:, 1]))
        self.assertEqual(first["counts"]["reverse_trajectories"], 0)
        for name, total in first["counts"].items():
            self.assertEqual(total, sum(attempt["counts"][name] for attempt in first["attempts"]))
        for attempt in first["attempts"]:
            self.assertGreater(attempt["wall_seconds"], 0.)
            self.assertEqual(attempt["counts"]["least_squares_function_evaluations"], attempt["nfev"])
            self.assertEqual(attempt["counts"]["least_squares_jacobian_evaluations"], attempt["njev"])
            self.assertEqual(attempt["counts"]["linear_least_square_evaluations"], attempt["nfev"] - 1)

    def test_duplicate_starts_have_independent_caches(self):
        with patch.object(training.model, "reverse", side_effect=AssertionError("reverse forbidden")):
            result = forward_fit.fit_forward(training, self.template, self.data,
                [self.starts[0], self.starts[0]], self.bounds, {"max_nfev": 1})
        self.assertEqual([attempt["counts"]["forward_trajectories"] for attempt in result["attempts"]], [2, 2])
        self.assertEqual([attempt["counts"]["tangent_trajectories"] for attempt in result["attempts"]], [10, 10])
        self.assertEqual(result["selected_attempt"], 0)

    def test_invalid_starts_are_retained_and_later_start_runs(self):
        starts = [[np.nan] * 5, [100.] * 5, [1.] * 4, self.starts[0]]
        result = forward_fit.fit_forward(training, self.template, self.data, starts, self.bounds, {"max_nfev": 1})
        self.assertEqual([attempt["status"] for attempt in result["attempts"]], ["rejected"] * 3 + ["candidate"])
        self.assertEqual(result["selected_attempt"], 3)
        self.assertEqual(result["counts"]["optimizer_calls"], 1)
        rejected = forward_fit.fit_forward(training, self.template, self.data, starts[:3], self.bounds, {})
        self.assertEqual((rejected["status"], rejected["parameters"], rejected["selected_attempt"]), ("rejected", None, None))
        self.assertEqual(rejected["counts"]["forward_trajectory_calls"], 0)

    def test_model_failure_keeps_counts_partial_trace_and_next_start(self):
        original = training.model.jvp
        calls = []
        def tangent(trace, directions):
            calls.append(directions)
            if len(calls) == 1:
                error = training.model.DomainError("synthetic tangent failure")
                error.partial_trace = {"completed_steps": 2}
                raise error
            return original(trace, directions)
        with patch.object(training.model, "jvp", side_effect=tangent), patch.object(
                training.model, "reverse", side_effect=AssertionError("reverse forbidden")):
            result = forward_fit.fit_forward(training, self.template, self.data, self.starts, self.bounds, {"max_nfev": 1})
        self.assertEqual([attempt["status"] for attempt in result["attempts"]], ["rejected", "candidate"])
        failed = result["attempts"][0]
        self.assertEqual(failed["partial_trace"], {"completed_steps": 2})
        self.assertEqual((failed["counts"]["forward_trajectories"], failed["counts"]["tangent_trajectory_calls"]), (2, 1))
        self.assertGreater(failed["wall_seconds"], 0.)
        self.assertEqual(result["counts"]["forward_trajectories"], 4)
        self.assertEqual(result["counts"]["reverse_trajectories"], 0)

    def test_finite_extreme_targets_reject_loss_overflow_with_costs(self):
        data = copy.deepcopy(self.data)
        for row in data:
            row["target"][:] = 1e200
        result = forward_fit.fit_forward(training, self.template, data, self.starts, self.bounds, {})
        self.assertEqual(result["status"], "rejected")
        self.assertEqual([attempt["error_type"] for attempt in result["attempts"]], ["FloatingPointError"] * 2)
        self.assertEqual(result["counts"]["forward_trajectories"], 4)
        self.assertEqual(result["counts"]["tangent_trajectories"], 0)
        for attempt in result["attempts"]:
            self.assertNotIn("train_loss", attempt["history"][-1])
            self.assertGreater(attempt["wall_seconds"], 0.)

    def test_bounds_options_and_observation_contracts(self):
        invalid_bounds = (np.ones((5, 2)), np.full((5, 2), np.inf), np.ones((4, 2)))
        with patch.object(training.model, "forward", side_effect=AssertionError("forward must not run")):
            with self.assertRaises(ValueError):
                forward_fit.fit_forward(training, self.template, self.data, np.array(.2), self.bounds, {})
            for bounds in invalid_bounds:
                with self.subTest(bounds=bounds), self.assertRaises(ValueError):
                    forward_fit.fit_forward(training, self.template, self.data, self.starts, bounds, {})
            for options in ({"max_nfev": 0}, {"max_nfev": True}, {"gtol": np.nan}, {"xtol": -1.}, {"jac": "2-point"}):
                with self.subTest(options=options), self.assertRaises(ValueError):
                    forward_fit.fit_forward(training, self.template, self.data, self.starts, self.bounds, options)
            malformed = copy.deepcopy(self.data)
            malformed[0]["target"][0, 0] = np.nan
            result = forward_fit.fit_forward(training, self.template, malformed, self.starts, self.bounds, {})
            self.assertEqual(result["status"], "rejected")
            self.assertEqual(result["counts"]["forward_trajectory_calls"], 0)
            for field, values in (("extra", 1.), ("target", np.zeros((6, 3))), ("b0", np.zeros(4))):
                malformed = copy.deepcopy(self.data)
                malformed[0][field] = values
                with self.subTest(field=field), self.assertRaises(ValueError):
                    forward_fit.ForwardResiduals(training, self.template, malformed)


if __name__ == "__main__":
    unittest.main()
