"""Communication, causality and constrained derivative regression checks."""

import copy
import unittest

import numpy as np

import boundary_only as model


def fixture():
    cell = {"nodes": 4, "spacing": 0.25, "step": 0.01, "diffusion": 0.3,
            "minimum_speed": 0.2, "maximum_speed": 0.8, "feature_decay": 2.0,
            "feature_gain": 1.0, "weight_call": 0.4, "weight_risk": 0.7,
            "reset_distribution": [0.0, 1.0, 0.0, 0.0]}
    cells = [dict(cell, queue_length=1), dict(cell, queue_length=2)]
    L = np.zeros((4, 11))
    L[0, :4] = L[2, 5:9] = np.arange(1, 5) * 0.25
    L[1, 4] = 1.0
    L[3, 9:] = 1.0
    config = {
        "cells": cells, "L": L, "readout_owners": [0, 0, 1, 1],
        "W": np.array([[0.0, 0.25], [-0.125, 0.0]]),
        "Z": np.array([[0.1, -0.1, 0.0, 0.0], [0.0, 0.0, 0.2, 0.1]]),
        "H": np.array([[0.3, -0.1, 0.0, 0.0], [0.0, 0.0, 0.25, -0.2]]),
        "beta": np.array([0.02, -0.03]), "B": np.diag([0.25, 0.3]),
        "alpha": 0.25, "filter_eta_limit": 1.0,
    }
    x0 = np.array([0.1, 0.2, 0.2, 0.2, 0.3,
                   0.15, 0.2, 0.15, 0.2, 0.15, 0.15])
    b0 = np.array([0.02, -0.03])
    time = np.arange(8)
    inputs = np.column_stack((np.sin(time / 3), np.cos(time / 4))) / 8
    return config, inputs, x0, b0


class BoundaryOnlyTests(unittest.TestCase):
    def test_every_probability_and_filter_bypass_is_rejected(self):
        config, u, x0, b0 = fixture()
        changes = (("Z", (0, 2)), ("H", (1, 0)),
                   ("L", (0, 5)), ("B", (0, 1)))
        for name, location in changes:
            with self.subTest(parameter=name):
                altered = copy.deepcopy(config)
                altered[name][location] = 1e-16
                with self.assertRaises(model.DomainError):
                    model.forward(altered, u, x0, b0)

    def test_sender_state_reaches_receiver_only_through_delayed_boundary(self):
        config, u, x0, b0 = fixture()
        changed = x0.copy()
        changed[0] += 0.05
        changed[3] -= 0.05
        base = model.forward(config, u, x0, b0)
        affected = model.forward(config, u, changed, b0)
        np.testing.assert_array_equal(base["x"][:2, 5:], affected["x"][:2, 5:])
        np.testing.assert_array_equal(base["b"][:3, 1], affected["b"][:3, 1])
        self.assertGreater(np.max(np.abs(base["x"][2, 5:] - affected["x"][2, 5:])), 1e-10)
        self.assertGreater(abs(base["b"][3, 1] - affected["b"][3, 1]), 1e-12)

        disconnected = copy.deepcopy(config)
        disconnected["W"][1, 0] = 0.0
        left = model.forward(disconnected, u, x0, b0)
        right = model.forward(disconnected, u, changed, b0)
        np.testing.assert_array_equal(left["x"][:, 5:], right["x"][:, 5:])
        np.testing.assert_array_equal(left["b"][:, 1], right["b"][:, 1])

    def test_mass_warm_state_and_update_order(self):
        config, u, x0, b0 = fixture()
        full = model.forward(config, u, x0, b0)
        reverse_order = model.forward(config, u, x0, b0, cell_order=(1, 0))
        first = model.forward(config, u[:3], x0, b0)
        second = model.forward(config, u[3:], first["x"][-1], first["b"][-1])
        for key in ("x", "b"):
            np.testing.assert_array_equal(full[key], reverse_order[key])
            np.testing.assert_array_equal(full[key], np.concatenate((first[key][:-1], second[key])))
        np.testing.assert_allclose(full["mass_change"], 0.0, atol=8e-15, rtol=0)

    def test_restricted_vjp_jvp_and_finite_difference(self):
        config, u, x0, b0 = fixture()
        trace = model.forward(config, u, x0, b0)
        xseed = np.linspace(-0.2, 0.7, x0.size)
        bseed = np.array([0.3, -0.4])
        eseed = np.column_stack((np.linspace(0.1, 0.3, len(u)),
                                np.linspace(-0.1, 0.2, len(u))))
        directions = {
            "W": np.array([[0.1, -0.3], [0.2, 0.1]]),
            "Z": np.array([[0.3, 0.1, 0.0, 0.0], [0.0, 0.0, -0.2, 0.1]]),
            "H": np.array([[0.1, -0.2, 0.0, 0.0], [0.0, 0.0, 0.3, -0.2]]),
            "beta": np.array([0.1, -0.2]),
            "u": np.sin(np.arange(u.size)).reshape(u.shape) / 10,
            "b0": np.array([-0.1, 0.2]),
        }
        vjp = model.reverse(trace, xseed, bseed, eseed)
        jvp = model.jvp(trace, directions)
        tangent = xseed @ jvp["dx"][-1] + bseed @ jvp["db"][-1] + np.sum(eseed * jvp["de"])
        adjoint = sum(np.sum(vjp[name] * value) for name, value in directions.items())
        self.assertAlmostEqual(float(tangent), float(adjoint), delta=2e-13)
        mask = model.parameter_mask(config)
        for name in ("Z", "H"):
            np.testing.assert_array_equal(vjp[name][~mask], 0)

        def objective(epsilon):
            perturbed = copy.deepcopy(config)
            for name in ("W", "Z", "H", "beta"):
                perturbed[name] += epsilon * directions[name]
            value = model.forward(perturbed, u + epsilon * directions["u"],
                                  x0, b0 + epsilon * directions["b0"])
            return xseed @ value["x"][-1] + bseed @ value["b"][-1] + np.sum(eseed * value["e"])

        epsilon = 1e-5
        difference = (objective(epsilon) - objective(-epsilon)) / (2 * epsilon)
        self.assertAlmostEqual(float(adjoint), float(difference), delta=2e-9)
        forbidden = {"H": np.zeros_like(config["H"])}
        forbidden["H"][0, 2] = 1e-16
        with self.assertRaises(model.DomainError):
            model.jvp(trace, forbidden)


if __name__ == "__main__":
    unittest.main()
