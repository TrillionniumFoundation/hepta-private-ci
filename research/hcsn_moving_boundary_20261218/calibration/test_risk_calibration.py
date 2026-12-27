"""Reconstructed behavioral tests; no original result or timing is implied."""

from dataclasses import replace
import math
from pathlib import Path
import sys
import unittest

_ENTRY_ROOT = Path(__file__).resolve().parent
for _module_root in (_ENTRY_ROOT.parent, _ENTRY_ROOT):
    if str(_module_root) not in sys.path:
        sys.path.insert(0, str(_module_root))

import mpmath as mp
from scipy.integrate import quad
from moving_boundary import first_passage, hit_and_survival
from risk_calibration import RiskProblem, calibrate, calibrate_adam, slope_derivative


def high_precision(problem, velocity):
    with mp.workdps(70):
        x, a, sigma, horizon = (
            mp.mpf(problem.distance),
            mp.mpf(problem.drift) - mp.mpf(velocity),
            mp.mpf(problem.sigma),
            mp.mpf(problem.horizon),
        )
        phi = lambda z: mp.erfc(-z / mp.sqrt(2)) / 2
        scale = sigma * mp.sqrt(horizon)
        reflected = mp.exp(-2 * a * x / sigma**2) * phi((a * horizon - x) / scale)
        hit = phi((-x - a * horizon) / scale) + reflected
        derivative = 2 * x / sigma**2 * reflected
        residual = mp.log(hit / (1 - hit)) - (
            mp.log(mp.mpf(problem.target)) - mp.log(1 - mp.mpf(problem.target))
        )
        return float(hit), float(1 - hit), float(derivative), float(residual)


class CalibrationTests(unittest.TestCase):
    def setUp(self):
        self.problem = RiskProblem(0.32, 0.03, 0.25, 1.0, 0.5)

    def test_invalid_inputs_and_unattainable_probability_endpoints(self):
        for field, value in [
            ("distance", 0),
            ("sigma", 0),
            ("horizon", -1),
            ("target", 0),
            ("target", 1),
            ("drift", math.nan),
        ]:
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                replace(self.problem, **{field: value})

    def test_all_root_solvers_reach_tail_and_ordinary_targets(self):
        for q in [1e-12, 0.01, 0.1, 0.5, 0.9, 0.99, 1 - 1e-12]:
            problem = replace(self.problem, target=q)
            for method in ["bisect", "brent", "newton"]:
                with self.subTest(q=q, method=method):
                    result = calibrate(problem, method)
                    self.assertTrue(result["converged"], result)
                    self.assertLess(
                        abs(high_precision(problem, result["velocity"])[3]), 2e-8
                    )

    def test_derivative_matches_high_precision(self):
        for velocity in [-2, -0.2, 0.1, 0.5, 2.0]:
            reference = high_precision(self.problem, velocity)[2]
            actual = slope_derivative(self.problem, velocity)
            self.assertGreater(actual, 0)
            self.assertAlmostEqual(actual / reference, 1, delta=2e-13)

    def test_derivative_matches_density_integral(self):
        x, sigma, horizon = (
            self.problem.distance,
            self.problem.sigma,
            self.problem.horizon,
        )
        for velocity in [-0.3, 0.1, 0.6]:
            a = self.problem.drift - velocity

            def derivative_density(t):
                density = x * math.exp(-((x + a * t) ** 2) / (2 * sigma**2 * t))
                density /= sigma * math.sqrt(2 * math.pi * t**3)
                return density * (x + a * t) / sigma**2

            numerical, _ = quad(
                derivative_density, 0, horizon, epsabs=1e-12, epsrel=1e-12
            )
            self.assertAlmostEqual(
                numerical, slope_derivative(self.problem, velocity), delta=2e-11
            )

    def test_edit_matches_actual_affine_boundary(self):
        result = calibrate(self.problem)
        v, horizon = result["velocity"], self.problem.horizon
        actual = first_passage(
            [0, horizon],
            [0, v * horizon],
            self.problem.distance,
            self.problem.drift,
            self.problem.sigma,
            nodes=16,
        )
        self.assertAlmostEqual(actual.hit_probability, self.problem.target, delta=2e-12)

    def test_implicit_target_sensitivity(self):
        result = calibrate(self.problem)
        h = 1e-5
        plus = calibrate(replace(self.problem, target=0.5 + h))["velocity"]
        minus = calibrate(replace(self.problem, target=0.5 - h))["velocity"]
        self.assertAlmostEqual(
            (plus - minus) / (2 * h), result["d_velocity_d_target"], delta=1e-8
        )

    def test_drift_shift_translates_solution(self):
        reference = calibrate(self.problem)["velocity"]
        changed = calibrate(replace(self.problem, drift=self.problem.drift + 0.3))[
            "velocity"
        ]
        self.assertAlmostEqual(changed - reference, 0.3, delta=1e-12)

    def test_near_contact_can_require_large_edit(self):
        problem = replace(self.problem, distance=1e-5)
        result = calibrate(problem)
        self.assertTrue(result["converged"])
        self.assertLess(result["velocity"], -1000)
        self.assertLess(abs(high_precision(problem, result["velocity"])[3]), 1e-8)

    def test_protected_velocity_budget_can_be_infeasible(self):
        result = calibrate(
            replace(self.problem, target=0.999), velocity_limits=(-0.1, 0.1)
        )
        self.assertFalse(result["converged"])
        self.assertIn("not reachable", result["error"])

    def test_iteration_failure_retains_last_candidate(self):
        result = calibrate(self.problem, "bisect", max_iterations=1)
        self.assertFalse(result["converged"])
        self.assertIsNotNone(result["error"])
        self.assertTrue(math.isfinite(result["velocity"]))

    def test_adam_matches_independent_target_acceptance(self):
        result = calibrate_adam(self.problem, max_iterations=1000)
        self.assertTrue(result["converged"], result)
        self.assertGreater(result["backward_calls"], 0)
        self.assertLess(abs(high_precision(self.problem, result["velocity"])[3]), 2e-8)

    def test_adam_exhaustion_does_not_invent_backward_calls(self):
        result = calibrate_adam(self.problem, max_iterations=0)
        self.assertFalse(result["converged"])
        self.assertEqual(result["backward_calls"], 0)
        self.assertEqual(result["velocity"], self.problem.drift)

    def test_brent_returned_endpoints_have_zero_diagnostic_iterations(self):
        problem = RiskProblem(0.25, 0.0, 0.25, 1.0, 0.5)
        for endpoint, direction in [(-0.5, 1), (0.5, -1)]:
            hit, _ = hit_and_survival(
                problem.distance, -endpoint, problem.sigma, problem.horizon
            )
            # Put the mathematical root just inside the bracket but within the
            # fixed solver's endpoint tolerance; use the real SciPy solve.
            target = float(hit) + direction * 2e-14 * min(float(hit), 1 - float(hit))
            result = calibrate(
                replace(problem, target=target), velocity_limits=(-0.5, 0.5)
            )
            with self.subTest(endpoint=endpoint):
                self.assertTrue(result["converged"], result)
                self.assertEqual(result["velocity"], endpoint)
                self.assertEqual(result["iterations"], 0)
                self.assertLess(abs(result["logit_residual"]), 1e-8)

    def test_brent_interior_root_retains_iteration_diagnostic(self):
        result = calibrate(self.problem)
        self.assertTrue(result["converged"])
        self.assertNotIn(result["velocity"], result["initial_bracket_velocity"])
        self.assertGreater(result["iterations"], 0)


if __name__ == "__main__":
    unittest.main()
