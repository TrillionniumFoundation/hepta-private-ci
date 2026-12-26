"""Independent affine roots, frozen ownership, protected edits and failures."""

import unittest
import mpmath as mp
import numpy as np
from margin_edit import FixedPathMarginCurve, minimum_norm_edit

TIMES = [0, 0.25, 0.6, 1.1, 1.6]
PATHS = [
    [0, 0, 0, 0, 0],
    [0, 0.04, 0.075, 0.025, -0.02],
    [0, -0.025, 0.045, -0.035, 0.03],
]


def affine_reference(x, a=0.03, sigma=0.28, horizon=1.6, q=0.7):
    x, a, sigma, horizon, q = map(mp.mpf, [x, a, sigma, horizon, q])
    scale = sigma * mp.sqrt(horizon)
    root = mp.sqrt(a * a + 2 * q * sigma * sigma)
    z, d = a * horizon / scale, root * horizon / scale
    phi = lambda v: mp.exp(-v * v / 2) / mp.sqrt(2 * mp.pi)
    f = mp.ncdf((-x - a * horizon) / scale) + mp.exp(
        -2 * a * x / (sigma * sigma)
    ) * mp.ncdf((-x + a * horizon) / scale)
    g = mp.exp(-(a + root) * x / (sigma * sigma)) * mp.ncdf(
        (-x + root * horizon) / scale
    )
    g += mp.exp(-(a - root) * x / (sigma * sigma)) * mp.ncdf(
        (-x - root * horizon) / scale
    )
    aa = 2 * (phi(z) + z * mp.ncdf(z)) / scale
    bb = (a + root * (2 * mp.ncdf(d) - 1)) / (sigma * sigma) + 2 * phi(d) / scale
    k = aa / bb
    return (f - k * g) / (1 - k)


class MarginEditTests(unittest.TestCase):
    def test_inverse_matches_independent_100_digit_affine_targets(self):
        curve = FixedPathMarginCurve([0, 1.6], [0, 0], 0.03, 0.28, discount=0.7)
        with mp.workdps(100):
            for expected in [0.05, 0.2, 0.6]:
                target = float(affine_reference(expected))
                result = curve.solve(target)
                self.assertTrue(result["accepted"], result)
                self.assertAlmostEqual(result["margin"], expected, delta=2e-9)
                self.assertLessEqual(abs(result["residual"]), 1e-10)
                self.assertEqual(result["channel_evaluations"], len(result["history"]))
                self.assertGreaterEqual(
                    result["function_requests"], result["channel_evaluations"]
                )

    def test_polygon_roots_match_independent_refinement_and_target_order(self):
        for path in PATHS:
            curve = FixedPathMarginCurve(TIMES, path, 0.03, 0.28, discount=0.7)
            fine = FixedPathMarginCurve(
                TIMES, path, 0.03, 0.28, discount=0.7, nodes=384, time_nodes=64
            )
            roots = []
            for target in [0.2, 0.5, 0.8]:
                result = curve.solve(target)
                self.assertTrue(result["accepted"], result)
                roots.append(result["margin"])
                self.assertAlmostEqual(
                    fine.evaluate(result["margin"]).value, target, delta=2e-8
                )
            self.assertTrue(all(a > b for a, b in zip(roots, roots[1:])))

    def test_protected_single_edit_matches_projected_closed_form_and_risk(self):
        curve = FixedPathMarginCurve(TIMES, PATHS[1], 0.03, 0.28, discount=0.7)
        weights, feature = np.array([0.2, 0, 0]), np.array([1.0, 1.0, 0.5])
        original = weights.copy()
        result = curve.solve(0.4)
        self.assertTrue(result["accepted"])
        edit = minimum_norm_edit(
            weights, feature, result["margin"], protected_rows=[[1, 0, 0]]
        )
        self.assertTrue(edit["accepted"], edit)
        change = result["margin"] - feature @ weights
        expected = change * np.array([0.0, 1.0, 0.5]) / 1.25
        np.testing.assert_allclose(edit["delta"], expected, atol=2e-14, rtol=0)
        np.testing.assert_array_equal(weights, original)
        self.assertAlmostEqual(edit["proposed_weights"][0], weights[0], delta=1e-14)
        self.assertAlmostEqual(
            curve.evaluate(feature @ edit["proposed_weights"]).value, 0.4, delta=1e-10
        )
        self.assertFalse(edit["proposed_weights"].flags.writeable)

    def test_shared_constraints_rank_deficiency_and_conflicts(self):
        weights = [0.2, 0, 0]
        edit = minimum_norm_edit(
            weights,
            [[1, 1, 0], [1, 0, 1]],
            [0.3, 0.6],
            protected_rows=[[1, 0, 0], [1, 0, 0]],
        )
        self.assertTrue(edit["accepted"], edit)
        np.testing.assert_allclose(edit["delta"], [0, 0.1, 0.4], atol=2e-14, rtol=0)
        conflict = minimum_norm_edit(weights, [[1, 1, 0], [1, 1, 0]], [0.3, 0.5])
        self.assertFalse(conflict["accepted"])
        self.assertGreater(conflict["maximum_edit_residual"], 0.09)
        protected = minimum_norm_edit(
            weights, [1, 1, 0.5], 0.4, protected_rows=np.eye(3)
        )
        self.assertFalse(protected["accepted"])
        over_budget = minimum_norm_edit(
            weights, [1, 1, 0.5], 0.4, maximum_update_norm=0.001
        )
        self.assertFalse(over_budget["accepted"])
        self.assertIn("budget", over_budget["error"])
        zero = minimum_norm_edit(weights, [0, 0, 0], 0.1)
        self.assertFalse(zero["accepted"])

    def test_near_contact_inverse_conditioning_follows_quadratic_limit(self):
        curve = FixedPathMarginCurve([0, 1.6], [0, 0], 0.03, 0.28, discount=0.7)
        last_relative = None
        conditions = []
        for deficit in [1e-3, 1e-4, 1e-5]:
            target = 1 - deficit
            result = curve.solve(target, probability_tolerance=1e-12)
            self.assertTrue(result["accepted"], result)
            roots = [
                curve.solve(target + sign * 0.01 * deficit, probability_tolerance=1e-12)
                for sign in [-1, 1]
            ]
            self.assertTrue(all(row["accepted"] for row in roots))
            derivative = (roots[1]["margin"] - roots[0]["margin"]) / (0.02 * deficit)
            asymptotic = result["contact_asymptotic_inverse_sensitivity"]
            last_relative = abs(derivative / asymptotic - 1)
            conditions.append(abs(derivative))
            self.assertLess(derivative, 0)
        self.assertTrue(all(a < b for a, b in zip(conditions, conditions[1:])))
        self.assertLess(last_relative, 0.02)

    def test_invalid_targets_unreachable_bounds_and_budget_are_retained(self):
        curve = FixedPathMarginCurve([0, 1.6], [0, 0], 0.03, 0.28, discount=0.7)
        for target in [0, 1, float("nan")]:
            with self.assertRaises(ValueError):
                curve.solve(target)
        outside = curve.solve(0.5, margin_bounds=(0, 0.02))
        self.assertFalse(outside["accepted"])
        self.assertEqual(len(outside["history"]), 2)
        budget = curve.solve(0.37, max_iterations=1)
        self.assertFalse(budget["accepted"])
        self.assertGreater(budget["channel_evaluations"], 0)
        with self.assertRaises(ValueError):
            minimum_norm_edit([0.2, 0], [[1, 1]], [0.3, 0.4])

    def test_curve_owns_frozen_copies_of_supplied_path(self):
        times, path = np.array(TIMES), np.array(PATHS[1])
        curve = FixedPathMarginCurve(times, path, 0.03, 0.28, discount=0.7)
        risk, identity = curve.evaluate(0.2).value, curve.profile_identity
        path[:] += 0.5
        times[-1] += 1
        self.assertEqual(curve.evaluate(0.2).value, risk)
        self.assertEqual(curve.profile_identity, identity)


if __name__ == "__main__":
    unittest.main()
