"""Masked-gradient, budget and source controls; no private models or worlds."""
from fractions import Fraction
import hashlib
import importlib.util
import os
from pathlib import Path
import unittest
from unittest.mock import patch
import numpy as np
import masked_bp as bp

SOFT_SHA = "ebd4926948de26f515b7bda54f59b00db17282df5cea5efa68f58b1a10e465ca"


def original():
    path = Path(os.environ["ORIGINAL_SOFT_VALUE"])
    if hashlib.sha256(path.read_bytes()).hexdigest() != SOFT_SHA:
        raise ValueError("original objective source SHA changed")
    spec = importlib.util.spec_from_file_location("fixed_original_soft_value", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def check_radius(anchor, rows):
    delta2 = sum((Fraction(float(b)) - Fraction(float(a))) ** 2
                 for a, b in zip(anchor.flat, rows.flat))
    radius2 = sum(Fraction(float(x)) ** 2 for x in anchor[:3].flat) / 4
    if delta2 > radius2:
        raise ArithmeticError("represented dyadic radius exceeded")


def anchor():
    rows = np.zeros((4, 49))
    rows[0, 0], rows[1, 1], rows[2, 48] = .12, -.08, .09
    rows[3, 0], rows[3, 1], rows[3, 48] = .4, -.3, -0.
    return rows


def synthetic_forest(soft):
    h = np.zeros((4, 49))
    h[:, 0], h[:, 1], h[:, 48] = [1, .3, -.4, .8], [.2, -.6, 1, -.2], 1
    posterior = np.array([.6, .35, .8, .65])
    terminal = np.zeros((4, 6))
    terminal[:, 4], terminal[:, 5] = 1 - 2 * posterior, 2 * posterior - 1
    graph = dict(initial=0, states=[dict(tick=t) for t in [0, 1, 1, 2]],
        masks=[[1, 1, 1, 1, 1, 1], [1, 1, 0, 0, 1, 1],
               [1, 1, 0, 0, 1, 1], [1, 0, 0, 0, 1, 1]],
        posterior=posterior, terminal=terminal,
        edges=[[[[1., 1, .02]], [[.25, 1, .05], [.75, 2, .05]],
                 [[.6, 1, .1], [.4, 2, .1]]],
               [[[1., 3, .03]], [], []],
               [[[1., 3, .01]], [], []], [[], [], []]])
    return soft.Forest([dict(H=h, graph=graph)])


class Clock:
    def __init__(self, initial=0.):
        self.value = initial
    def __call__(self):
        return self.value


class ScriptForest:
    def __init__(self, clock, durations, values, gradient=None, fail=None):
        self.clock, self.durations, self.values = clock, durations, values
        self.calls = 0
        self.gradient = np.ones((4, 49)) if gradient is None else gradient
        self.fail = fail
    def counters(self):
        return dict(objective_calls=self.calls, gradient_calls=self.calls)
    def evaluate(self, rows, base, radius, tau, penalty, derivative):
        index = self.calls
        self.calls += 1
        self.clock.value += self.durations[min(index, len(self.durations) - 1)]
        if index == self.fail:
            raise ArithmeticError("injected original objective failure")
        value = self.values[min(index, len(self.values) - 1)]
        return dict(objective=value, utility=value, gradient=self.gradient.copy())


def scripted(forest, clock, max_steps=3):
    soft, base = original(), anchor()
    with patch.object(bp, "MAX_UPDATES", max_steps):
        return bp.optimize_q(forest, base, .5 * np.linalg.norm(base[:3]),
            4., 0., check_radius, soft.project, clock=clock)


class MaskedBPTests(unittest.TestCase):
    def test_original_soft_gradient_against_independent_directional_difference(self):
        soft, base = original(), anchor()
        forest = synthetic_forest(soft)
        radius = .5 * np.linalg.norm(base[:3])
        answer = forest.evaluate(base, base, radius, .1, .001, True)
        self.assertGreater(np.linalg.norm(answer["gradient"][3]), 1e-7)
        direction = np.zeros_like(base)
        direction[0, 0], direction[1, 1], direction[2, 48] = .3, -.4, .5
        epsilon = 1e-6
        left = forest.evaluate(base - epsilon * direction, base, radius, .1, .001)["objective"]
        right = forest.evaluate(base + epsilon * direction, base, radius, .1, .001)["objective"]
        analytic = float(np.sum(bp.mask_gradient(answer["gradient"]) * direction))
        self.assertAlmostEqual(analytic, (right - left) / (2 * epsilon), delta=1e-8)

    def test_one_real_original_gradient_step_masks_before_normalization(self):
        soft, base = original(), anchor()
        radius = .5 * np.linalg.norm(base[:3])
        expected_forest = synthetic_forest(soft)
        answer = expected_forest.evaluate(base, base, radius, .1, .001, True)
        gradient = answer["gradient"].copy()
        gradient[3] = 0
        candidate = soft.project(base, base + .25 * radius * gradient / np.linalg.norm(gradient), radius)
        candidate[3] = base[3]
        proposed = expected_forest.evaluate(candidate, base, radius, .1, .001, True)
        expected = candidate if proposed["objective"] > answer["objective"] + 1e-12 else base
        with patch.object(bp, "MAX_UPDATES", 1):
            result, report = bp.optimize_q(synthetic_forest(soft), base, radius,
                120., 0., check_radius, soft.project, clock=lambda: 0.)
        np.testing.assert_allclose(result, expected, rtol=0, atol=1e-16)
        self.assertEqual(bp.represented_bytes(result[3]), bp.represented_bytes(base[3]))
        self.assertEqual(report["original_forest_counters"]["gradient_calls"], 2)
        self.assertEqual(report["work"]["proposal_updates_completed"], 1)

    def test_late_completed_candidate_does_not_replace_earlier_incumbent(self):
        clock = Clock()
        forest = ScriptForest(clock, [.5, .5, 3.], [0., 1., 2.])
        result, report = scripted(forest, clock)
        self.assertEqual(report["status"], "TRAINING_SLICE_STOPPED")
        self.assertEqual(report["selected_step"], 1)
        self.assertEqual(report["selected_soft_objective"], 1.)
        self.assertEqual(report["work"]["proposal_updates_attempted"], 2)
        self.assertEqual(report["work"]["proposal_updates_completed"], 1)
        self.assertEqual(report["work"]["objective_calls_completed_late"], 1)
        self.assertEqual(report["original_forest_counters"]["gradient_calls"], 3)
        check_radius(anchor(), result)

    def test_prior_input_cost_can_exhaust_slice_before_any_gradient(self):
        clock = Clock(3.01)
        forest = ScriptForest(clock, [0.], [0.])
        result, report = scripted(forest, clock)
        self.assertEqual(forest.calls, 0)
        self.assertEqual(report["status"], "TRAINING_SLICE_STOPPED")
        self.assertEqual(bp.represented_bytes(result), bp.represented_bytes(anchor()))

    def test_zero_q_gradient_stops_even_with_large_belief_gradient(self):
        clock = Clock()
        gradient = np.zeros((4, 49))
        gradient[3] = 1e8
        forest = ScriptForest(clock, [.1], [0.], gradient)
        _, report = scripted(forest, clock)
        self.assertEqual(report["status"], "ZERO_Q_GRADIENT")
        self.assertEqual(forest.calls, 1)
        self.assertEqual(report["work"]["proposal_updates_attempted"], 0)

    def test_failure_is_keep_and_ties_preserve_earliest_incumbent(self):
        for fail in (None, 2):
            clock = Clock()
            forest = ScriptForest(clock, [.1], [0., 1., 1., 1.], fail=fail)
            result, report = scripted(forest, clock)
            if fail is None:
                self.assertEqual(report["selected_step"], 1)
            else:
                self.assertEqual(report["status"], "FAILED_KEEP")
                self.assertEqual(bp.represented_bytes(result), bp.represented_bytes(anchor()))
            self.assertFalse(report["whole_phase_cpu_gate_passed"])
            self.assertFalse(report["hard_policy_quality_gate_passed"])

    def test_whole_parent_allowance_rule_and_invalid_inputs(self):
        self.assertEqual(bp.allowance(1.6527329, 0), 1.75)
        self.assertEqual(bp.allowance(2.145855471, 3.01), 3.25)
        self.assertEqual(bp.allowance(121, 1), 120)
        for values in ((0, 0), (-1, 2), (float("nan"), 1)):
            with self.assertRaises(ValueError):
                bp.allowance(*values)


if __name__ == "__main__":
    unittest.main()
