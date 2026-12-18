"""Numerical and identifiability checks for the research IPS actor."""

import math
import unittest

import numpy as np

from decision_credit import (
    FrozenActor, LoggedBandit, evaluate_pair, fit_ips, objective_and_gradient, probabilities,
)


def batch(*, x=None, actions=None, rewards=None, behavior=None, prefix="row"):
    x = np.ones((4, 1)) if x is None else np.asarray(x)
    n = len(x)
    behavior = np.tile([0.25, 0.75], (n, 1)) if behavior is None else np.asarray(behavior)
    return LoggedBandit(x, np.array([0, 1, 1, 1]) if actions is None else np.asarray(actions),
                       np.array([1., -1., -1., -1.]) if rewards is None else np.asarray(rewards),
                       behavior, behavior > 0, tuple(f"{prefix}:{i}" for i in range(n)),
                       reward_bounds=(-1., 1.), propensity_floor=0.25)


class DecisionCreditTests(unittest.TestCase):
    def test_analytic_gradient_matches_finite_difference(self):
        data = batch(x=[[1., -0.7], [1., 0.1], [1., 0.5], [1., 1.2]])
        weights = np.array([[0.2, -0.1], [0.35, -0.4]])
        _, analytic = objective_and_gradient(data, weights, l2=0.07)
        numeric = np.empty_like(weights)
        for index in np.ndindex(weights.shape):
            plus, minus = weights.copy(), weights.copy()
            plus[index] += 1e-6
            minus[index] -= 1e-6
            numeric[index] = (objective_and_gradient(data, plus, 0.07)[0]
                              - objective_and_gradient(data, minus, 0.07)[0]) / 2e-6
        np.testing.assert_allclose(analytic, numeric, rtol=1e-7, atol=1e-9)

    def test_enumerated_propensity_expectation_and_descriptive_no_change(self):
        # Four enumerated logging atoms, not a claim of iid draws.
        data = batch()
        candidate = FrozenActor(np.log([[0.8, 0.2]]))
        baseline = FrozenActor(np.log([[0.3, 0.7]]))
        self.assertAlmostEqual(objective_and_gradient(data, candidate.weights)[0], 0.6)
        report = evaluate_pair(data, candidate, baseline)
        self.assertAlmostEqual(report["mean_gain"], 1.0)
        self.assertEqual((report["decision"], report["lower_bound"]), ("NoUpdate", None))
        self.assertFalse(report["production_adoption"])

    def test_fixed_n_bound_cost_and_multiplicity(self):
        # Check bound algebra only; this enumerated fixture is not iid evidence.
        data = batch()
        candidate, baseline = FrozenActor(np.log([[0.8, 0.2]])), FrozenActor(np.zeros((1, 2)))
        report = evaluate_pair(data, candidate, baseline, assumption="iid_frozen",
                               comparisons=3, alpha=0.05, fixed_cost_delta=0.1)
        radius = 4 * math.sqrt(2 * math.log(3 / 0.05) / 4)
        self.assertAlmostEqual(report["mean_gain"], 0.5)
        self.assertAlmostEqual(report["radius"], radius)
        self.assertAlmostEqual(report["lower_bound"], 0.5 - radius)
        self.assertEqual(report["decision"], "NoUpdate")

    def test_independent_logged_actions_can_pass_and_fixed_cost_can_block(self):
        candidate = FrozenActor(np.log([[0.9, 0.1]]))
        baseline = FrozenActor(np.zeros((1, 2)))
        n = 2048
        actions = np.random.default_rng(1701).integers(0, 2, n)
        behavior = np.full((n, 2), 0.5)
        data = LoggedBandit(np.ones((n, 1)), actions, (actions == 0).astype(float),
                            behavior, behavior > 0, tuple(f"eval:{i}" for i in range(n)),
                            propensity_floor=0.5)
        report = evaluate_pair(data, candidate, baseline, assumption="iid_frozen")
        self.assertGreater(report["lower_bound"], 0)
        self.assertEqual(report["decision"], "Candidate")
        self.assertFalse(report["production_adoption"])
        costly = evaluate_pair(data, candidate, baseline, assumption="iid_frozen",
                               fixed_cost_delta=0.5)
        self.assertEqual(costly["decision"], "NoUpdate")

    def test_training_preserves_parent_and_tracks_evaluation_overlap(self):
        original = np.zeros((1, 2))
        parent = FrozenActor(original)
        candidate = fit_ips(batch(), parent, steps=30, learning_rate=0.1, l2=0.01)
        original[:] = 99
        np.testing.assert_array_equal(parent.weights, np.zeros((1, 2)))
        self.assertGreater(objective_and_gradient(batch(), candidate.weights)[0],
                           objective_and_gradient(batch(), parent.weights)[0])
        with self.assertRaises(ValueError):
            parent.weights.setflags(write=True)
        with self.assertRaisesRegex(ValueError, "overlap"):
            evaluate_pair(batch(), candidate, parent)
        self.assertEqual(evaluate_pair(batch(prefix="eval"), candidate, parent)["decision"], "NoUpdate")

    def test_missing_support_is_not_replaced_by_unobserved_labels(self):
        data = batch(actions=[0] * 4, rewards=[1.] * 4, behavior=[[1., 0.]] * 4)
        actor = FrozenActor(np.zeros((1, 2)))
        with self.assertRaisesRegex(ValueError, "support"):
            fit_ips(data, actor)
        report = evaluate_pair(data, actor, actor, assumption="iid_frozen")
        self.assertEqual((report["reason"], report["mean_gain"], report["decision"]),
                         ("unsupported", None, "NoUpdate"))

    def test_invalid_logs_and_parameters_are_rejected(self):
        invalid = [dict(rewards=[0., 0., np.nan, 0.]), dict(rewards=[2.] * 4),
                   dict(behavior=[[-0.1, 1.1]] * 4), dict(actions=[0., 1., 1., 1.]),
                   dict(x=[[np.nan]] * 4), dict(behavior=[[0.1, 0.9]] * 4),
                   dict(rewards=np.zeros((4, 2)))]
        for values in invalid:
            with self.subTest(values=values), self.assertRaises(ValueError):
                batch(**values)
        with self.assertRaises(ValueError):
            FrozenActor([[np.nan, 0.]])
        with self.assertRaises(ValueError):
            objective_and_gradient(batch(), [[0., 0.]], l2=-1)
        with self.assertRaises(ValueError):
            probabilities(FrozenActor([[0., 0.]]), [[1., 2.]])


if __name__ == "__main__":
    unittest.main()
