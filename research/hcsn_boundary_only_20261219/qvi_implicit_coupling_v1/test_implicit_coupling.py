"""Synthetic checks with an independently assembled forward/root oracle."""

import copy
import json
import unittest
from unittest import mock

import numpy as np
from scipy.optimize import brentq, root

import implicit_coupling as model


def fixture(mixed_regimes=False):
    cells, physics, initial, layout = [], [], [], []
    offset = 0
    for cell_index in range(2):
        nodes, queue_length, time_step = 3 + cell_index, 1 + cell_index, .03
        physical = {"drift": .07 - .11 * cell_index, "diffusion": .27 + .03 * cell_index,
                    "discount": .9 + .1 * cell_index, "refractory": queue_length * time_step,
                    "reset_level": .8 + .1 * cell_index, "reward_slope": 1.1 + .2 * cell_index,
                    "event_cost": .012 + .005 * cell_index}
        decay = (physical["drift"] + np.sqrt(physical["drift"] ** 2
                 + 2 * physical["diffusion"] ** 2 * physical["discount"])) / physical["diffusion"] ** 2
        cells.append({"nodes": nodes, "queue_length": queue_length, "spacing": .35 - .05 * cell_index,
                      "step": time_step, "diffusion": physical["diffusion"], "minimum_speed": .12,
                      "maximum_speed": .75 + .15 * cell_index, "feature_decay": decay,
                      "feature_gain": physical["reward_slope"] / physical["discount"],
                      "weight_call": .28 + .05 * cell_index, "weight_risk": .47 - .05 * cell_index,
                      "reset_distribution": np.full(nodes, 1 / nodes)})
        physics.append(physical)
        values = np.arange(2, nodes + queue_length + 2, dtype=float)
        initial.extend(values / values.sum())
        layout.append((offset, offset + nodes, offset + nodes + queue_length))
        offset += nodes + queue_length
    readout, center_weights, local_weights = np.zeros((4, offset)), np.zeros((2, 4)), np.zeros((2, 4))
    for cell_index, (start, end, stop) in enumerate(layout):
        readout[2 * cell_index, start:end] = cells[cell_index]["spacing"] * np.arange(1, end - start + 1)
        readout[2 * cell_index + 1, end:stop] = 1.
        center_weights[cell_index, 2 * cell_index:2 * cell_index + 2] = (.7, -.3)
        local_weights[cell_index, 2 * cell_index:2 * cell_index + 2] = (.15, -.12)
    config = {"cells": cells, "physics": physics, "L": readout, "H": center_weights, "Z": local_weights,
              "W": np.array([[.2, .6], [-.45, .15]]), "beta": np.array([.35, 2.3 if mixed_regimes else .55]),
              "readout_owners": [0, 0, 1, 1], "center_limit": 20.}
    return config, np.array([.12, -.18]), np.array(initial), layout


def reference_boundary(physical, center):
    decay = (physical["drift"] + np.sqrt(physical["drift"] ** 2
             + 2 * physical["diffusion"] ** 2 * physical["discount"])) / physical["diffusion"] ** 2
    discount_factor = np.exp(-physical["discount"] * physical["refractory"])
    renewal = -np.expm1(-physical["discount"] * physical["refractory"])
    surplus = (renewal * (1 + decay * (physical["reset_level"] - center
               + physical["drift"] / physical["discount"]))
               + decay * physical["discount"] * physical["event_cost"] / physical["reward_slope"])
    if surplus <= 0:
        root_value = surplus / renewal
    else:
        root_value = brentq(lambda gap: renewal * gap + discount_factor * (np.expm1(-gap) + gap) - surplus,
                            surplus, min(surplus + discount_factor, surplus / renewal), xtol=1e-14, rtol=1e-14)
    return physical["reset_level"] - root_value / decay


def reference(config, inputs, initial, layout):
    def evaluate(drive):
        state = np.zeros_like(initial)
        for cell_index, (start, end, stop) in enumerate(layout):
            cell = config["cells"][cell_index]
            grid = cell["spacing"] * np.arange(1, cell["nodes"] + 1)
            scaled_grid = cell["feature_decay"] * grid
            call = cell["feature_gain"] / cell["feature_decay"] * (np.expm1(-scaled_grid) + scaled_grid)
            risk = (1 + scaled_grid) * np.exp(-scaled_grid)
            argument = drive[cell_index] - cell["weight_call"] * call + cell["weight_risk"] * risk
            speed = cell["minimum_speed"] + (cell["maximum_speed"] - cell["minimum_speed"]) / (1 + np.exp(-argument))
            diffusion_rate = cell["diffusion"] ** 2 / (2 * cell["spacing"] ** 2)
            for node in range(cell["nodes"]):
                down = diffusion_rate + speed[node] / cell["spacing"]
                up = diffusion_rate
                if node == cell["nodes"] - 1:
                    down += diffusion_rate
                    up = 0.
                mass = initial[start + node]
                state[start + node] += (1 - cell["step"] * (down + up)) * mass
                destination = start + node - 1 if node else stop - 1
                state[destination] += cell["step"] * down * mass
                if up:
                    state[start + node + 1] += cell["step"] * up * mass
            state[start:end] += initial[end] * cell["reset_distribution"]
            state[end:stop - 1] += initial[end + 1:stop]
        readout = config["L"] @ state
        centers = config["beta"] + config["H"] @ readout
        boundary = np.array([reference_boundary(physical, center)
                             for physical, center in zip(config["physics"], centers)])
        return state, boundary, readout

    def residual(drive):
        state, boundary, readout = evaluate(drive)
        return drive - inputs - config["W"] @ boundary - config["Z"] @ readout

    result = root(residual, inputs, options={"xtol": 1e-10})
    if not result.success or np.linalg.norm(residual(result.x), np.inf) > 1e-11:
        raise AssertionError("Independent root oracle did not converge")
    state, boundary, readout = evaluate(result.x)
    return {"state": state, "boundary": boundary, "events": state[[stop - 1 for _, _, stop in layout]], "drive": result.x}


def perturbed(config, inputs, initial, directions, scale):
    changed = copy.deepcopy(config)
    for name in ("W", "Z", "H", "beta"):
        changed[name] += scale * directions[name]
    for cell_index, cell in enumerate(changed["cells"]):
        for channel_index, name in enumerate(("weight_call", "weight_risk")):
            cell[name] += scale * directions["channels"][cell_index, channel_index]
    return changed, inputs + scale * directions["inputs"], initial + scale * directions["initial"]


class ImplicitCouplingTests(unittest.TestCase):
    metrics = {"maximum_jvp_fd_error": 0., "maximum_vjp_fd_error": 0., "maximum_duality_error": 0.,
               "maximum_mass_error": 0., "maximum_forward_reference_error": 0.}

    @classmethod
    def tearDownClass(cls):
        print("SYNTHETIC_METRICS " + json.dumps(cls.metrics, sort_keys=True, allow_nan=False))

    def test_independent_forward_and_all_parameter_directional_derivatives(self):
        generator = np.random.default_rng(684203)
        for mixed_regimes in (False, True):
            config, inputs, initial, layout = fixture(mixed_regimes)
            trace = model.solve(config, inputs, initial)
            independent = reference(config, inputs, initial, layout)
            seeds = {name: generator.normal(size=independent[name].shape) for name in independent}
            adjoint = model.vjp(trace, seeds)
            shapes = {name: adjoint[name].shape for name in adjoint}
            combined = {name: .2 * generator.normal(size=shape) for name, shape in shapes.items()}
            for name in ("H", "Z"):
                combined[name][~trace["mask"]] = 0.
            for start, end, stop in layout:
                combined["initial"][start:stop] -= combined["initial"][start:stop].mean()
            for name in independent:
                error = float(np.max(np.abs(trace[name] - independent[name])))
                self.metrics["maximum_forward_reference_error"] = max(self.metrics["maximum_forward_reference_error"], error)
                np.testing.assert_allclose(trace[name], independent[name], atol=3e-12, rtol=0.)
            for parameter in (*shapes, "combined"):
                directions = {name: values if parameter in (name, "combined") else np.zeros_like(values)
                              for name, values in combined.items()}
                tangent = model.jvp(trace, directions)
                forward_dot = sum(np.vdot(seeds[name], tangent[name]) for name in independent)
                reverse_dot = sum(np.vdot(adjoint[name], directions[name]) for name in shapes)
                duality_error = float(abs(forward_dot - reverse_dot))
                self.metrics["maximum_duality_error"] = max(self.metrics["maximum_duality_error"], duality_error)
                self.assertLess(duality_error, 2e-12)
                for spacing in (2e-5, 1e-5):
                    plus, minus = [reference(*perturbed(config, inputs, initial, directions, sign * spacing), layout)
                                   for sign in (1., -1.)]
                    finite_difference = {name: (plus[name] - minus[name]) / (2 * spacing) for name in independent}
                    for name in independent:
                        error = float(np.max(np.abs(tangent[name] - finite_difference[name])))
                        self.metrics["maximum_jvp_fd_error"] = max(self.metrics["maximum_jvp_fd_error"], error)
                        np.testing.assert_allclose(tangent[name], finite_difference[name], atol=3e-8, rtol=2e-6)
                    error = float(abs(reverse_dot - sum(np.vdot(seeds[name], finite_difference[name]) for name in independent)))
                    self.metrics["maximum_vjp_fd_error"] = max(self.metrics["maximum_vjp_fd_error"], error)
                    self.assertLess(error, 5e-8)

    def test_mass_positivity_queue_and_repeated_composition(self):
        config, inputs, initial, layout = fixture()
        for start, end, stop in layout:
            initial[start:stop] = 0.
            initial[start] = 1.
        for iteration in range(80):
            trace = model.solve(config, inputs + 3 * np.sin(iteration / 7), initial)
            self.assertGreaterEqual(trace["state"].min(), 0.)
            for cell_index, (start, end, stop) in enumerate(layout):
                error = abs(trace["state"][start:stop].sum() - 1.)
                self.metrics["maximum_mass_error"] = max(self.metrics["maximum_mass_error"], float(error))
                self.assertLess(error, 3e-14)
                self.assertEqual(trace["events"][cell_index], trace["state"][stop - 1])
                np.testing.assert_array_equal(trace["state"][end:stop - 1], initial[end + 1:stop])
            initial = trace["state"]

    def test_same_step_equation_and_initial_guess_independence(self):
        config, inputs, initial, layout = fixture()
        traces = [model.solve(config, inputs, initial, initial_drive=guess)
                  for guess in (inputs, np.array([-30., 30.]))]
        trace = traces[0]
        self.assertGreater(trace["contraction"], 0.)
        self.assertLess(trace["contraction"], 1.)
        np.testing.assert_allclose(traces[0]["drive"], traces[1]["drive"], atol=2e-12, rtol=0.)
        np.testing.assert_allclose(trace["drive"], inputs + config["W"] @ trace["boundary"]
                                   + config["Z"] @ (config["L"] @ trace["state"]), atol=1e-12, rtol=0.)
        previous_centers = config["beta"] + config["H"] @ (config["L"] @ initial)
        previous_boundaries = np.array([reference_boundary(physical, center)
                                        for physical, center in zip(config["physics"], previous_centers)])
        lagged = model.dynamic.forward(config, inputs[None, :], initial, previous_boundaries)
        self.assertGreater(np.max(np.abs(trace["state"] - lagged["x"][1])), 1e-5)

    def test_zero_feedback_is_the_explicit_limit(self):
        config, inputs, initial, layout = fixture()
        config["W"][:] = 0.
        config["Z"][:] = 0.
        for keep_center_readout in (True, False):
            if not keep_center_readout:
                config["H"][:] = 0.
            trace = model.solve(config, inputs, initial)
            self.assertEqual(trace["iterations"], 1)
            self.assertEqual(trace["contraction"], 0.)
            np.testing.assert_array_equal(trace["drive"], inputs)
            independent = reference(config, inputs, initial, layout)
            for name in independent:
                np.testing.assert_allclose(trace[name], independent[name], atol=2e-13, rtol=0.)
            if not keep_center_readout:
                explicit = model.dynamic.forward(config, inputs[None, :], initial, np.zeros(2))
                np.testing.assert_array_equal(trace["state"], explicit["x"][1])
                np.testing.assert_array_equal(trace["boundary"], explicit["b"][1])

    def test_failure_gates(self):
        config, inputs, initial, layout = fixture()
        with self.assertRaisesRegex(model.DomainError, "Unconverged") as failure:
            model.solve(config, inputs, initial, max_iterations=1)
        self.assertGreater(failure.exception.diagnostics["error_estimate"], 1e-12)
        for mode in ("noncontractive", "center", "locality", "mass", "negative", "cfl", "physics"):
            changed, state = copy.deepcopy(config), initial.copy()
            if mode == "noncontractive":
                changed["W"] *= 1e4
            elif mode == "center":
                changed["beta"][0] = 30.
            elif mode == "locality":
                changed["H"][0, 2] = .1
            elif mode == "mass":
                state[0] += .1
            elif mode == "negative":
                state[0], state[1] = -.1, state[1] + state[0] + .1
            elif mode == "cfl":
                changed["cells"][0]["maximum_speed"] = 100.
            else:
                changed["cells"][0]["feature_gain"] *= 2.
            with self.subTest(mode=mode), self.assertRaises(model.DomainError):
                model.solve(changed, inputs, state)
        with self.assertRaisesRegex(model.DomainError, "Ill-conditioned"):
            model.solve(config, inputs, initial, condition_limit=1.)
        trace = model.solve(config, inputs, initial)
        for matrix in (np.zeros((2, 2)), np.diag([1., 1e-14]), np.full((2, 2), np.nan)):
            corrupted = {**trace, "system": matrix}
            for differentiate, seed in ((model.jvp, {"inputs": np.ones(2)}), (model.vjp, {"drive": np.ones(2)})):
                with self.assertRaises(model.DomainError):
                    differentiate(corrupted, seed)
        for differentiate in (model.jvp, model.vjp):
            with self.assertRaises(model.DomainError):
                differentiate({**trace, "converged": False}, {})
        with self.assertRaisesRegex(model.DomainError, "preserve"):
            model.jvp(trace, {"initial": np.ones_like(initial)})

    def test_unconverged_scalar_root_is_rejected(self):
        config, inputs, initial, layout = fixture()
        layer, core = model.dynamic.modules()
        original = layer.boundary_map

        def unconverged(physical, center):
            answer = original(physical, center)
            answer["qvi"]["scaled_root_residual"] = 1.
            return answer

        with mock.patch.object(layer, "boundary_map", side_effect=unconverged):
            with self.assertRaisesRegex(model.DomainError, "Unconverged scalar"):
                model.solve(config, inputs, initial)


if __name__ == "__main__":
    unittest.main(verbosity=2)
