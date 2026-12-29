"""Necessary rejection and noncontractive-domain regression tests."""
from fractions import Fraction
import unittest

from .domain_v2 import advance_error_bound, quantize_coefficients
from .driver import DomainError, SCALE


class FiniteDomainTests(unittest.TestCase):
    def test_real_row_above_one_can_have_valid_integer_row(self):
        self.assertEqual(quantize_coefficients((1., 2.**-30, 0., 1., 2.**-30)),
                         (SCALE, 0, 0, SCALE, 0))

    def test_integer_row_violation_is_still_rejected(self):
        for values in ((1., 1./SCALE, 0., .5, .5),
                       (.5, .5, 1./SCALE, .5, .5),
                       (.5, 0., .5, 1., 1./SCALE)):
            with self.subTest(values=values), self.assertRaises(DomainError):
                quantize_coefficients(values)

    def test_nonfinite_negative_and_bool_stay_rejected(self):
        for value in (float("nan"), float("inf"), -2.**-30, True, 1.+2.**-23):
            with self.subTest(value=str(value)), self.assertRaises(DomainError):
                quantize_coefficients((value, 0., 0., .5, .5))

    def test_noncontractive_real_trajectory_has_finite_bound(self):
        values = (1., 2.**-30, 0., 1., 2.**-30)
        words = quantize_coefficients(values)
        b = a = SCALE
        real_b = real_a = Fraction(1)
        bound = (Fraction(0), Fraction(0))
        db, coupling, rb, da, ra = map(Fraction, values)
        for unused in range(64):
            b, a = ((words[0]*b+words[1]*a+words[2]*SCALE)//SCALE,
                    (words[3]*a+words[4]*SCALE)//SCALE)
            real_b, real_a = db*real_b+coupling*real_a+rb, da*real_a+ra
            bound = advance_error_bound(values, bound)
            errors = (real_b-Fraction(b,SCALE), real_a-Fraction(a,SCALE))
            self.assertTrue(all(0 <= error <= limit for error, limit in zip(errors,bound)))
        self.assertGreater(real_b, 1)
        self.assertGreater(real_a, 1)
        self.assertEqual((b,a), (SCALE,SCALE))


if __name__ == "__main__":
    unittest.main()
