"""Cache provenance, field derivatives, and exact equilibrium checks."""

import json
from pathlib import Path
import sys
import unittest

import numpy as np

from build_cache import prepare
from model import AutonomousOscillator
from proof import derive

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from liquidity_field import channels_numpy, condition_numpy, prepare_numpy


class OscillatorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = AutonomousOscillator()

    def test_cache_is_reproducible_from_exact_centre_sum(self):
        self.assertEqual(prepare(), json.loads((HERE / "centre_coefficients.json").read_text()))

    def test_cached_values_match_parent_centre_numerically(self):
        static = prepare_numpy(HERE.parent / "liquidity_field_table_v1.json")
        conditioned = condition_numpy(static, np.array(static["mid"]))
        xs = np.array([-.95, -.3, 0., .05, .2, .25])
        reference = channels_numpy(conditioned, xs)[:, 1:]
        actual = np.array([self.model.channels(x) for x in xs])
        np.testing.assert_allclose(actual, reference, rtol=2e-14, atol=2e-14)

    def test_analytic_state_and_parameter_jacobians(self):
        epsilon = 1e-28
        for x, h in [(-.925, .4), (.225, .2), (0., .15), (.05, .14)]:
            state = np.array([x, h])
            field, jac, parameters = self.model.derivatives(state, 1.8, .03)
            np.testing.assert_array_equal(field, self.model.rhs(state, 1.8, .03))
            actual = np.concatenate((jac, parameters), axis=1)
            reference = np.empty_like(actual)
            for j in range(4):
                values = np.array([x, h, 1.8, .03], dtype=complex)
                values[j] += 1j * epsilon
                reference[:, j] = self.model.rhs(values[:2], values[2], values[3]).imag / epsilon
            np.testing.assert_allclose(actual, reference, rtol=5e-12, atol=1e-12)

    def test_unique_equilibrium_formula_and_trace_values(self):
        proof = derive()
        for row in proof["profiles"]:
            gain = row["gain"]
            state = self.model.equilibrium(gain)
            field, jac, _ = self.model.derivatives(state, gain)
            np.testing.assert_array_equal(field, np.zeros(2))
            self.assertAlmostEqual(float(np.trace(jac)), row["exact"]["trace"]["approximate_display_only"], delta=1e-14)
            self.assertAlmostEqual(float(np.linalg.det(jac)), row["exact"]["determinant"]["approximate_display_only"], delta=1e-14)

    def test_exact_sign_certificate(self):
        proof = derive()
        self.assertEqual(proof["status"], "pass")
        selected = next(row for row in proof["profiles"] if row["gain"] == 1.8)
        baseline = next(row for row in proof["profiles"] if row["gain"] == 1.62)
        self.assertTrue(selected["periodic_orbit_existence_via_PB"])
        self.assertTrue(baseline["checks"]["locally_asymptotically_stable"])


if __name__ == "__main__":
    unittest.main()
