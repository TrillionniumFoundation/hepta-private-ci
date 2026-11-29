"""Manufactured mathematical/serialization controls; no fresh model observations."""
from fractions import Fraction
import hashlib
import math
import struct
import unittest
from unittest.mock import patch
import exact_confirmation as C

RANGE = Fraction(985162418768771, 281474976710656)


def family(value):
    return {key: [float(value)] * C.N for key in C.STRATA}


def one(values):
    work = {}
    threshold = Fraction(160) * (RANGE + Fraction.from_float(1e-8)) ** C.N
    return C.summarize(values, threshold, work, lambda: None)


class ConfirmationTests(unittest.TestCase):
    def test_constant_gain_exact_product_and_complete_fixed_family(self):
        result = C.evaluate_family(family(0.1), {})
        self.assertTrue(result["all_eight_primary_tests_pass"])
        self.assertFalse(result["candidate_adoption_eligible"])
        self.assertFalse(result["original_empirical_gate_evaluated"])
        self.assertEqual(result["work"]["paired_words_checked"], 2048)
        self.assertEqual(result["work"]["families_completed"], 1)
        expected = (RANGE + Fraction.from_float(.1)) ** 512
        for row in result["strata"].values():
            self.assertEqual(row["product"], C.fingerprint(expected))
            self.assertEqual(row["sample_mean_exact"], C.exact_value(Fraction.from_float(.1)))
        self.assertLessEqual(len(C.canonical(result)), C.MAX_CERTIFICATE_BYTES)

    def test_positive_sample_mean_does_not_bypass_product_penalty(self):
        low = one([.034] * 512)
        high = one([.035] * 512)
        self.assertTrue(low["exact_sample_mean_above_delta"])
        self.assertFalse(low["product_mean_test_pass"])
        self.assertTrue(high["product_mean_test_pass"])

    def test_pinned_dyadic_ceiling_and_original_threshold_transition(self):
        a = 1 + Fraction(1, 50_000_000_000)
        err = 9 * Fraction(1, 2**50) * sum(a**j for j in range(6))
        span = 2*a**6 + sum(a**j for j in range(1, 7))/4 + 2*err + Fraction(1, 2**51)
        rational = Fraction(3_500_000_001, 10**9)
        self.assertLess(span, rational)
        self.assertLess(Fraction.from_float(math.nextafter(float(RANGE), -math.inf)), rational)
        self.assertLessEqual(rational, RANGE)
        result = C.evaluate_family(family(.04), {})
        self.assertEqual(result["bound"], dict(numerator=RANGE.numerator,
            denominator=RANGE.denominator, f64_hex=float(RANGE).hex()))
        self.assertTrue(result["all_eight_primary_tests_pass"])
        self.assertLess((5 + Fraction.from_float(.04))**512,
                        160 * (5 + Fraction.from_float(1e-8))**512)
        with self.assertRaises(ValueError):
            one([-math.nextafter(float(RANGE), math.inf)] + [.1] * 511)

    def test_single_bad_tail_vetoes_positive_mean_and_no_pooling(self):
        values = family(.1)
        values["23/OOD"][0] = -.051
        result = C.evaluate_family(values, {})
        row = result["strata"]["23/OOD"]
        self.assertTrue(row["product_mean_test_pass"])
        self.assertEqual(row["bad_tail_count"], 1)
        self.assertFalse(result["all_eight_primary_tests_pass"])
        boundary = one([-.05] + [.1] * 511)
        self.assertEqual(boundary["bad_tail_count"], 0)
        self.assertTrue(boundary["all_two_primary_tests_pass"])

    def test_large_products_never_use_overflowing_float_decisions(self):
        result = one([float(RANGE)] * 512)
        self.assertTrue(result["product_mean_test_pass"])
        self.assertEqual(result["product"], C.fingerprint((2 * RANGE) ** 512))
        with self.assertRaises(OverflowError):
            math.pow(float(2 * RANGE), 512)

    def test_zero_factor_and_subnormal_are_exact_without_decimal_limit(self):
        zero = one([-float(RANGE)] + [.1] * 511)
        self.assertEqual(zero["product"]["numerator_bits"], 0)
        self.assertFalse(zero["product_mean_test_pass"])
        tiny = math.ulp(0.)
        subnormal = one([tiny] * 512)
        expected = (RANGE + Fraction.from_float(tiny)) ** 512
        self.assertEqual(subnormal["product"], C.fingerprint(expected))
        self.assertGreater(subnormal["product"]["numerator_bits"], 500_000)
        self.assertFalse(subnormal["product_mean_test_pass"])

    def test_signed_zero_input_identity_is_lossless(self):
        positive, negative = one([0.] * 512), one([-0.] * 512)
        self.assertEqual(positive["product"], negative["product"])
        self.assertNotEqual(positive["paired_difference_f64_le_sha256"],
                            negative["paired_difference_f64_le_sha256"])
        self.assertEqual(negative["paired_difference_f64_le_sha256"],
                         hashlib.sha256(struct.pack("<d", -0.) * 512).hexdigest())

    def test_exact_zero_event_binomial_boundary_and_multiplicity(self):
        self.assertFalse(C.zero_event_tail_gate(504))
        self.assertTrue(C.zero_event_tail_gate(505))
        self.assertTrue(C.zero_event_tail_gate(512))
        self.assertEqual(Fraction(8, 160), Fraction(1, 20))

    def test_incomplete_corrupt_or_out_of_bound_inputs_never_complete(self):
        missing = family(.1)
        del missing["11/OOD"]
        with self.assertRaises(ValueError):
            C.evaluate_family(missing, {})
        for invalid in ([.1] * 511, [.1] * 513, [float("nan")] + [.1] * 511,
                        [math.nextafter(float(RANGE), math.inf)] + [.1] * 511, [True] + [.1] * 511):
            values = family(.1)
            values["11/IID"] = invalid
            work = {}
            with self.assertRaises(ValueError):
                C.evaluate_family(values, work)
            self.assertNotIn("families_completed", work)

    def test_interruption_and_complete_frame_limit_do_not_mark_completed(self):
        work = {}
        def stop():
            raise TimeoutError("manufactured whole-owner budget")
        with self.assertRaises(TimeoutError):
            C.evaluate_family(family(.1), work, stop)
        self.assertEqual(work, {"families_attempted": 1})
        work = {}
        with patch.object(C, "MAX_CERTIFICATE_BYTES", 1):
            with self.assertRaisesRegex(ValueError, "complete statistical certificate"):
                C.evaluate_family(family(.1), work)
        self.assertEqual(work["strata_completed"], 4)
        self.assertNotIn("families_completed", work)
        self.assertEqual(work["complete_certificate_encodings_attempted"], 1)


if __name__ == "__main__":
    unittest.main()
