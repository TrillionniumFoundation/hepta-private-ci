"""Tests numeric boundary semantics; never evaluate an actual model or world."""
from collections import Counter
from fractions import Fraction as F
import unittest
from derive_safe_repair_requirements import f32_positive, smallest_f32_correction


class ScoreBoundaryTests(unittest.TestCase):
    def test_zero_tie_and_strict_successor(self):
        self.assertEqual(smallest_f32_correction(F(0), False, Counter())["word_hex"], "00000000")
        self.assertEqual(smallest_f32_correction(F(0), True, Counter())["word_hex"], "00000001")

    def test_exact_one_and_strict_next_ulp(self):
        self.assertEqual(smallest_f32_correction(F(1), False, Counter())["value_exact"], "1")
        self.assertEqual(smallest_f32_correction(F(1), True, Counter())["value_exact"], str(F(1) + F(1, 1 << 23)))

    def test_nonrepresentable_margin_and_subnormal(self):
        x = F(1) + F(1, 1 << 25)
        self.assertEqual(smallest_f32_correction(x, False, Counter())["value_exact"], str(F(1) + F(1, 1 << 23)))
        self.assertEqual(f32_positive(1), F(1, 1 << 149))
        self.assertEqual(smallest_f32_correction(F(1, 1 << 150), False, Counter())["word_hex"], "00000001")

    def test_reject_unbounded_and_negative(self):
        with self.assertRaises(ValueError):
            smallest_f32_correction(F(1 << 128), False, Counter())
        with self.assertRaises(ValueError):
            smallest_f32_correction(F(-1), False, Counter())


if __name__ == "__main__":
    unittest.main(verbosity=2)
