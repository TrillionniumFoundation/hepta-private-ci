"""End-to-end synthetic checks for shared-parameter implicit sequences."""

import copy
import json
import unittest
from unittest import mock

import numpy as np

import implicit_coupling as single_step
import sequence as model
from test_implicit_coupling import fixture, perturbed, reference


def temporal_inputs(base, horizon):
    return base + .25 * np.sin(.6 * np.arange(horizon)[:, None] + np.arange(len(base)))


def reference_sequence(config, inputs, initial, layout):
    states = [initial.copy()]
    outputs = {name: [] for name in ("boundary", "events", "drive")}
    for input_row in inputs:
        result = reference(config, input_row, states[-1], layout)
        states.append(result["state"])
        for name in outputs:
            outputs[name].append(result[name])
    return {"state": np.stack(states), **{name: np.stack(values) for name, values in outputs.items()}}


class SequenceTests(unittest.TestCase):
    metrics = {"maximum_forward_reference_error": 0., "maximum_jvp_fd_error": 0.,
               "maximum_vjp_fd_error": 0., "maximum_duality_error": 0., "maximum_mass_error": 0.}

    @classmethod
    def tearDownClass(cls):
        print("SEQUENCE_METRICS " + json.dumps(cls.metrics, sort_keys=True, allow_nan=False))

    def test_independent_end_to_end_differences_and_duality(self):
        generator = np.random.default_rng(914207)
        for horizon, mixed_regimes in ((1, False), (7, True)):
            config, base, initial, layout = fixture(mixed_regimes)
            inputs = temporal_inputs(base, horizon)
            trace = model.forward(config, inputs, initial)
            independent = reference_sequence(config, inputs, initial, layout)
            for name in independent:
                error = float(np.max(np.abs(trace[name] - independent[name])))
                self.metrics["maximum_forward_reference_error"] = max(self.metrics["maximum_forward_reference_error"], error)
                np.testing.assert_allclose(trace[name], independent[name], atol=2e-11, rtol=0.)
            seeds = {name: generator.normal(size=trace[name].shape) for name in independent}
            with mock.patch.object(single_step, "solve", side_effect=AssertionError("Derivative must reuse stored tapes")):
                adjoint = model.vjp(trace, seeds)
            combined = {name: .15 * generator.normal(size=values.shape) for name, values in adjoint.items()}
            for name in ("H", "Z"):
                combined[name][~trace["tapes"][0]["mask"]] = 0.
            for start, active_end, stop in layout:
                combined["initial"][start:stop] -= combined["initial"][start:stop].mean()
            for parameter in (*combined, "combined"):
                directions = {name: values if parameter in (name, "combined") else np.zeros_like(values)
                              for name, values in combined.items()}
                with mock.patch.object(single_step, "solve", side_effect=AssertionError("Derivative must reuse stored tapes")):
                    tangent = model.jvp(trace, directions)
                forward_dot = sum(np.vdot(seeds[name], tangent[name]) for name in independent)
                reverse_dot = sum(np.vdot(adjoint[name], directions[name]) for name in directions)
                error = float(abs(forward_dot - reverse_dot))
                self.metrics["maximum_duality_error"] = max(self.metrics["maximum_duality_error"], error)
                self.assertLess(error, 4e-12)
                for start, active_end, stop in layout:
                    np.testing.assert_allclose(tangent["state"][:, start:stop].sum(axis=1), 0., atol=2e-12, rtol=0.)
                for spacing in (2e-5, 1e-5):
                    plus, minus = [reference_sequence(*perturbed(config, inputs, initial, directions, sign * spacing), layout)
                                   for sign in (1., -1.)]
                    differences = {name: (plus[name] - minus[name]) / (2 * spacing) for name in independent}
                    for name in independent:
                        error = float(np.max(np.abs(tangent[name] - differences[name])))
                        self.metrics["maximum_jvp_fd_error"] = max(self.metrics["maximum_jvp_fd_error"], error)
                        np.testing.assert_allclose(tangent[name], differences[name], atol=4e-8, rtol=2e-6)
                    error = float(abs(reverse_dot - sum(np.vdot(seeds[name], differences[name]) for name in independent)))
                    self.metrics["maximum_vjp_fd_error"] = max(self.metrics["maximum_vjp_fd_error"], error)
                    self.assertLess(error, 1e-7)

    def test_composition_mass_queue_and_restart(self):
        config, base, initial, layout = fixture()
        inputs = temporal_inputs(base, 32)
        trace = model.forward(config, inputs, initial)
        current = initial
        for step_index, input_row in enumerate(inputs):
            explicit_composition = single_step.solve(config, input_row, current)
            for name in model.OUTPUTS:
                row = step_index + 1 if name == "state" else step_index
                np.testing.assert_array_equal(trace[name][row], explicit_composition[name])
            current = explicit_composition["state"]
        self.assertGreaterEqual(trace["state"].min(), 0.)
        error = float(np.max(np.abs(trace["mass"] - 1.)))
        self.metrics["maximum_mass_error"] = max(self.metrics["maximum_mass_error"], error)
        self.assertLess(error, 3e-14)
        for cell_index, (start, end, stop) in enumerate(layout):
            np.testing.assert_array_equal(trace["state"][1:, end:stop - 1], trace["state"][:-1, end + 1:stop])
            np.testing.assert_array_equal(trace["events"][:, cell_index], trace["state"][1:, stop - 1])
        self.assertEqual(trace["boundary"].shape, inputs.shape)
        np.testing.assert_array_equal(trace["state"][0], initial)
        np.testing.assert_array_equal(trace["output_times"], trace["state_times"][1:])
        first = model.forward(config, inputs[:11], initial)
        second = model.forward(config, inputs[11:], first["state"][-1])
        for name in model.OUTPUTS:
            prefix = first[name][:-1] if name == "state" else first[name]
            np.testing.assert_array_equal(trace[name], np.concatenate((prefix, second[name])))

    def test_time_zero_cost_and_causal_inputs(self):
        config, base, initial, layout = fixture()
        trace = model.forward(config, temporal_inputs(base, 5), initial)
        state_seed = np.zeros_like(trace["state"])
        state_seed[0] = np.arange(len(initial)) / len(initial)
        adjoint = model.vjp(trace, {"state": state_seed})
        np.testing.assert_array_equal(adjoint["initial"], state_seed[0])
        for name in (*model.SHARED_PARAMETERS, "inputs"):
            np.testing.assert_array_equal(adjoint[name], 0.)
        pulse = np.zeros_like(trace["inputs"])
        pulse[-1, 0] = 1.
        tangent = model.jvp(trace, {"inputs": pulse})
        for name in model.OUTPUTS:
            np.testing.assert_array_equal(tangent[name][:-1], 0.)
        self.assertGreater(np.linalg.norm(tangent["state"][-1]), 1e-5)

    def test_later_step_failure_and_rejected_tapes(self):
        config, base, initial, layout = fixture()
        changed, queue_only = copy.deepcopy(config), np.zeros_like(initial)
        changed["W"][:] = 0.
        changed["Z"] *= 1000.
        for start, end, stop in layout:
            queue_only[end] = 1.
        with self.assertRaisesRegex(model.DomainError, "step 1 rejected") as failure:
            model.forward(changed, temporal_inputs(base, 2), queue_only)
        self.assertEqual(failure.exception.completed_steps, 1)
        self.assertEqual(failure.exception.failed_step, 1)
        for differentiate in (model.jvp, model.vjp):
            with self.assertRaises(model.DomainError):
                differentiate(failure.exception.__dict__, {})
        trace = model.forward(config, temporal_inputs(base, 3), initial)
        for mode in ("truncated", "unconverged", "singular"):
            tapes = list(trace["tapes"])
            if mode == "truncated":
                tapes.pop()
            elif mode == "unconverged":
                tapes[-1] = {**tapes[-1], "converged": False}
            else:
                tapes[-1] = {**tapes[-1], "system": np.zeros_like(tapes[-1]["system"])}
            for differentiate in (model.jvp, model.vjp):
                with self.subTest(mode=mode), self.assertRaises(model.DomainError):
                    differentiate({**trace, "tapes": tuple(tapes)}, {})

    def test_invalid_sequence_arguments(self):
        config, base, initial, layout = fixture()
        for inputs in (np.empty((0, 2)), base, np.full((2, 2), np.nan), np.zeros((2, 3))):
            with self.assertRaises(model.DomainError):
                model.forward(config, inputs, initial)
        trace = model.forward(config, temporal_inputs(base, 2), initial)
        for directions in ({"b0": np.zeros(2)}, {"inputs": base}, {"initial": np.ones_like(initial)}):
            with self.assertRaises(model.DomainError):
                model.jvp(trace, directions)
        with self.assertRaises(model.DomainError):
            model.vjp(trace, {"state": initial})
        with self.assertRaises(model.DomainError):
            model.vjp(trace, {"initial_boundary": np.zeros(2)})


if __name__ == "__main__":
    unittest.main(verbosity=2)
