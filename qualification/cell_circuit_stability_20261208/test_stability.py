"""Behavioral checks for exact comparisons and counterexample experiments."""

from fractions import Fraction as Q
import json
from pathlib import Path
import subprocess
import sys
import unittest

from experiment import MATRIX, WEIGHTS, asynchronous, run
from stability import check_gain, matvec, perturbation_bound, weighted_norm


class StabilityTests(unittest.TestCase):
    def test_exact_boundary_and_sub_float_margin(self):
        tiny = Q(1, 10 ** 40)
        self.assertTrue(check_gain([[Q(3, 4)]], [1], Q(3, 4))["passed"])
        self.assertFalse(check_gain([[Q(3, 4) + tiny]], [1], Q(3, 4))["passed"])

    def test_weighted_gain_controls_pairwise_perturbations(self):
        for a in range(-5, 6):
            for b in range(-5, 6):
                difference = (Q(a, 7), Q(b, 3))
                self.assertLessEqual(weighted_norm(matvec(MATRIX, difference), WEIGHTS),
                                     Q(3, 4) * weighted_norm(difference, WEIGHTS))
        self.assertFalse(check_gain(MATRIX, (1, 1), "3/4")["passed"])
        self.assertTrue(check_gain(MATRIX, WEIGHTS, "3/4")["passed"])

    def test_malformed_or_inexact_inputs_are_rejected(self):
        cases = [([], [], 0), ([[1, 2]], [1], 0), ([[-1]], [1], 0),
                 ([[0]], [0], 0), ([[0]], [1], 1), ([[0]], [1], -1),
                 ([[0.5]], [1], "3/4"), ([[True]], [1], "3/4")]
        for matrix, weights, kappa in cases:
            with self.subTest(case=(matrix, weights, kappa)):
                with self.assertRaises((ValueError, TypeError)):
                    check_gain(matrix, weights, kappa)
        with self.assertRaises(ValueError):
            perturbation_bound(-1, "1/2")

    def test_perturbation_bound_scales_and_is_tight(self):
        for kappa in (Q(0), Q(1, 2), Q(9, 10)):
            for epsilon in (Q(0), Q(1, 7), Q(2)):
                fixed_point_shift = 3 * epsilon / (1 - kappa)
                self.assertEqual(weighted_norm((fixed_point_shift,), (3,)),
                                 perturbation_bound(epsilon, kappa))

    def test_experiments_and_asynchronous_limits(self):
        report = run()
        self.assertTrue(report["all_expected_checks"])
        self.assertTrue(any(r["synchronous_per_event_rate_fails"]
                            for r in report["asynchronous"]))
        self.assertFalse(asynchronous(0, mode="unfair")["fair_window_verified"])
        self.assertFalse(asynchronous(0, mode="stale_forever")["bounded_age_verified"])

    def test_cli_rejected_gain_has_nonzero_exit(self):
        payload = {"matrix": [["5/4"]], "weights": [1], "kappa": "3/4", "epsilon": "1/8"}
        process = subprocess.run([sys.executable, str(Path(__file__).with_name("stability.py")), "-"],
                                 input=json.dumps(payload), text=True, capture_output=True, check=False)
        self.assertEqual(process.returncode, 1)
        result = json.loads(process.stdout)
        self.assertEqual((result["passed"], result["conditional_perturbation_bound"]), (False, None))


if __name__ == "__main__":
    unittest.main()
