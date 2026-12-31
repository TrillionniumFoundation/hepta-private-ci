"""Hand-derived source checks only; no archived data, LP, filter or model imports."""
from fractions import Fraction
import math
import unittest

import numpy as np

from . import guard


class GuardContractTests(unittest.TestCase):
    def fixture(self, a=.125):
        prior = np.zeros((2, 48), dtype="<f4")
        prior[0, 0], prior[1, 0] = -.125, .125
        prior[0, 3] = -0.
        coefficients = np.zeros(12)
        coefficients[0] = a
        field = guard.materialize(prior, coefficients)
        h = np.zeros((1, 48))
        h[0, 0], h[0, 24], h[0, 25] = .25, .75, .25
        return prior, field, h

    def check(self, prior, field, h, budget=1., epsilon=Fraction(0)):
        return guard.certify(field, prior, h, np.array([1]), np.array([.1]),
                             np.ones(48), budget, epsilon)

    def test_exact_half_storage_cost_factor(self):
        prior, field, h = self.fixture(.1)
        result = self.check(prior, field, h)
        self.assertEqual(Fraction(result["cost_exact"]), Fraction(13421773, 67108864))
        self.assertEqual(Fraction(result["effective_stored_coefficients"][0]), Fraction(13421773, 134217728))
        self.assertTrue(result["combined_accepted"])

    def test_lock_includes_signed_zero_bytes(self):
        prior, field, h = self.fixture()
        self.assertEqual(field[:, :24].tobytes(), prior[:, :24].tobytes())
        changed = field.copy()
        changed[0, 3] = 0.
        self.assertFalse(self.check(prior, changed, h)["combined_accepted"])

    def test_exact_budget_boundary(self):
        prior, field, h = self.fixture()
        self.assertTrue(self.check(prior, field, h, .25)["combined_accepted"])
        result = self.check(prior, field, h, math.nextafter(.25, 0.))
        self.assertFalse(result["stored_budget_pass"])
        self.assertTrue(result["stored_margin_pass"])

    def test_complex_and_boolean_budget_refused(self):
        prior, field, h = self.fixture()
        for value in (complex(4, 0), np.complex128(4+1j), True, np.bool_(True)):
            with self.subTest(value=str(value)), self.assertRaises(ValueError):
                self.check(prior, field, h, value)

    def test_invalid_coefficient_refused(self):
        prior, _, _ = self.fixture()
        for value in (-1e-20, math.nan, math.inf, 1e40, 1+1j):
            coefficients = np.zeros(12, dtype=complex if isinstance(value, complex) else float)
            coefficients[0] = value
            with self.subTest(value=str(value)), self.assertRaises(ValueError):
                guard.materialize(prior, coefficients)

    def test_ideal_q_gate_is_separate(self):
        prior, field, h = self.fixture()
        result = self.check(prior, field, h, epsilon=Fraction(1, 4))
        self.assertTrue(result["stored_field_accepted"])
        self.assertFalse(result["ideal_q_margin_pass"])
        self.assertFalse(result["combined_accepted"])

    def test_elementary_farkas_sign(self):
        problem = dict(prior=np.zeros((2, 48), dtype="<f4"), h=np.zeros((1, 24)),
            indices=np.array([0]), signs=np.array([1]), margins=np.array([.1]), rms=np.ones(48))
        q = np.zeros((1, 24))
        q[0, 1] = 1.
        witness = guard.one_row_farkas(problem, q)
        self.assertEqual(Fraction(witness["positive_rhs_exact"]), Fraction.from_float(.1))
        self.assertTrue(all(Fraction(v) <= 0 for v in witness["projections_exact"]))
        q[0, 0], q[0, 1] = 1., 0.
        self.assertIsNone(guard.one_row_farkas(problem, q))

    def test_nonnegative_dual_has_one_sided_bound(self):
        problem = dict(prior=np.zeros((2, 48), dtype="<f4"), h=np.zeros((1, 24)),
            indices=np.zeros(354, dtype=int), signs=np.ones(354, dtype=int),
            margins=np.full(354, .1), rms=np.ones(48))
        q = np.zeros((1, 24))
        q[0, 1] = 1.
        multipliers = np.zeros(354)
        multipliers[0] = -100.
        proof = guard.dual_lower_bound(problem, q, multipliers)
        self.assertEqual(Fraction(proof["normalization_exact"]), 1)
        self.assertEqual(Fraction(proof["lower_bound_exact"]), 100*Fraction.from_float(.1))
        self.assertTrue(proof["weak_margin_budget_four_infeasible_proved"])


if __name__ == "__main__":
    unittest.main()
