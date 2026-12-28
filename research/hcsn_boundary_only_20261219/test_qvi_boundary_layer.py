"""Independent local checks for the stationary implicit QVI boundary layer.

Set HCSN_QVI_EVIDENCE to a new JSON path to retain inputs, outputs and metrics.
These are small development cases; no frozen qualification seeds are used.
"""

import json
import math
import os
from pathlib import Path
import unittest

import numpy as np

import qvi_boundary_layer as layer


def physics():
    return {
        "drift": .1, "diffusion": .5, "discount": .8, "refractory": .4,
        "reset_level": 1., "reward_slope": 1.2, "event_cost": .15,
    }


def three_cell_problem():
    first = physics()
    second = {**first, "drift": -.06, "diffusion": .42, "discount": .65,
              "refractory": .6, "reset_level": .85,
              "reward_slope": .9, "event_cost": .11}
    third = {**first, "drift": .2, "diffusion": .6, "discount": 1.,
             "refractory": .3, "reset_level": 1.15,
             "reward_slope": 1.4, "event_cost": .2}
    weights = np.array([[.05, .12, -.03], [-.08, .02, .1], [.07, -.05, .04]])
    bias = np.array([.1, -.08, .05])
    return [first, second, third], weights, bias


def seam_center(p):
    discriminant = math.sqrt(p["drift"] ** 2 + 2 * p["diffusion"] ** 2 * p["discount"])
    decay = (p["drift"] + discriminant) / p["diffusion"] ** 2
    epsilon = -math.expm1(-p["discount"] * p["refractory"])
    return (p["reset_level"] + p["drift"] / p["discount"] + 1 / decay
            + p["discount"] * p["event_cost"] / (p["reward_slope"] * epsilon))


def serializable(value):
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, dict):
        return {key: serializable(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [serializable(item) for item in value]
    return value


class QviBoundaryLayerTests(unittest.TestCase):
    evidence = {}

    @classmethod
    def tearDownClass(cls):
        destination = os.environ.get("HCSN_QVI_EVIDENCE")
        if destination:
            with Path(destination).open("x") as stream:
                json.dump(serializable({"schema": "hcsn.qvi-layer.development-tests.v1",
                                        "cases": cls.evidence}),
                          stream, indent=2, allow_nan=False)
                stream.write("\n")

    def test_scalar_inverse_derivatives_and_qvi_across_seam(self):
        p = physics()
        expected = p["reset_level"] + np.array([-2., -.4, -1e-4, -1e-8, 0., 1e-8, .4, 2.])
        epsilon = -math.expm1(-p["discount"] * p["refractory"])
        rows = []
        for b in expected:
            inverse = layer.inverse_boundary(p, b)
            center = inverse["center"]
            forward = layer.boundary_map(p, center)
            step = 2e-6
            fd_forward = (layer.boundary_map(p, center + step)["boundary"]
                          - layer.boundary_map(p, center - step)["boundary"]) / (2 * step)
            fd_inverse = (layer.inverse_boundary(p, b + step)["center"]
                          - layer.inverse_boundary(p, b - step)["center"]) / (2 * step)
            states = np.array([b - .5, b, b + .1, b + 1., p["reset_level"]])
            diagnostics = layer.reference().diagnostics(states, forward["qvi"])
            row = {"requested_boundary": b, "center": center,
                   "returned_boundary": forward["boundary"], "branch": forward["regime"],
                   "center_derivative": forward["center_derivative"],
                   "inverse_derivative": inverse["boundary_derivative"],
                   "forward_finite_difference": fd_forward, "inverse_finite_difference": fd_inverse,
                   "states": states, "qvi_residual": diagnostics["qvi_residual"],
                   "value_matching_residual": diagnostics["value_matching_residual"]}
            rows.append(row)
            self.assertAlmostEqual(forward["boundary"], b, delta=2e-12)
            self.assertGreaterEqual(forward["center_derivative"], epsilon - 1e-13)
            self.assertLessEqual(forward["center_derivative"], 1. + 1e-13)
            self.assertAlmostEqual(forward["center_derivative"] * inverse["boundary_derivative"],
                                   1., delta=2e-12)
            # The seam is C1, with a one-sided second derivative jump, so its
            # central first-derivative error is O(step), not O(step**2).
            fd_tolerance = 1e-5 if abs(b - p["reset_level"]) < 1e-5 else 2e-8
            self.assertAlmostEqual(fd_forward, forward["center_derivative"], delta=fd_tolerance)
            self.assertAlmostEqual(fd_inverse, inverse["boundary_derivative"], delta=fd_tolerance)
            self.assertLess(float(np.max(np.abs(diagnostics["qvi_residual"]))), 2e-11)
            self.assertLess(abs(diagnostics["value_matching_residual"]), 2e-11)
        self.assertEqual(rows[0]["branch"], "positive_gap")
        self.assertEqual(rows[-1]["branch"], "immediate_cycle")
        at_seam = layer.boundary_map(p, seam_center(p))
        self.assertAlmostEqual(at_seam["boundary"], p["reset_level"], delta=2e-12)
        self.assertAlmostEqual(at_seam["center_derivative"], 1., delta=2e-12)
        self.evidence["scalar_regimes"] = {"physics": p, "rows": rows,
                                            "independent_seam_center": seam_center(p)}

    def test_three_cell_implicit_finite_difference_and_adjoint(self):
        physical, weights, bias = three_cell_problem()
        desired = np.array([physical[0]["reset_level"] - .35,
                            physical[1]["reset_level"] + .25,
                            physical[2]["reset_level"]])
        centers = np.array([layer.inverse_boundary(p, b)["center"]
                            for p, b in zip(physical, desired)])
        inputs = centers - bias - weights @ desired
        trace = layer.solve(physical, inputs, weights, bias, tolerance=1e-12)
        np.testing.assert_allclose(trace["boundary"], desired, rtol=0., atol=3e-12)
        self.assertLessEqual(trace["computed_error_estimate"], 1e-12)
        self.assertGreaterEqual(trace["computed_error_estimate"],
                                trace["fixed_point_residual"] / (1 - trace["contraction"]))
        self.assertIn("roundoff", trace["estimate_scope"])
        self.assertNotIn("boundary_error_bound", trace)
        cotangent = np.array([.7, -.4, .6])
        reverse = layer.reverse(trace, cotangent)
        step = 2e-6
        finite_differences = []
        parameter_names = []
        for name, shape in (("inputs", (3,)), ("bias", (3,)), ("weights", (3, 3))):
            for index in np.ndindex(shape):
                direction = np.zeros(shape)
                direction[index] = 1.
                plus, minus = {"inputs": inputs.copy(), "bias": bias.copy(), "weights": weights.copy()}, {
                    "inputs": inputs.copy(), "bias": bias.copy(), "weights": weights.copy()}
                plus[name] += step * direction
                minus[name] -= step * direction
                bp = layer.solve(physical, plus["inputs"], plus["weights"], plus["bias"],
                                 tolerance=1e-13)["boundary"]
                bm = layer.solve(physical, minus["inputs"], minus["weights"], minus["bias"],
                                 tolerance=1e-13)["boundary"]
                derivative = float(cotangent @ (bp - bm) / (2 * step))
                finite_differences.append(derivative)
                parameter_names.append((name, index))
                self.assertAlmostEqual(derivative, reverse[name][index], delta=6e-6)
        du = np.array([.17, -.12, .08])
        dbias = np.array([-.03, .04, -.02])
        dweights = np.array([[.01, -.025, .02], [.02, -.01, .005], [-.01, .015, .02]])
        tangent = layer.tangent(trace, du, dweights, dbias)
        pairing_left = float(cotangent @ tangent)
        pairing_right = float(reverse["inputs"] @ du + reverse["bias"] @ dbias
                              + np.sum(reverse["weights"] * dweights))
        self.assertAlmostEqual(pairing_left, pairing_right, delta=2e-14)
        bp = layer.solve(physical, inputs + step * du, weights + step * dweights,
                         bias + step * dbias, tolerance=1e-13)["boundary"]
        bm = layer.solve(physical, inputs - step * du, weights - step * dweights,
                         bias - step * dbias, tolerance=1e-13)["boundary"]
        tangent_fd = (bp - bm) / (2 * step)
        np.testing.assert_allclose(tangent, tangent_fd, rtol=0., atol=6e-6)
        np.testing.assert_array_equal(reverse["inputs"], reverse["bias"])
        other_initial = layer.solve(physical, inputs, weights, bias, initial=np.array([-2., 3., -.5]),
                                    tolerance=1e-12)
        np.testing.assert_allclose(other_initial["boundary"], trace["boundary"], rtol=0., atol=3e-12)
        ordering = np.array([2, 0, 1])
        reordered = layer.solve([physical[i] for i in ordering], inputs[ordering],
                                weights[np.ix_(ordering, ordering)], bias[ordering], tolerance=1e-12)
        np.testing.assert_allclose(reordered["boundary"], trace["boundary"][ordering], rtol=0., atol=3e-12)
        analytic = np.array([reverse[name][index] for name, index in parameter_names])
        self.evidence["implicit_derivative"] = {
            "physics": physical, "weights": weights, "bias": bias, "inputs": inputs,
            "desired_boundary": desired, "trace": trace, "cotangent": cotangent,
            "parameter_order": parameter_names, "reverse": reverse,
            "finite_difference": finite_differences,
            "maximum_vjp_fd_error": float(np.max(np.abs(analytic - finite_differences))),
            "input_direction": du, "bias_direction": dbias, "weight_direction": dweights,
            "tangent": tangent, "tangent_finite_difference": tangent_fd,
            "adjoint_pairing": [pairing_left, pairing_right],
            "other_initial_boundary": other_initial["boundary"],
            "permuted_boundary": reordered["boundary"],
        }

    def test_direct_connection_recovery_and_heldout_drives(self):
        physical, weights, bias = three_cell_problem()
        rng = np.random.default_rng(9041)
        centers = np.array([seam_center(p) for p in physical])
        inputs = centers + rng.uniform(-1.1, .9, (16, 3))
        boundaries = np.array([layer.solve(physical, row, weights, bias, tolerance=1e-13)["boundary"]
                               for row in inputs])
        original_inputs, original_boundaries = inputs.copy(), boundaries.copy()
        fitted = layer.identify_connections(physical, inputs, boundaries)
        np.testing.assert_array_equal(inputs, original_inputs)
        np.testing.assert_array_equal(boundaries, original_boundaries)
        np.testing.assert_allclose(fitted["weights"], weights, rtol=0., atol=3e-11)
        np.testing.assert_allclose(fitted["bias"], bias, rtol=0., atol=3e-11)
        self.assertEqual(fitted["optimizer_steps"], 0)
        self.assertEqual(fitted["observations"], ["external_drive", "boundary"])
        heldout_inputs = centers + rng.uniform(-1.4, 1.2, (5, 3))
        heldout_true = np.array([layer.solve(physical, row, weights, bias, tolerance=1e-13)["boundary"]
                                 for row in heldout_inputs])
        heldout_prediction = np.array([
            layer.solve(physical, row, fitted["weights"], fitted["bias"], tolerance=1e-13)["boundary"]
            for row in heldout_inputs])
        np.testing.assert_allclose(heldout_prediction, heldout_true, rtol=0., atol=5e-11)
        self.evidence["direct_connection_recovery"] = {
            "development_seed": 9041, "physics": physical, "weights": weights, "bias": bias,
            "training_inputs": inputs, "training_boundaries": boundaries, "fit": fitted,
            "heldout_inputs": heldout_inputs, "heldout_true_boundaries": heldout_true,
            "heldout_predicted_boundaries": heldout_prediction,
            "maximum_weight_error": float(np.max(np.abs(fitted["weights"] - weights))),
            "maximum_bias_error": float(np.max(np.abs(fitted["bias"] - bias))),
            "maximum_heldout_error": float(np.max(np.abs(heldout_prediction - heldout_true))),
        }

    def test_direct_fit_rejects_rank_deficiency_and_incompatible_observations(self):
        physical, weights, bias = three_cell_problem()
        repeated = np.tile([.8, .7, 1.], (8, 1))
        for boundaries in (repeated, repeated[:3], np.empty((0, 3))):
            with self.assertRaisesRegex(layer.DomainError, "identify affine"):
                layer.identify_connections(physical, np.zeros_like(boundaries), boundaries)
        rng = np.random.default_rng(9042)
        boundaries = np.array([p["reset_level"] for p in physical]) + rng.uniform(-.5, .5, (12, 3))
        centers = np.array([[layer.inverse_boundary(p, b)["center"]
                             for p, b in zip(physical, row)] for row in boundaries])
        inputs = centers - bias - boundaries @ weights.T
        corrupted = inputs.copy()
        corrupted[0, 0] += .05
        with self.assertRaisesRegex(layer.DomainError, "do not fit"):
            layer.identify_connections(physical, corrupted, boundaries)
        self.evidence["rejected_affine_observations"] = {
            "development_seed": 9042, "physics": physical, "weights": weights, "bias": bias,
            "boundaries": boundaries, "compatible_inputs": inputs, "corrupted_inputs": corrupted,
            "rank_deficient_samples": repeated,
        }

    def test_contraction_and_iteration_failures(self):
        physical, weights, bias = three_cell_problem()
        inputs = np.array([seam_center(p) for p in physical])
        failed_weights = []
        for matrix in (np.eye(3), np.array([[.6, -.5, 0.], [0., 0., 0.], [0., 0., 0.]])):
            with self.assertRaisesRegex(layer.DomainError, "row-sum contraction"):
                layer.solve(physical, inputs, matrix, bias)
            failed_weights.append(matrix)
        with self.assertRaisesRegex(layer.DomainError, "stopping estimate"):
            layer.solve(physical, inputs, weights, bias, max_iterations=1, tolerance=1e-13)
        for budget in (0, True, 1.5):
            with self.assertRaisesRegex(layer.DomainError, "integer iteration"):
                layer.solve(physical, inputs, weights, bias, max_iterations=budget)
        rng = np.random.default_rng(9043)
        boundaries = rng.uniform(.3, 1.6, (10, 3))
        centers = np.array([[layer.inverse_boundary(p, b)["center"]
                             for p, b in zip(physical, row)] for row in boundaries])
        outside = weights.copy()
        outside[0] = [1.05, 0., 0.]
        driven = centers - bias - boundaries @ outside.T
        with self.assertRaisesRegex(layer.DomainError, "row-sum contraction"):
            layer.identify_connections(physical, driven, boundaries)
        self.evidence["contraction_rejections"] = {
            "physics": physical, "uncontractive_weights": failed_weights,
            "direct_fit_boundaries": boundaries, "direct_fit_inputs": driven,
            "direct_fit_uncontractive_weights": outside,
        }

    def test_scalar_numerical_domain_guards(self):
        p = physics()
        cases = []
        for changes in ({"diffusion": 0.}, {"diffusion": 1e-200},
                        {"refractory": 1e-12}, {"event_cost": -1.}):
            invalid = {**p, **changes}
            with self.assertRaises(layer.DomainError):
                layer.inverse_boundary(invalid, .9)
            cases.append(changes)
        rejected = []
        for boundary in (float("inf"), float("nan"), 1e308, -1e308):
            with self.assertRaises(layer.DomainError) as caught:
                layer.inverse_boundary(p, boundary)
            rejected.append({"boundary": str(boundary), "error": str(caught.exception)})
        self.evidence["numerical_domain"] = {
            "physics": p, "invalid_physics_changes": cases, "rejected_boundaries": rejected,
        }


if __name__ == "__main__":
    unittest.main(verbosity=2)
