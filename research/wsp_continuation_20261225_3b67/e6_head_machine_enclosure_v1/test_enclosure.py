"""Twelve frozen synthetic fixture classes. Prepared, not yet executed.

Expected words and rational equalities are specified independently here. No
model, dataset, checkpoint, NumPy, Torch, or native provider is imported.
"""

from copy import deepcopy
from fractions import Fraction
import unittest

import enclosure as m


ONE = 0x3ff0000000000000
TWO = 0x4000000000000000
HALF = 0x3fe0000000000000
HALF_ULP_ONE = 0x3ca0000000000000
MIN_SUB = 1
MAX_FINITE = 0x7fefffffffffffff
SIGN = 0x8000000000000000
PROFILE = {
    "schema": "hepta.e6.head147.sequential-rn64-specification.v1",
    "kind": "mathematical-program",
    "binary_precision": 53,
    "exponent_bits": 11,
    "rounding": "nearest-ties-even-after-each-operation",
    "subnormals": "gradual-input-and-output",
    "fma": False,
    "excess_precision": False,
    "initial_accumulator_word": "0000000000000000",
    "product_order": "j=0,1,...,47",
    "sum_order": "left-fold-of-separately-rounded-products",
    "bias_order": "one-separate-rn-add-after-the-48th-product-add",
    "hidden_extent": 48,
    "editable_rows": 3,
    "overflow": "reject-nonfinite-results",
    "actual_backend_qualification": "none",
}


def blob(words):
    return b"".join(w.to_bytes(8, "little") for w in words).hex()


def put(request, name, index, word):
    raw = bytearray.fromhex(request["buffers"][name])
    raw[index * 8:(index + 1) * 8] = word.to_bytes(8, "little")
    request["buffers"][name] = raw.hex()


def base_request():
    return {
        "schema": "hepta.e6.head147.machine-enclosure.request.v1",
        "scope": "specified-sequential-program-only",
        "numeric_profile": deepcopy(PROFILE),
        "e6_source_sha256": "c91ef40c484000e2a2b923425467c03fbbfb4e15a1f54856f6c850f9242c8e26",
        "buffers": {
            "hidden_before": blob([ONE] + [0] * 47),
            "hidden_after": blob([ONE] + [0] * 47),
            "w2_before": blob([ONE] + [0] * 191),
            "w2_after": blob([TWO] + [0] * 191),
            "b2_before": blob([0] * 4), "b2_after": blob([0] * 4),
            "baseline_scores": blob([0, ONE, 0, 0, 0, 0]),
            "protected_scores_after": blob([0, 0, 0]),
            "planned_delta": None,
        },
        "mask": [True] * 6,
        "desired_action": 1,
    }


def rational(encoded):
    if set(encoded) != {"numerator", "denominator"}:
        raise AssertionError("unexpected rational output schema")
    if type(encoded["numerator"]) is not str or type(encoded["denominator"]) is not str:
        raise AssertionError("rational output must preserve integer strings")
    return Fraction(int(encoded["numerator"]), int(encoded["denominator"]))


class EnclosureFixtures(unittest.TestCase):
    def assert_unprivileged(self, result):
        self.assertIsNone(result["decision"])
        for key in ("adoption_authorized", "quality_evaluated", "actual_e6_action_certified",
                    "actual_numeric_profile_qualified"):
            self.assertIs(result[key], False)
        for key in ("model_calls", "native_calls", "core_calls", "rn_reference_calls"):
            self.assertEqual(result[key], 0)

    def test_01_finite_word_interpretation(self):
        self.assertEqual(m.decode_word(ONE), Fraction(1))
        self.assertEqual(m.decode_word(MIN_SUB), Fraction(1, 1 << 1074))
        self.assertEqual(m.decode_word(SIGN), Fraction(0))
        self.assertEqual(m.decode_word(MAX_FINITE), Fraction(((1 << 53) - 1) * (1 << 971)))
        for bad in (0x7ff0000000000000, 0x7ff8000000000001, True, -1, 1 << 64):
            with self.subTest(bad=bad), self.assertRaises(m.ContractError):
                m.decode_word(bad)

    def test_02_independent_nearest_even_midpoints(self):
        self.assertEqual(m.round_fraction(Fraction(1) + Fraction(1, 1 << 53)), ONE)
        self.assertEqual(m.round_fraction(Fraction(1) + Fraction(3, 1 << 53)), ONE + 2)
        self.assertEqual(m.round_fraction(Fraction(1) - Fraction(1, 1 << 54)), ONE)
        self.assertEqual(m.round_fraction(Fraction(1) - Fraction(3, 1 << 54)), ONE - 2)
        with self.assertRaises(m.ContractError):
            m.round_fraction(Fraction(1 << 8192))
        with self.assertRaises(m.ContractError):
            m.round_fraction(True)

    def test_03_subnormal_and_signed_zero(self):
        self.assertEqual(m.multiply_words(MIN_SUB, HALF), 0)
        self.assertEqual(m.multiply_words(SIGN | MIN_SUB, HALF), SIGN)
        self.assertEqual(m.round_fraction(Fraction(3, 1 << 1075)), 2)
        self.assertEqual(m.round_fraction(Fraction(-3, 1 << 1075)), SIGN | 2)
        self.assertEqual(m.add_words(SIGN, SIGN), SIGN)
        self.assertEqual(m.add_words(SIGN, 0), 0)
        self.assertEqual(m.multiply_words(SIGN, SIGN | ONE), 0)
        self.assertEqual(m.add_words(ONE, SIGN | ONE), 0)

    def test_04_finite_overflow_boundary(self):
        threshold = Fraction((1 << 1024) - (1 << 970))
        self.assertEqual(m.round_fraction(threshold - (1 << 969)), MAX_FINITE)
        for exact in (threshold, -threshold):
            with self.subTest(sign=exact > 0), self.assertRaises(m.RNOverflow):
                m.round_fraction(exact)
        with self.assertRaises(m.RNOverflow):
            m.add_words(MAX_FINITE, MAX_FINITE)

    def test_05_reduction_order_is_not_universal(self):
        large = 0x4340000000000000  # exactly 2**53, specified independently
        hidden = [ONE] * 3 + [0] * 45
        first = m.sequential_reference([large, ONE, SIGN | large] + [0] * 45, hidden, 0)
        second = m.sequential_reference([large, SIGN | large, ONE] + [0] * 45, hidden, 0)
        self.assertEqual(first["word"], "0000000000000000")
        self.assertEqual(second["word"], "3ff0000000000000")
        for output in (first, second):
            self.assertEqual((output["rn_mul"], output["rn_add"]), (48, 49))
            self.assertEqual((output["model_calls"], output["native_calls"], output["core_calls"]), (0, 0, 0))

    def test_06_baseline_word_anchor_has_directed_error(self):
        request = base_request()
        for name in ("hidden_before", "hidden_after"):
            put(request, name, 1, ONE)
        for name in ("w2_before", "w2_after"):
            put(request, name, 1, HALF_ULP_ONE)
        result = m.review_head_edit(request)
        self.assert_unprivileged(result)
        row = result["rows"][0]
        half = Fraction(1, 1 << 53)
        self.assertEqual(rational(row["old_ideal"]), 1 + half)
        self.assertEqual(rational(row["baseline_error_exact"]), -half)
        self.assertEqual(rational(row["saved_delta_response_exact"]), 1)
        lower, upper = map(rational, row["nu_interval"])
        self.assertEqual((lower + upper) / 2, half)
        score_lower, score_upper = map(rational, row["new_score_interval"])
        self.assertLessEqual(score_lower, 2)
        self.assertGreaterEqual(score_upper, 2)
        self.assertTrue(result["conditional_argmax"]["proved_for_supplied_intervals"])
        self.assertEqual(result["conditional_program_rn_operations"], 291)

    def test_07_planned_delta_is_not_saved_delta(self):
        request = base_request()
        put(request, "w2_after", 0, ONE)
        request["buffers"]["planned_delta"] = blob([HALF_ULP_ONE] + [0] * 146)
        result = m.review_head_edit(request)
        self.assert_unprivileged(result)
        row = result["rows"][0]
        self.assertEqual(rational(row["saved_delta_response_exact"]), 0)
        self.assertEqual(rational(row["planned_delta_response"]), Fraction(1, 1 << 53))
        self.assertEqual(rational(row["parameter_write_response_discrepancy"]), Fraction(-1, 1 << 53))
        self.assertEqual(rational(result["saved_parameter_difference_squared_norm"]), 0)
        self.assertTrue(result["head_words_identical"])
        self.assertIsNone(result["zero_edit_actual_forward_identity"])

    def test_08_zero_numeric_difference_is_not_word_identity(self):
        request = base_request()
        put(request, "w2_before", 0, SIGN)
        put(request, "w2_after", 0, 0)
        put(request, "baseline_scores", 1, 0)
        result = m.review_head_edit(request)
        self.assert_unprivileged(result)
        self.assertEqual(rational(result["saved_parameter_difference_squared_norm"]), 0)
        self.assertFalse(result["head_words_identical"])
        self.assertIsNone(result["zero_edit_actual_forward_identity"])

    def test_09_low_index_ties_and_unresolved_intervals(self):
        zero = (Fraction(0), Fraction(0))
        mask = [True, True, False, False, False, False]
        tied = [zero] * 6
        low = m.argmax_enclosure(tied, mask, 0)
        high = m.argmax_enclosure(tied, mask, 1)
        self.assertTrue(low["proved_for_supplied_intervals"])
        self.assertFalse(low["ruled_out_for_supplied_intervals"])
        self.assertFalse(high["proved_for_supplied_intervals"])
        self.assertTrue(high["ruled_out_for_supplied_intervals"])
        uncertain = [zero, (Fraction(0), Fraction(1))] + [zero] * 4
        uncertain_result = m.argmax_enclosure(uncertain, mask, 1)
        self.assertFalse(uncertain_result["proved_for_supplied_intervals"])
        self.assertFalse(uncertain_result["ruled_out_for_supplied_intervals"])
        strictly_lower = [zero, (Fraction(1), Fraction(1))] + [zero] * 4
        impossible = m.argmax_enclosure(strictly_lower, mask, 0)
        self.assertTrue(impossible["ruled_out_for_supplied_intervals"])
        for result in (low, high, uncertain_result, impossible):
            self.assertIsNone(result["decision"])
            self.assertIs(result["adoption_authorized"], False)
            self.assertIs(result["quality_evaluated"], False)

    def test_10_profile_cannot_self_authorize(self):
        for key, value in (("fma", True), ("fma", 0), ("excess_precision", True),
                           ("subnormals", "flush-to-zero"), ("sum_order", "pairwise"),
                           ("binary_precision", True), ("verified", True)):
            request = base_request()
            request["numeric_profile"][key] = value
            result = m.review_head_edit(request)
            with self.subTest(key=key, value=value):
                self.assertEqual(result["status"], "NOT_EVALUATED")
                self.assertEqual(result["reason"], "UNVERIFIED_NUMERIC_PROFILE")
                self.assert_unprivileged(result)
        request = base_request()
        request["scope"] = "actual-e6-numpy-blas"
        result = m.review_head_edit(request)
        self.assertEqual(result["reason"], "UNVERIFIED_ACTUAL_NUMERIC_SCOPE")
        self.assert_unprivileged(result)
        request = base_request()
        request["e6_source_sha256"] = "0" * 64
        self.assertEqual(m.review_head_edit(request)["reason"], "E6_SOURCE_IDENTITY_MISMATCH")
        request = base_request()
        request["verified"] = True
        with self.assertRaises(m.ContractError):
            m.review_head_edit(request)

    def test_11_record_identity_types_and_extents(self):
        mutations = (
            ("hidden_after", 1, SIGN, "HIDDEN_WORDS_CHANGED"),
            ("w2_after", 144, ONE, "PROTECTED_HEAD_WORDS_CHANGED"),
            ("b2_after", 3, ONE, "PROTECTED_HEAD_WORDS_CHANGED"),
            ("protected_scores_after", 0, SIGN, "PROTECTED_SCORE_WORDS_CHANGED"),
            ("baseline_scores", 0, SIGN, "ORIGINAL_STOP_WORD_NOT_POSITIVE_ZERO"),
        )
        for name, index, word, reason in mutations:
            request = base_request()
            put(request, name, index, word)
            result = m.review_head_edit(request)
            with self.subTest(name=name):
                self.assertEqual(result["reason"], reason)
                self.assert_unprivileged(result)
        request = base_request()
        request["buffers"]["w2_after"] = request["buffers"]["w2_after"][:-2]
        with self.assertRaises(m.ContractError):
            m.review_head_edit(request)
        request = base_request()
        put(request, "w2_after", 0, 0x7ff8000000000001)
        with self.assertRaises(m.ContractError):
            m.review_head_edit(request)
        request = base_request()
        for name in ("hidden_before", "hidden_after"):
            put(request, name, 0, TWO)
        with self.assertRaises(m.ContractError):
            m.review_head_edit(request)
        request = base_request()
        request["desired_action"] = True
        with self.assertRaises(m.ContractError):
            m.review_head_edit(request)
        request = base_request()
        request["mask"][0] = 1
        with self.assertRaises(m.ContractError):
            m.review_head_edit(request)
        request = base_request()
        request["buffers"]["planned_delta"] = "00"
        with self.assertRaises(m.ContractError):
            m.review_head_edit(request)
        request = base_request()
        request["mask"] = [False] * 6
        with self.assertRaises(m.ContractError):
            m.review_head_edit(request)
        request = base_request()
        request["buffers"]["extra"] = ""
        with self.assertRaises(m.ContractError):
            m.review_head_edit(request)

    def test_12_conservative_guard_is_not_actual_overflow(self):
        request = base_request()
        put(request, "w2_after", 0, MAX_FINITE)
        result = m.review_head_edit(request)
        self.assert_unprivileged(result)
        self.assertEqual(result["status"], "NOT_EVALUATED")
        self.assertEqual(result["reason"], "FINITE_BOUND_UNPROVED")
        self.assertIs(result["actual_overflow_proved"], False)
        # M*1 is M; the whole prescribed row contains only subsequent +0s.
        self.assertEqual(m.multiply_words(MAX_FINITE, ONE), MAX_FINITE)


if __name__ == "__main__":
    unittest.main(verbosity=2)
