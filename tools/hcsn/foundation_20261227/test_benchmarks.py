"""Behavioral tests that prevent a broken candidate receiving an all-pass report."""

import math
import unittest

import numpy as np

try:
    from .benchmarks import (evaluate_fields, evaluate_invalid_field_inputs,
                             evaluate_trajectories, field_probes, trajectory_probes)
except ImportError:
    from benchmarks import (evaluate_fields, evaluate_invalid_field_inputs,
                            evaluate_trajectories, field_probes, trajectory_probes)


class BenchmarkHarnessTests(unittest.TestCase):
    @staticmethod
    def reference(role, coordinate):
        signal, goal, uncertainty, budget = coordinate
        # Harness fixture, deliberately unrelated to the model compiler.
        return np.array([signal + goal, signal - goal, signal * goal,
                         uncertainty * budget, signal ** 2, goal ** 2,
                         math.sin(signal), math.cos(goal), uncertainty, budget,
                         role / 7, 1 - uncertainty, 1 - budget, 1.0])

    def test_detects_stub_and_role_corruption(self):
        probes = field_probes(random_per_role=2)
        okay = evaluate_fields(self.reference, self.reference, probes=probes)
        self.assertTrue(okay["all_passed"])
        stub = evaluate_fields(lambda role, coordinate: np.zeros(14),
                               self.reference, probes=probes)
        self.assertFalse(stub["all_passed"])
        wrong_role = evaluate_fields(lambda role, coordinate: self.reference(0, coordinate),
                                     self.reference, probes=probes)
        self.assertFalse(wrong_role["all_passed"])

    def test_trajectory_propagates_candidate_history(self):
        def step(role, coordinate, state):
            x, v, boundary = (0., 0., -.5) if state is None else state
            new_x = .9 * x + .1 * coordinate[0]
            new_state = np.array([new_x, .8 * v + .2 * coordinate[1], boundary])
            return dict(state=new_state, margin=new_x - boundary, risk=.5, call=.5)

        def bad_step(role, coordinate, state):
            result = step(role, coordinate, state)
            result["state"][0] += .01
            result["margin"] += .01
            return result

        probes = trajectory_probes(length=12, repeats=1)[:2]
        exact = evaluate_trajectories(step, step, probes=probes)
        self.assertTrue(exact["all_passed"])
        wrong = evaluate_trajectories(bad_step, step, probes=probes,
                                      absolute_tolerance=.02, relative_tolerance=0)
        self.assertFalse(wrong["all_passed"])
        self.assertGreater(wrong["state_absolute_error"]["maximum"], .03)

    def test_invalid_handler_cannot_pass_a_constant_model(self):
        outcome = evaluate_invalid_field_inputs(lambda role, coordinate: np.zeros(14))
        self.assertFalse(outcome["all_passed"])
        self.assertEqual(outcome["rejected"], 0)


if __name__ == "__main__":
    unittest.main()
