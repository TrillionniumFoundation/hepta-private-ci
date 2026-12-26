"""Deterministic independent checks of uniform finite-state stability bounds."""

import copy
import itertools
import json
import unittest
from unittest.mock import patch

import numpy as np

import implicit_coupling as model
import sequence
import uniform_stability as stability
from test_implicit_coupling import fixture


def stable_fixture():
    config, inputs, initial, layout = fixture()
    for cell, physical in zip(config["cells"], config["physics"]):
        cell.update(step=.1, minimum_speed=.5, maximum_speed=.6)
        physical["refractory"] = cell["queue_length"] * cell["step"]
    config["H"] *= .2
    config["Z"] *= .2
    return config, inputs, initial, layout


def independent_transition(cell, drive):
    nodes, queue_length = cell["nodes"], cell["queue_length"]
    grid = cell["spacing"] * np.arange(1, nodes + 1)
    scaled = cell["feature_decay"] * grid
    call = cell["feature_gain"] / cell["feature_decay"] * (np.expm1(-scaled) + scaled)
    risk = (1 + scaled) * np.exp(-scaled)
    argument = drive - cell["weight_call"] * call + cell["weight_risk"] * risk
    logistic = np.exp(-np.logaddexp(0., -argument))
    slope = np.exp(-np.logaddexp(0., -argument) - np.logaddexp(0., argument))
    width = cell["maximum_speed"] - cell["minimum_speed"]
    speeds = cell["minimum_speed"] + width * logistic
    diffusion_rate = cell["diffusion"] ** 2 / (2 * cell["spacing"] ** 2)
    transition = np.zeros((nodes + queue_length, nodes + queue_length))
    derivative = np.zeros_like(transition)
    for node_index in range(nodes):
        down = diffusion_rate + speeds[node_index] / cell["spacing"]
        upward = diffusion_rate
        if node_index == nodes - 1:
            down += diffusion_rate
            upward = 0.
        destination = node_index - 1 if node_index else nodes + queue_length - 1
        transition[node_index, node_index] += 1 - cell["step"] * (down + upward)
        transition[destination, node_index] += cell["step"] * down
        if upward:
            transition[node_index + 1, node_index] += cell["step"] * upward
        derivative[node_index, node_index] -= cell["step"] * width * slope[node_index] / cell["spacing"]
        derivative[destination, node_index] += cell["step"] * width * slope[node_index] / cell["spacing"]
    transition[:nodes, nodes] = cell["reset_distribution"]
    for queue_index in range(queue_length - 1):
        transition[nodes + queue_index, nodes + queue_index + 1] = 1.
    return transition, derivative


def independent_derivatives(tape):
    config, layout = tape["config"], tape["layout"]
    transition = np.zeros_like(tape["transition"])
    drive_state = np.zeros_like(tape["drive_state"])
    boundary_slopes = []
    for cell_index, (start, active_end, stop) in enumerate(layout):
        local, derivative = independent_transition(config["cells"][cell_index], tape["drive"][cell_index])
        transition[start:stop, start:stop] = local
        drive_state[start:stop, cell_index] = derivative @ tape["initial"][start:stop]
        physical = config["physics"][cell_index]
        decay = (physical["drift"] + np.sqrt(physical["drift"] ** 2
                 + 2 * physical["diffusion"] ** 2 * physical["discount"])) / physical["diffusion"] ** 2
        discount_factor = np.exp(-physical["discount"] * physical["refractory"])
        renewal = -np.expm1(-physical["discount"] * physical["refractory"])
        gap = max(decay * (physical["reset_level"] - tape["boundary"][cell_index]), 0.)
        boundary_slopes.append(renewal / (renewal - discount_factor * np.expm1(-gap)))
    feedback = (config["W"] @ np.diag(boundary_slopes) @ config["H"] + config["Z"]) @ config["L"]
    system = np.eye(len(layout)) - feedback @ drive_state
    state_derivative = transition + drive_state @ np.linalg.solve(system, feedback @ transition)
    input_derivative = drive_state @ np.linalg.solve(system, np.eye(len(layout)))
    return {"transition": transition, "drive_state": drive_state, "feedback": feedback,
            "state_derivative": state_derivative, "input_derivative": input_derivative,
            "boundary_slopes": np.array(boundary_slopes)}


def tangent_vertices(layout):
    blocks = []
    for start, active_end, stop in layout:
        identity = np.eye(stop - start)
        blocks.append([.5 * (identity[left] - identity[right])
                       for left in range(len(identity)) for right in range(len(identity)) if left != right])
    return np.column_stack([np.concatenate(parts) for parts in itertools.product(*blocks)])


def cell_norm(values, layout):
    return max(float(np.max(np.sum(np.abs(values[start:stop]), axis=0)))
               for start, active_end, stop in layout)


def dual_norm(covector, layout):
    return sum(float(np.ptp(covector[start:stop]) / 2) for start, active_end, stop in layout)


def state_bound(report, horizon):
    blocks, remainder = divmod(horizon, report["block_length"])
    return report["block_contraction_bound"] ** blocks / (1 - report["drive_contraction"]) ** remainder


class UniformStabilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config, base_input, cls.initial, cls.layout = stable_fixture()
        cls.report = stability.analyze(cls.config, 8)
        cls.inputs = base_input + .4 * np.sin(.37 * np.arange(19)[:, None] + .9 * np.arange(2))
        cls.trace = sequence.forward(cls.config, cls.inputs, cls.initial, tolerance=2e-13)
        cls.vertices = tangent_vertices(cls.layout)
        cls.projection = np.eye(len(cls.initial))
        for start, active_end, stop in cls.layout:
            cls.projection[stop - 1, start:stop] -= 1.
        cls.metrics = {"fixture": cls.config, "initial": cls.initial, "inputs": cls.inputs,
                       "uniform_bound": cls.report, "tangent_domain_vertices": cls.vertices.shape[1],
                       "experimental_rng_calls": 0, "optimizer_calls": 0}

    @classmethod
    def tearDownClass(cls):
        print("UNIFORM_STABILITY_METRICS " + json.dumps(cls.metrics, sort_keys=True,
                                                      allow_nan=False, default=lambda value: value.tolist()))

    def test_uniform_envelope_and_noncommuting_transition_products(self):
        self.assertTrue(self.report["admitted"])
        self.assertLess(self.report["block_contraction_bound"], .5)
        self.assertTrue(all(np.any(self.config[name] != 0.) for name in ("W", "H", "Z")))
        maximum_minorization_error, minimum_entry_gap, maximum_mixing_ratio = 0., np.inf, 0.
        minimum_commutator = np.inf
        for cell_index, cell in enumerate(self.config["cells"]):
            lower = self.report["lower_transitions"][cell_index]
            slow = independent_transition(cell, -1000.)[0]
            fast = independent_transition(cell, 1000.)[0]
            minimum_commutator = min(minimum_commutator, float(np.max(np.abs(fast @ slow - slow @ fast))))
            np.testing.assert_allclose(lower, np.minimum(slow, fast), atol=3e-16, rtol=0.)
            product = np.eye(len(lower))
            lower_power = np.eye(len(lower))
            for step_index in range(self.report["block_length"]):
                drive = (-1.) ** step_index * (1. + .7 * step_index + cell_index)
                transition = independent_transition(cell, drive)[0]
                np.testing.assert_allclose(transition.sum(axis=0), 1., atol=3e-16, rtol=0.)
                minimum_entry_gap = min(minimum_entry_gap, float(np.min(transition - lower)))
                product = transition @ product
                lower_power = lower @ lower_power
            self.assertGreaterEqual(minimum_entry_gap, -3e-16)
            self.assertGreaterEqual(float(np.min(product - lower_power)), -3e-16)
            minorization = float(lower_power.min(axis=1).sum())
            maximum_minorization_error = max(maximum_minorization_error,
                abs(minorization - self.report["cell_minorizations"][cell_index]))
            diameter = max(np.linalg.norm(product[:, left] - product[:, right], 1) / 2
                           for left in range(len(product)) for right in range(left))
            self.assertLessEqual(diameter, 1 - minorization + 2e-14)
            maximum_mixing_ratio = max(maximum_mixing_ratio, float(diameter / (1 - minorization)))
        self.assertLess(maximum_minorization_error, 3e-15)
        self.assertGreater(minimum_commutator, 1e-5)
        self.metrics["envelope"] = {"minimum_entry_gap": minimum_entry_gap,
            "maximum_minorization_error": maximum_minorization_error, "maximum_mixing_bound_ratio": maximum_mixing_ratio,
            "minimum_transition_commutator": minimum_commutator}

    def test_original_solver_bound_covers_all_simplex_vertices(self):
        maximum_solver_contraction, maximum_mass_error = 0., 0.
        for positions in itertools.product(*(range(stop - start) for start, active_end, stop in self.layout)):
            initial = np.zeros_like(self.initial)
            for position, (start, active_end, stop) in zip(positions, self.layout):
                initial[start + position] = 1.
            tape = model.solve(self.config, self.inputs[0], initial, tolerance=2e-13)
            maximum_solver_contraction = max(maximum_solver_contraction, tape["contraction"])
            self.assertLessEqual(tape["contraction"], self.report["implementation_contraction_bound"] + 1e-15)
            independent = independent_derivatives(tape)
            np.testing.assert_allclose(tape["state"], independent["transition"] @ initial, atol=3e-16, rtol=0.)
            for start, active_end, stop in self.layout:
                maximum_mass_error = max(maximum_mass_error, abs(float(tape["state"][start:stop].sum()) - 1.))
                np.testing.assert_array_equal(tape["state"][active_end:stop - 1], initial[active_end + 1:stop])
            np.testing.assert_array_equal(tape["events"], tape["state"][[stop - 1 for start, active_end, stop in self.layout]])
        self.assertLess(maximum_mass_error, 5e-15)
        self.metrics["simplex_vertices"] = {"cases": 24, "maximum_solver_contraction": maximum_solver_contraction,
                                           "maximum_mass_error": maximum_mass_error}

    def test_implicit_jvp_products_and_dual_bound(self):
        product = np.eye(len(self.initial))
        jacobians = []
        maximum_jvp_error, maximum_transition_error, maximum_slope_error = 0., 0., 0.
        maximum_prefix_ratio, maximum_feedback_norm, maximum_input_ratio = 0., 0., 0.
        for horizon, tape in enumerate(self.trace["tapes"], 1):
            independent = independent_derivatives(tape)
            transition, state_derivative = independent["transition"], independent["state_derivative"]
            maximum_transition_error = max(maximum_transition_error, float(np.max(np.abs(transition - tape["transition"]))))
            maximum_slope_error = max(maximum_slope_error, float(np.max(np.abs(independent["boundary_slopes"] - tape["slopes"]))))
            jacobian = np.column_stack([model.jvp(tape, {"initial": self.projection[:, coordinate]})["state"]
                                        for coordinate in range(len(self.initial))])
            error = float(np.max(np.abs(jacobian - state_derivative @ self.projection)))
            maximum_jvp_error = max(maximum_jvp_error, error)
            self.assertLess(error, 2e-14)
            jacobians.append(jacobian)
            feedback_norm = cell_norm((state_derivative - transition) @ self.vertices, self.layout)
            maximum_feedback_norm = max(maximum_feedback_norm, feedback_norm)
            self.assertLessEqual(feedback_norm, self.report["drive_contraction"] / (1 - self.report["drive_contraction"]) + 2e-14)
            input_columns = np.column_stack([model.jvp(tape, {"inputs": direction})["state"] for direction in np.eye(2)])
            np.testing.assert_allclose(input_columns, independent["input_derivative"], atol=2e-14, rtol=0.)
            input_vertices = np.array(list(itertools.product((-1., 1.), repeat=2))).T
            input_norm = cell_norm(input_columns @ input_vertices, self.layout)
            maximum_input_ratio = max(maximum_input_ratio, input_norm / self.report["input_step_gain"])
            self.assertLessEqual(input_norm, self.report["input_step_gain"] + 2e-14)
            product = jacobian @ product
            exact_norm = cell_norm(product @ self.vertices, self.layout)
            maximum_prefix_ratio = max(maximum_prefix_ratio, exact_norm / state_bound(self.report, horizon))
            self.assertLessEqual(exact_norm, state_bound(self.report, horizon) + 3e-13)
            self.assertLessEqual(exact_norm, stability.tangent_block_bound(product, self.layout) + 3e-13)
        maximum_window_norm = 0.
        for offset in range(len(jacobians) - self.report["block_length"] + 1):
            window = np.eye(len(self.initial))
            for jacobian in jacobians[offset:offset + self.report["block_length"]]:
                window = jacobian @ window
            maximum_window_norm = max(maximum_window_norm, cell_norm(window @ self.vertices, self.layout))
        self.assertLessEqual(maximum_window_norm, self.report["block_contraction_bound"] + 3e-13)
        self.assertGreater(maximum_feedback_norm, 1e-5)
        output_seed = np.cos(np.arange(len(self.initial)) + .3)
        reverse = output_seed.copy()
        for tape in reversed(self.trace["tapes"]):
            reverse = model.vjp(tape, {"state": reverse})["initial"]
        duality_error = float(np.max(np.abs((reverse - product.T @ output_seed) @ self.vertices)))
        self.assertLess(duality_error, 3e-13)
        self.assertLessEqual(dual_norm(reverse, self.layout), state_bound(self.report, len(jacobians)) * dual_norm(output_seed, self.layout) + 3e-13)
        self.metrics["derivatives"] = {"maximum_jvp_assembly_error": maximum_jvp_error,
            "maximum_transition_error": maximum_transition_error, "maximum_boundary_slope_error": maximum_slope_error,
            "maximum_feedback_correction_norm": maximum_feedback_norm, "maximum_input_gain_ratio": maximum_input_ratio,
            "maximum_prefix_bound_ratio": maximum_prefix_ratio, "maximum_sliding_block_norm": maximum_window_norm,
            "final_product_norm": cell_norm(product @ self.vertices, self.layout), "dual_pairing_error": duality_error}

    def test_nonlinear_initial_and_input_differences_with_queue_times(self):
        alternative = np.zeros_like(self.initial)
        for start, active_end, stop in self.layout:
            alternative[active_end] = 1.
        other = sequence.forward(self.config, self.inputs, alternative, tolerance=2e-13)
        initial_distance = cell_norm(alternative - self.initial, self.layout)
        maximum_ratio, maximum_positive_time_ratio = 0., 0.
        np.testing.assert_array_equal(other["state"][0], alternative)
        self.assertEqual(other["state"].shape[0], len(self.inputs) + 1)
        np.testing.assert_array_equal(other["output_times"], other["state_times"][1:])
        np.testing.assert_allclose(other["state_times"], .1 * np.arange(len(self.inputs) + 1), atol=0., rtol=0.)
        for horizon in range(len(self.inputs) + 1):
            distance = cell_norm(other["state"][horizon] - self.trace["state"][horizon], self.layout)
            bound = state_bound(self.report, horizon) * initial_distance
            maximum_ratio = max(maximum_ratio, distance / bound)
            if horizon:
                maximum_positive_time_ratio = max(maximum_positive_time_ratio, distance / bound)
            self.assertLessEqual(distance, bound + 3e-13)
        forcing = .15 * np.cos(.23 * np.arange(len(self.inputs))[:, None] + np.arange(2))
        forced = sequence.forward(self.config, self.inputs + forcing, alternative, tolerance=2e-13)
        input_bound = self.report["bounded_input_gain"] * float(np.max(np.abs(forcing)))
        maximum_forced_ratio, maximum_input_only_ratio = 0., 0.
        for horizon in range(len(self.inputs) + 1):
            distance = cell_norm(forced["state"][horizon] - self.trace["state"][horizon], self.layout)
            bound = (self.report["within_block_amplification"] * self.report["block_contraction_bound"] ** (horizon // 8)
                     * initial_distance + input_bound)
            maximum_forced_ratio = max(maximum_forced_ratio, distance / bound)
            self.assertLessEqual(distance, bound + 3e-13)
            input_only_distance = cell_norm(forced["state"][horizon] - other["state"][horizon], self.layout)
            maximum_input_only_ratio = max(maximum_input_only_ratio, input_only_distance / input_bound)
            self.assertLessEqual(input_only_distance, input_bound + 3e-13)
        for trace in (self.trace, other, forced):
            self.assertLess(float(np.max(np.abs(trace["mass"] - 1.))), 1e-14)
            self.assertGreaterEqual(float(trace["state"].min()), 0.)
            for step_index, tape in enumerate(trace["tapes"]):
                for cell_index, (start, active_end, stop) in enumerate(self.layout):
                    self.assertEqual(trace["events"][step_index, cell_index], trace["state"][step_index + 1, stop - 1])
                    np.testing.assert_array_equal(trace["state"][step_index + 1, active_end:stop - 1], trace["state"][step_index, active_end + 1:stop])
                np.testing.assert_allclose(tape["centers"], self.config["beta"] + self.config["H"] @ (self.config["L"] @ trace["state"][step_index + 1]), atol=2e-16, rtol=0.)
        for step_index in range(len(self.inputs)):
            distance = cell_norm(forced["state"][step_index + 1] - self.trace["state"][step_index + 1], self.layout)
            self.assertLessEqual(float(np.max(np.abs(forced["events"][step_index] - self.trace["events"][step_index]))), .5 * distance + 3e-14)
            self.assertLessEqual(float(np.max(np.abs(forced["boundary"][step_index] - self.trace["boundary"][step_index]))), max(self.report["center_gains"]) * distance + 3e-13)
        self.metrics["finite_differences"] = {"maximum_same_input_bound_ratio": maximum_ratio,
            "maximum_positive_time_same_input_bound_ratio": maximum_positive_time_ratio,
            "maximum_forced_bound_ratio": maximum_forced_ratio, "maximum_input_only_bound_ratio": maximum_input_only_ratio,
            "input_sup_difference": float(np.max(np.abs(forcing))),
            "final_same_input_distance": cell_norm(other["state"][-1] - self.trace["state"][-1], self.layout),
            "initial_distance": initial_distance, "queue_only_initial_state": alternative}

    def test_composed_jvp_against_two_centered_difference_steps(self):
        initial_direction = np.sin(np.arange(len(self.initial)) + .2)
        for start, active_end, stop in self.layout:
            initial_direction[start:stop] -= initial_direction[start:stop].mean()
        initial_direction *= .1 / cell_norm(initial_direction, self.layout)
        input_direction = .2 * np.cos(.31 * np.arange(len(self.inputs))[:, None] + np.arange(2))
        tangent = sequence.jvp(self.trace, {"initial": initial_direction, "inputs": input_direction})
        maximum_errors = {name: 0. for name in sequence.OUTPUTS}
        for spacing in (2e-4, 1e-4):
            positive, negative = [sequence.forward(self.config, self.inputs + sign * spacing * input_direction,
                self.initial + sign * spacing * initial_direction, tolerance=2e-13) for sign in (1., -1.)]
            for name in sequence.OUTPUTS:
                difference = (positive[name] - negative[name]) / (2 * spacing)
                error = float(np.max(np.abs(tangent[name] - difference)))
                maximum_errors[name] = max(maximum_errors[name], error)
                np.testing.assert_allclose(tangent[name], difference, atol=3e-9, rtol=3e-6)
        np.testing.assert_array_equal(tangent["state"][0], initial_direction)
        self.metrics["centered_jvp_errors"] = maximum_errors

    def test_failed_sufficient_conditions_and_separate_solver_gate(self):
        short = stability.analyze(self.config, 1)
        self.assertFalse(short["admitted"])
        self.assertEqual(short["minorization"], 0.)
        self.assertGreater(short["block_contraction_bound"], 1.)
        self.assertIn("undecided", short["reason"])
        changed = copy.deepcopy(self.config)
        changed["Z"] *= 5000.
        large = stability.analyze(changed, 8)
        self.assertFalse(large["admitted"])
        self.assertGreaterEqual(large["drive_contraction"], 1.)
        changed = copy.deepcopy(self.config)
        changed["L"] = np.vstack([changed["L"], changed["L"][[0, 2]]])
        changed["H"] = np.pad(changed["H"], ((0, 0), (0, 2)))
        changed["Z"] = np.pad(changed["Z"], ((0, 0), (0, 2)))
        changed["readout_owners"] += [0, 1]
        for cell_index in range(2):
            changed["H"][cell_index, 2 * cell_index] += 512.
            changed["H"][cell_index, 4 + cell_index] -= 512.
        separated = stability.analyze(changed, 8)
        self.assertLess(separated["block_contraction_bound"], .5)
        self.assertGreater(separated["implementation_contraction_bound"], 1.)
        self.assertFalse(separated["admitted"])
        active_vertex = np.zeros_like(self.initial)
        for start, active_end, stop in self.layout:
            active_vertex[start] = 1.
        with self.assertRaisesRegex(model.DomainError, "Global contraction"):
            model.solve(changed, self.inputs[0], active_vertex)
        changed = copy.deepcopy(self.config)
        center_row = (changed["H"] @ changed["L"])[0, :self.layout[0][2]]
        changed["beta"][0] = changed["center_limit"] - center_row.max() + .01
        self.assertLess(changed["beta"][0] + center_row.min(), changed["center_limit"])
        with self.assertRaisesRegex(model.DomainError, "Full simplex"):
            stability.analyze(changed, 8)
        for block_length in (0, -1, True, 1.5):
            with self.assertRaises(model.DomainError):
                stability.analyze(self.config, block_length)
        self.metrics["failed_conditions"] = {"one_step_bound": short["block_contraction_bound"],
            "large_feedback_contraction": large["drive_contraction"],
            "separated_theorem_bound": separated["block_contraction_bound"],
            "separated_solver_bound": separated["implementation_contraction_bound"], "separated_admitted": separated["admitted"]}

    def test_zero_speed_width_and_tangent_norm_ignore_mass_gauges(self):
        changed = copy.deepcopy(self.config)
        for cell in changed["cells"]:
            cell["maximum_speed"] = cell["minimum_speed"]
        report = stability.analyze(changed, 8)
        self.assertTrue(report["admitted"])
        self.assertEqual(report["drive_contraction"], 0.)
        self.assertEqual(report["bounded_input_gain"], 0.)
        first = model.solve(changed, self.inputs[0], self.initial, tolerance=2e-13)
        second = model.solve(changed, self.inputs[0] + np.array([2., -3.]), self.initial, tolerance=2e-13)
        np.testing.assert_array_equal(first["state"], second["state"])
        np.testing.assert_array_equal(model.jvp(first, {"inputs": np.ones(2)})["state"], np.zeros_like(self.initial))
        matrix = independent_derivatives(self.trace["tapes"][0])["state_derivative"]
        shifted = matrix.copy()
        for cell_index, (start, active_end, stop) in enumerate(self.layout):
            shifted[:, start:stop] += np.cos(np.arange(len(self.initial)) + cell_index)[:, None]
        self.assertAlmostEqual(stability.tangent_block_bound(matrix, self.layout), stability.tangent_block_bound(shifted, self.layout), places=13)
        self.assertGreaterEqual(stability.tangent_block_bound(matrix, self.layout) + 1e-14, cell_norm(matrix @ self.vertices, self.layout))
        self.metrics["zero_speed_width"] = {"block_bound": report["block_contraction_bound"], "input_gain": report["bounded_input_gain"]}

    def test_minorization_above_one_is_rejected_without_clipping(self):
        original = self.config
        config = {"cells": [copy.deepcopy(original["cells"][1])], "physics": [copy.deepcopy(original["physics"][1])],
                  "L": original["L"][2:4, 4:10].copy(), "H": original["H"][1:2, 2:4].copy(),
                  "Z": original["Z"][1:2, 2:4].copy(), "W": np.array([[.15]]), "beta": np.array([.55]),
                  "readout_owners": [0, 0], "center_limit": 20.}
        config["cells"][0]["maximum_speed"] = config["cells"][0]["minimum_speed"]
        lower = stability.lower_transition(config["cells"][0])
        computed = float(np.linalg.matrix_power(lower, 256).min(axis=1).sum())
        if computed > 1.:
            with self.assertRaisesRegex(model.DomainError, "invalid uniform bound"):
                stability.analyze(config, 256)
        else:
            self.assertGreaterEqual(stability.analyze(config, 256)["block_contraction_bound"], 0.)
        def inflated_power(matrix, exponent):
            return np.full_like(matrix, (1 + 2e-13) / len(matrix))
        with patch.object(stability.np.linalg, "matrix_power", side_effect=inflated_power):
            with self.assertRaisesRegex(model.DomainError, "invalid uniform bound"):
                stability.analyze(config, 256)
        self.metrics["minorization_rounding"] = {"block_length": 256, "computed_minorization": computed,
            "actual_rounding_rejected": computed > 1., "injected_out_of_range_minorization_rejected": True}


if __name__ == "__main__":
    unittest.main(verbosity=2)
