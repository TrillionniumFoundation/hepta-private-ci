"""Check the numerical oracle and that the qualifier detects omitted gates."""
from fractions import Fraction
import math
import unittest
from unittest.mock import patch

import numpy as np

import qualify


class PortableRetentionWitnessTests(unittest.TestCase):
    def test_original_decimal_fixture_has_a_zero_drift_operation_order(self):
        prior = np.array([3e12, 1e12])
        candidate = prior+np.array([0.5, 1.0/6.0])
        profiles = qualify._dot2_profiles([1.0, -3.0], candidate)
        self.assertEqual(profiles["separate_multiply_add"], 0.0)
        self.assertGreater(abs(profiles["exact_accumulator"]), 1e-10)

    def test_exact_dyadic_family_covers_all_four_dot_orders(self):
        for exponent in range(32, 52):
            with self.subTest(exponent=exponent):
                scale = math.ldexp(1.0, exponent)
                unit = math.ulp(3*scale)
                candidate = [math.nextafter(3*scale, math.inf),
                             math.nextafter(scale, math.inf)]
                exact = Fraction.from_float(candidate[0])-3*Fraction.from_float(candidate[1])
                self.assertEqual(exact, -Fraction.from_float(unit)/2)
                profiles = qualify._dot2_profiles([1.0, -3.0], candidate)
                self.assertEqual(set(profiles.values()), {-unit, -unit/2})
                self.assertGreater(unit/2, 1e-10)
                positive = [3*scale+3*unit, scale+unit]
                self.assertEqual(set(qualify._dot2_profiles([1.0, -3.0], positive).values()), {0.0})

    def test_actual_gate_refuses_negative_and_returns_positive(self):
        for exponent in (40, 48, 50):
            with self.subTest(exponent=exponent):
                negative, positive = qualify._portable_retention_controls(exponent)
                self.assertTrue(negative["passed"], negative)
                self.assertTrue(positive["passed"], positive)
                self.assertTrue(negative["actual_candidate_matches_oracle"])
                self.assertEqual(positive["actual_materialized_drift"], 0.0)

    def test_omitted_retention_gate_is_detected(self):
        original = qualify.preserved_readout_proposal

        def omitted(*args, **kwargs):
            kwargs["retention_tolerance"] = 1.0
            return original(*args, **kwargs)

        with patch.object(qualify, "preserved_readout_proposal", omitted):
            for exponent in (40, 48, 50):
                negative, positive = qualify._portable_retention_controls(exponent)
                self.assertFalse(negative["passed"])
                self.assertTrue(positive["passed"])

    def test_always_rejecting_implementation_is_detected(self):
        with patch.object(qualify, "preserved_readout_proposal",
                          side_effect=ValueError("materialized candidate violates affine retention tolerance")):
            for exponent in (40, 48, 50):
                negative, positive = qualify._portable_retention_controls(exponent)
                self.assertFalse(negative["passed"])
                self.assertFalse(positive["passed"])

    def test_substituted_diagnostic_candidate_is_detected(self):
        original = qualify.preserved_readout_proposal

        def substituted(*args, **kwargs):
            candidate, metrics = original(*args, **kwargs)
            if kwargs.get("retention_tolerance") == 1.0:
                candidate = candidate.copy()
                candidate[0, 0] = math.nextafter(candidate[0, 0], math.inf)
            return candidate, metrics

        with patch.object(qualify, "preserved_readout_proposal", substituted):
            for exponent in (40, 48, 50):
                negative, positive = qualify._portable_retention_controls(exponent)
                self.assertFalse(negative["passed"])
                self.assertTrue(positive["passed"])


if __name__ == "__main__":
    unittest.main()
