"""Independent Decimal roots, derivative checks and injected failure paths."""

from dataclasses import FrozenInstanceError
from decimal import Decimal, localcontext
import importlib.util
import json
import math
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import prepared_boundary as prepared


METRICS = {}
FLOAT_EPSILON = sys.float_info.epsilon
BASE = {"drift": -.2, "diffusion": .7, "discount": .3,
        "refractory": .1, "reset_level": 1., "reward_slope": 1.2,
        "event_cost": .08}


def scalar_reference():
    filename = Path(__file__).resolve().parents[1] / "qvi_boundary_layer.py"
    specification = importlib.util.spec_from_file_location("_prepared_test_reference", filename)
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    return module


def decimal_solution(geometry, delta):
    with localcontext() as context:
        context.prec = 90
        gap = Decimal.from_float(geometry.renewal_gap)
        discount = Decimal.from_float(geometry.refractory_discount)
        target = Decimal.from_float(delta)
        if target <= 0:
            root = target / gap
        else:
            lower = Decimal(0)
            upper = min(target / gap, (target + discount) / (gap + discount))
            for iteration in range(260):
                midpoint = (lower + upper) / 2
                value = gap * midpoint + discount * ((-midpoint).exp() - 1 + midpoint) - target
                if value <= 0:
                    lower = midpoint
                else:
                    upper = midpoint
            root = (lower + upper) / 2
        denominator = gap + discount * (1 - (-max(root, Decimal(0))).exp())
        derivative = gap / denominator
        boundary = Decimal.from_float(geometry.reset_level) - root / Decimal.from_float(geometry.decay_rate)
        return {"y": float(root), "boundary": float(boundary), "derivative": float(derivative)}


def seam(geometry):
    return (geometry.reset_level + geometry.drift_over_discount + 1 / geometry.decay_rate
            + geometry.cost_term / (geometry.decay_rate * geometry.renewal_gap))


class PreparedBoundaryTests(unittest.TestCase):
    def assert_decimal(self, geometry, output):
        reference = decimal_solution(geometry, output["delta"])
        root_error = abs(output["y"] - reference["y"])
        root_bound = 4 * output["root_tolerance"] + 64 * math.ulp(output["y"])
        self.assertLessEqual(root_error, root_bound)
        boundary_error = abs(output["boundary"] - reference["boundary"])
        self.assertLessEqual(boundary_error, root_bound / geometry.decay_rate
                             + 64 * math.ulp(reference["boundary"]))
        derivative_error = abs(output["center_derivative"] - reference["derivative"])
        derivative_bound = (64 * FLOAT_EPSILON
                            + geometry.refractory_discount / geometry.renewal_gap * root_bound)
        self.assertLessEqual(derivative_error, derivative_bound)
        self.assertLessEqual(output["computed_center_derivative_error_estimate"],
                             output["center_derivative_tolerance"])
        self.assertLessEqual(derivative_error, 4 * output["center_derivative_tolerance"]
                             + 64 * FLOAT_EPSILON)
        self.assertLessEqual(output["scaled_root_residual"], output["root_tolerance"])
        self.assertGreater(output["center_derivative"], 0.)
        self.assertLessEqual(output["center_derivative"], 1. + 8 * FLOAT_EPSILON)
        self.assertIsNone(output["work"]["lambertw_internal_iterations"])
        return root_error, boundary_error, derivative_error

    def test_fixed_geometry_is_copied_and_immutable(self):
        physics = dict(BASE)
        physics["reward_center"] = float("nan")
        geometry = prepared.prepare(physics)
        before = prepared.evaluate(geometry, .4)
        physics["drift"] = 100.
        physics["event_cost"] = 10.
        self.assertEqual(prepared.evaluate(geometry, .4), before)
        self.assertEqual(dict(geometry.physics), BASE)
        with self.assertRaises(FrozenInstanceError):
            geometry.reset_level = -1.
        METRICS["immutability"] = {"copied_physics": True, "frozen_geometry": True,
                                   "extra_reward_center_is_not_read": True}

    def test_decimal_and_existing_solver_on_regular_grid(self):
        reference = scalar_reference()
        maxima = [0., 0., 0.]
        reference_errors = [0., 0.]
        method_counts = {}
        count = 0
        for drift in (-1.2, -.2, .7):
            physics = {**BASE, "drift": drift}
            geometry = prepared.prepare(physics)
            for center in (-2., 0., 1., 4., 8.):
                output = prepared.evaluate(geometry, center)
                ordinary = reference.boundary_map(physics, center)
                errors = self.assert_decimal(geometry, output)
                maxima = [max(previous, current) for previous, current in zip(maxima, errors)]
                boundary_error = abs(output["boundary"] - ordinary["boundary"])
                derivative_error = abs(output["center_derivative"] - ordinary["center_derivative"])
                self.assertLessEqual(boundary_error, 8e-12 * max(1., abs(ordinary["boundary"])))
                self.assertLessEqual(derivative_error, 8e-12)
                reference_errors = [max(reference_errors[0], boundary_error),
                                    max(reference_errors[1], derivative_error)]
                method_counts[output["method"]] = method_counts.get(output["method"], 0) + 1
                count += 1
        METRICS["regular_grid"] = {"cases": count, "decimal_maximum_errors": maxima,
                                    "existing_solver_maximum_errors": reference_errors,
                                    "method_counts": method_counts}

    def test_small_renewal_gap_and_regime_seam_against_decimal(self):
        maxima = [0., 0., 0.]
        fallback_count = uncertain_count = count = 0
        minimum_gap = 1.
        for requested_gap in (1.01e-8, 1e-6, 1e-3, .1):
            physics = {**BASE, "refractory": -math.log1p(-requested_gap) / BASE["discount"],
                       "event_cost": requested_gap * .1 / BASE["discount"]}
            geometry = prepared.prepare(physics)
            minimum_gap = min(minimum_gap, geometry.renewal_gap)
            transition = seam(geometry)
            for offset in (-1e-3, -1e-7, -1e-11, 0., 1e-11, 1e-7, 1e-3):
                output = prepared.evaluate(geometry, transition + offset)
                errors = self.assert_decimal(geometry, output)
                maxima = [max(previous, current) for previous, current in zip(maxima, errors)]
                fallback_count += output["work"]["fallbacks"]
                uncertain_count += int(output["regime_uncertain"])
                count += 1
        METRICS["near_seam"] = {"cases": count, "minimum_renewal_gap": minimum_gap,
                                "decimal_maximum_errors": maxima, "fallback_cases": fallback_count,
                                "regime_uncertainty_flags": uncertain_count}

    def test_center_derivative_and_c1_but_not_c2_seam(self):
        geometry = prepared.prepare(BASE)
        transition = seam(geometry)
        expected_curvature = geometry.decay_rate * geometry.refractory_discount / geometry.renewal_gap
        left_curvature = []
        derivative_errors = []
        for step in (1e-3, 1e-5, 1e-7):
            left = prepared.evaluate(geometry, transition - step)
            right = prepared.evaluate(geometry, transition + step)
            self.assertEqual(left["regime"], "positive_gap")
            self.assertEqual(right["regime"], "immediate_cycle")
            self.assertEqual(right["center_derivative"], 1.)
            left_curvature.append((1 - left["center_derivative"]) / step)
        self.assertLess(abs(left_curvature[-1] / expected_curvature - 1), 1e-4)
        self.assertGreater(expected_curvature, 1.)
        for center in (-1., .2, transition - .1, transition + .1):
            step = 2e-5
            derivative = (prepared.evaluate(geometry, center - 2 * step)["boundary"]
                          - 8 * prepared.evaluate(geometry, center - step)["boundary"]
                          + 8 * prepared.evaluate(geometry, center + step)["boundary"]
                          - prepared.evaluate(geometry, center + 2 * step)["boundary"]) / (12 * step)
            error = abs(derivative - prepared.evaluate(geometry, center)["center_derivative"])
            derivative_errors.append(error)
            self.assertLess(error, 2e-9)
        METRICS["derivatives"] = {"finite_difference_maximum_error": max(derivative_errors),
                                  "left_curvature_sequence": left_curvature,
                                  "left_curvature_limit": expected_curvature, "right_curvature": 0.}

    def test_lambert_failures_are_reported_and_corrected(self):
        geometry = prepared.prepare(BASE)
        paths = []
        for candidate in (complex(float("nan")), complex(0., 1.), complex(-100.), complex(0.)):
            with patch.object(prepared, "lambertw", return_value=candidate) as mocked:
                output = prepared.evaluate(geometry, -.7)
            self.assertEqual(mocked.call_count, 1)
            self.assertEqual(output["work"]["lambertw_calls"], 1)
            self.assertGreater(output["work"]["root_function_evaluations"], 1)
            self.assertGreater(output["work"]["newton_steps"] + output["work"]["bisection_steps"], 0)
            self.assert_decimal(geometry, output)
            paths.append({"method": output["method"], "status": output["lambert_candidate_status"],
                          "work": output["work"], "fallback_reasons": output["fallback_reasons"]})
        with patch.object(prepared, "lambertw", side_effect=ValueError("injected")):
            output = prepared.evaluate(geometry, -.7)
        self.assertEqual(output["lambert_candidate_status"], "raised_ValueError")
        self.assert_decimal(geometry, output)
        paths.append({"method": output["method"], "status": output["lambert_candidate_status"],
                      "work": output["work"], "fallback_reasons": output["fallback_reasons"]})
        METRICS["injected_lambert_paths"] = paths

    def test_negative_branch_never_calls_lambert_and_failed_budget_retains_work(self):
        geometry = prepared.prepare(BASE)
        with patch.object(prepared, "lambertw", side_effect=AssertionError("Analytic branch called Lambert")):
            output = prepared.evaluate(geometry, seam(geometry) + 1.)
        self.assertEqual(output["method"], "analytic_cycle")
        self.assertEqual(output["work"]["lambertw_calls"], 0)
        self.assertEqual(output["work"]["root_function_evaluations"], 1)
        with patch.object(prepared, "lambertw", return_value=complex(float("nan"))), \
                patch.object(prepared, "NEWTON_STEPS", 0), patch.object(prepared, "BISECTION_STEPS", 0):
            with self.assertRaises(prepared.DomainError) as failed:
                prepared.evaluate(geometry, -.7)
        self.assertEqual(failed.exception.work["lambertw_calls"], 1)
        self.assertEqual(failed.exception.work["fallbacks"], 1)
        self.assertGreater(failed.exception.work["root_function_evaluations"], 0)
        self.assertIn("lambert_nonfinite", failed.exception.fallback_reasons)
        METRICS["failure_accounting"] = {"analytic_work": output["work"],
                                         "exhausted_budget_work": failed.exception.work,
                                         "failure_message": str(failed.exception)}

    def test_stable_surplus_and_piecewise_kernel_join(self):
        errors = []
        for root in (0., 1e-12, 1e-8, math.nextafter(1e-4, 0.), 1e-4,
                     math.nextafter(1e-4, math.inf), 1., 20.):
            with localcontext() as context:
                context.prec = 90
                exact_root = Decimal.from_float(root)
                exact = float((-exact_root).exp() - 1 + exact_root)
            error = abs(prepared._surplus(root) - exact)
            bound = (16 * FLOAT_EPSILON * (root * root if root < 1e-4 else root)
                     + math.ulp(0.))
            self.assertLessEqual(error, bound)
            errors.append({"root": root, "absolute_error": error, "rounding_allowance": bound})
        METRICS["surplus_kernel"] = errors

    def test_invalid_domains_are_explicitly_rejected(self):
        rejected = []
        for name, value in (("drift", float("nan")), ("diffusion", 0.), ("diffusion", 1e308),
                            ("discount", 0.), ("refractory", 1e-12), ("refractory", 1e308),
                            ("reward_slope", -1.), ("event_cost", 0.)):
            with self.assertRaises(prepared.DomainError):
                prepared.prepare({**BASE, name: value})
            rejected.append(name + ":" + str(value))
        geometry = prepared.prepare(BASE)
        for center in (float("nan"), float("inf"), -20.01, 20.01):
            with self.assertRaises(prepared.DomainError) as failed:
                prepared.evaluate(geometry, center)
            self.assertEqual(failed.exception.work["lambertw_calls"], 0)
        with self.assertRaises(prepared.DomainError):
            prepared.evaluate(BASE, 0.)
        METRICS["domain_rejections"] = {"physics": rejected, "bad_centers": 4,
                                        "wrong_geometry_type": True}


if __name__ == "__main__":
    outcome = unittest.main(exit=False, verbosity=2)
    print("PREPARED_BOUNDARY_METRICS " + json.dumps(METRICS, sort_keys=True), flush=True)
    raise SystemExit(0 if outcome.result.wasSuccessful() else 1)
