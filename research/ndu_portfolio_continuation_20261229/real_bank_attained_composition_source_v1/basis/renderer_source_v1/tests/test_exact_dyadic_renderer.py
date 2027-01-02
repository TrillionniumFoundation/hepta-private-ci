"""Finite literal rounding boundaries and synthetic vectors; no models or owner."""
import hashlib
import json
from time import monotonic_ns
import unittest

from h36_p256_fixed_family_v1.inherited_work import Work, BudgetStop, OptimizationDeadline
from dyadic_is_renderer_v1 import render_pair
from dyadic_is_renderer_v1.words import Q, scaled_word, rounded_word, mixed_word


def repeated(word, count):
    return word.to_bytes(4, "little") * count


class ExactDyadicRendererTests(unittest.TestCase):
    def test_01_literal_word_domain_and_endpoints(self):
        self.assertEqual(scaled_word(0x3f800000, "image"), 1 << 149)
        self.assertEqual(scaled_word(0xbf800000, "speech"), -(1 << 149))
        self.assertEqual(scaled_word(0x80000000, "image"), 0)
        self.assertEqual(scaled_word(1, "speech"), 1)
        for word, kind in ((0x7f800000, "speech"), (0x7fc00000, "speech"),
                           (0x3f800001, "image"), (0xbf000000, "image"),
                           (True, "image"), (-1, "speech")):
            with self.assertRaises(ValueError):
                scaled_word(word, kind)
        for numerator in (True, (1 << 276) + 1, -(1 << 276) - 1):
            with self.assertRaises(ValueError):
                rounded_word(numerator)

    def test_02_normal_even_odd_ties_and_top_endpoint(self):
        base, half = 1 << 275, 1 << 251
        cases = ((base + half - 1, 0x3f000000),
                 (base + half, 0x3f000000),
                 (base + half + 1, 0x3f000001),
                 (base + 3 * half, 0x3f000002),
                 (-(base + half), 0xbf000000),
                 (-(base + 3 * half), 0xbf000002),
                 ((1 << 276) - half, 0x3f800000),
                 (-(1 << 276), 0xbf800000))
        for numerator, expected in cases:
            self.assertEqual(rounded_word(numerator), expected)

    def test_03_subnormal_normal_boundary_and_canonical_zero(self):
        transition = ((1 << 24) - 1) << 126
        cases = ((0, 0), (1 << 126, 0), ((1 << 126) + 1, 1),
                 (3 << 126, 2), (-(1 << 126), 0),
                 (transition - 1, 0x007fffff),
                 (transition, 0x00800000),
                 (-transition, 0x80800000))
        for numerator, expected in cases:
            self.assertEqual(rounded_word(numerator), expected)

    def test_04_exact_mixture_error_and_small_bank_boundary(self):
        self.assertEqual(mixed_word(0x3f800000, 0xbf800000, Q // 2, "speech"), (0, 0))
        self.assertEqual(mixed_word(0x3e800000, 0x3f400000, Q // 2, "image"),
                         (0x3f000000, 0))
        self.assertEqual(mixed_word(0x3f000000, 0x3f000001, Q // 2, "image"),
                         (0x3f000000, 1 << 251))
        self.assertEqual(mixed_word(0x3f000000, 0x3f000001, Q - 1, "image"),
                         (0x3f000000, 1 << 125))
        self.assertEqual(mixed_word(0x80000000, 0x80000000, Q, "speech"), (0, 0))
        for numerator in (-1, Q + 1, True):
            with self.assertRaises(ValueError):
                mixed_word(0, 0, numerator, "image")

    def test_05_full_synthetic_vectors_share_original_work(self):
        work = Work(100000000, monotonic_ns() + 20000000000)
        image_inputs = (repeated(0x3e800000, 784), repeated(0x3f400000, 784))
        image_trace = {}
        image = render_pair("image", *image_inputs, Q // 2, work=work, trace=image_trace)
        speech_inputs = (repeated(0x3f800000, 4096), repeated(0xbf800000, 4096))
        speech_trace = {}
        speech = render_pair("speech", *speech_inputs, Q // 2, work=work, trace=speech_trace)
        self.assertEqual(image.raw, repeated(0x3f000000, 784))
        self.assertEqual(speech.raw, repeated(0, 4096))
        self.assertEqual((work.units, work.attempted_units, work.calls), (5645504, 5645504, 8))
        for result, trace, original in ((image, image_trace, image_inputs),
                                        (speech, speech_trace, speech_inputs)):
            self.assertIs(trace["work"], work)
            self.assertIs(trace["inputs"][1], original[0])
            self.assertIs(trace["inputs"][2], original[1])
            self.assertTrue(trace["returned"])
            self.assertEqual(bytes(trace["pending_buffer"]), result.raw)
            metadata = json.loads(result.metadata_raw)
            self.assertEqual(metadata["output_sha256"], hashlib.sha256(result.raw).hexdigest())
            self.assertEqual(result.metadata_sha256, hashlib.sha256(result.metadata_raw).hexdigest())
            self.assertEqual(metadata["maximum_absolute_error_numerator"], 0)
            self.assertEqual(metadata["execution_permission"], "DENY_ALL")

    def test_06_zero_budget_and_complete_output_before_late_failure(self):
        left, right = repeated(0x3e800000, 784), repeated(0x3f400000, 784)
        zero = Work(0, monotonic_ns() + 20000000000)
        zero_trace = {}
        with self.assertRaises(BudgetStop):
            render_pair("image", left, right, Q // 2, work=zero, trace=zero_trace)
        self.assertEqual((zero.units, zero.attempted_units, zero.calls), (0, 98304, 1))
        self.assertIsNone(zero_trace["output_raw"])
        self.assertIsInstance(zero_trace["primary"], BudgetStop)
        work = Work(100000000, monotonic_ns() + 20000000000)
        trace = {}
        original_check = work.check
        def late_check():
            if trace.get("provisional") is not None:
                work.expired = True
            original_check()
        work.check = late_check
        with self.assertRaises(OptimizationDeadline):
            render_pair("image", left, right, Q // 2, work=work, trace=trace)
        self.assertEqual((work.units, work.calls), (1107136, 4))
        self.assertFalse(trace["returned"])
        self.assertTrue(trace["attempted"][-1]["returned"])
        self.assertEqual(trace["provisional"].raw, repeated(0x3f000000, 784))
        self.assertEqual(trace["output_raw"], trace["provisional"].raw)
        self.assertEqual(trace["valid_bytes"], 3136)
        self.assertIsInstance(trace["primary"], OptimizationDeadline)


if __name__ == "__main__":
    unittest.main()
