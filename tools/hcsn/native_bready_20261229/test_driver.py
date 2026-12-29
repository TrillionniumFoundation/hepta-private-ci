"""Boundary tests for the host-side ABI and exact coefficient domain."""
from fractions import Fraction
import hashlib
from pathlib import Path
import platform
import tempfile
import unittest
from unittest.mock import Mock

from .driver import (DomainError, NativeWitness, SCALE, NATIVE_SHA256,
                     quantize_coefficients, quantize_state)

IMAGE = (Path(__file__).resolve().parents[3] / "research" /
         "cell_system_review_20261229/native_bready_integration/witness/candidate.so")


class CoefficientDomainTests(unittest.TestCase):
    def test_exact_row_rejects_positive_value_lost_by_q24_floor(self):
        # A coefficient below one Q24 unit must not hide an invalid real row.
        with self.assertRaises(DomainError):
            quantize_coefficients((1., 2. ** -30, 0., .5, .5))
        with self.assertRaises(DomainError):
            quantize_coefficients((.5, 0., .5, 1., 2. ** -30))

    def test_nonfinite_negative_bool_and_outside_state_rejected(self):
        for value in (float("nan"), float("inf"), -2. ** -30, 1. + 2. ** -30, True):
            with self.subTest(value=str(value)), self.assertRaises(DomainError):
                quantize_state(value)

    def test_binary_rational_is_floored_without_rescaling(self):
        values = (.5, .25, .125 + 2. ** -30, .5, .25)
        words = quantize_coefficients(values)
        self.assertEqual(words, (SCALE // 2, SCALE // 4, SCALE // 8,
                                 SCALE // 2, SCALE // 4))
        for value, word in zip(values, words):
            self.assertLessEqual(Fraction(word, SCALE), Fraction(value))
            self.assertLess(Fraction(value) - Fraction(word, SCALE), Fraction(1, SCALE))

    def test_wrong_image_rejected_before_loading(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "wrong.so"
            path.write_bytes(b"not the retained native image")
            with self.assertRaises(ValueError):
                NativeWitness(path)


@unittest.skipUnless(platform.system() == "Linux" and
                     platform.machine() in ("x86_64", "AMD64"),
                     "retained native image requires Linux x86-64")
class NativeBoundaryTests(unittest.TestCase):
    def test_both_rows_validated_before_first_native_call(self):
        with NativeWitness(IMAGE) as native:
            native._function = Mock(side_effect=AssertionError("FFI must not run"))
            with self.assertRaises(DomainError):
                native.pair(SCALE, SCALE, (0, 0, SCALE, SCALE, 1))
            self.assertEqual(native.native_calls, 0)
            native._function.assert_not_called()

    def test_closed_domain_endpoints_and_one_unit_remainder(self):
        self.assertEqual(hashlib.sha256(IMAGE.read_bytes()).hexdigest(), NATIVE_SHA256)
        with NativeWitness(IMAGE) as native:
            self.assertEqual(native.pair(SCALE, SCALE, (SCALE, 0, 0, SCALE, 0)),
                             (SCALE, SCALE))
            self.assertEqual(native.step(1, 0, 1, 0, 0), 0)
            self.assertEqual(native.step(0, 0, 0, 0, SCALE), SCALE)
            self.assertEqual(native.native_calls, 4)


if __name__ == "__main__":
    unittest.main()
