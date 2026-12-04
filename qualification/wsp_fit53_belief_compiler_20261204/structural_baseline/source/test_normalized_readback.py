import decimal
from fractions import Fraction
import math
import struct
import unittest

import normalized_readback as n


class OutwardArithmetic(unittest.TestCase):
    def check(self, band, exact):
        self.assertLessEqual(Fraction(band[0]), exact)
        self.assertGreaterEqual(Fraction(band[1]), exact)

    def test_signed_operations(self):
        for a in (Fraction(-7, 8), Fraction(0), Fraction(11, 16)):
            for b in (Fraction(-5, 4), Fraction(0), Fraction(9, 8)):
                x, y = n.point(float(a)), n.point(float(b))
                self.check(n.add(x, y), a + b)
                self.check(n.sub(x, y), a - b)
                self.check(n.mul(x, y), a * b)
                if b > 0:
                    self.check(n.div(x, y), a / b)

    def test_nonterminating_normalization(self):
        row = n.normalized([n.point(1), n.point(2), n.point(4)])
        for value, numerator in zip(row, (1, 2, 4)):
            self.check(value, Fraction(numerator, 7))
        self.check(n.total(row), Fraction(1))

    def test_exact_f64_conversion_including_subnormal(self):
        for value in (0.1, math.nextafter(0.5, 1.0), 5e-324, -0.0):
            self.assertEqual(Fraction(n.point(value)[0]), Fraction.from_float(value))
        self.assertNotEqual(n.state_key({'v':-0.0}), n.state_key({'v':0.0}))

    def test_native_word_and_json_binding(self):
        encoded = struct.pack('<dd', 0.125, 0.25).hex()
        self.assertEqual(n.native_band(encoded, [0.125,0.25]), (decimal.Decimal('0.125'), decimal.Decimal('0.25')))
        with self.assertRaises(AssertionError):
            n.native_band(encoded, [0.125,0.5])
        with self.assertRaises(AssertionError):
            n.words(struct.pack('<d',math.inf).hex(),1)

    def test_rejects_nonpositive_divisor_and_false_enclosure(self):
        with self.assertRaises(AssertionError):
            n.div(n.ONE,n.ZERO)
        with self.assertRaises(AssertionError):
            n.enclosed(n.point(2),n.ONE)


if __name__ == '__main__':
    unittest.main()
