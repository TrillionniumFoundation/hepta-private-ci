"""Bounded exact arithmetic for E96; no model import or scientific work at import."""
from fractions import Fraction as F
import math

BITS = 16384
CAPS = dict(fraction_checks=2000000, dyadic_inputs=2000000, dyadic_operations=70000000,
            count_products=15360, anchor_roundings_attempted=15360, anchor_roundings_returned=15360)


def need(ok, name):
    if not ok:
        raise ValueError(name)


def record(value):
    need(type(value) is F, "fraction_record")
    return dict(numerator_hex=hex(value.numerator), denominator_hex=hex(value.denominator))


class Arithmetic:
    def __init__(self, checkpoint):
        self.checkpoint = checkpoint
        self.counts = dict.fromkeys(CAPS, 0)
        self.maximum_fraction_bits = self.maximum_dyadic_bits = 0

    def bump(self, key):
        need(key in CAPS and self.counts[key] < CAPS[key], "arithmetic_cap:" + key)
        self.counts[key] += 1
        if self.counts[key] & 4095 == 0:
            self.checkpoint()

    def fraction(self, value):
        self.bump("fraction_checks")
        need(type(value) is F, "fraction_type")
        bits = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
        self.maximum_fraction_bits = max(self.maximum_fraction_bits, bits)
        need(bits <= BITS, "fraction_bit_cap")
        return value

    def parse(self, value):
        need(type(value) is dict and set(value) == {"numerator_hex", "denominator_hex"},
             "fraction_fields")
        parts = []
        for key in ("numerator_hex", "denominator_hex"):
            item = value[key]
            need(type(item) is str and len(item) <= 4099, "fraction_input_length")
            number = int(item, 16)
            need(hex(number) == item and abs(number).bit_length() <= BITS, "fraction_input_bits")
            parts.append(number)
        need(parts[1] > 0, "fraction_positive_denominator")
        result = self.fraction(F(*parts))
        need(result.numerator == parts[0] and result.denominator == parts[1], "fraction_reduced")
        return result

    def floating(self, value):
        need(type(value) is float and math.isfinite(value), "finite_float_word")
        return self.fraction(F.from_float(value))

    def add(self, a, b):
        return self.fraction(a + b)

    def sub(self, a, b):
        return self.fraction(a - b)

    def neg(self, value):
        return self.fraction(-value)

    def absolute(self, value):
        return self.fraction(abs(value))

    def mul(self, a, b):
        return self.fraction(a * b)

    def div(self, a, b):
        need(b != 0, "nonzero_divisor")
        return self.fraction(a / b)

    def dyadic(self, numerator, exponent):
        need(type(numerator) is int and type(exponent) is int and 0 <= exponent < BITS,
             "dyadic_arguments")
        raw_bits = max(abs(numerator).bit_length(), exponent + 1)
        self.maximum_dyadic_bits = max(self.maximum_dyadic_bits, raw_bits)
        need(raw_bits <= BITS, "dyadic_raw_bit_cap")
        if numerator == 0:
            return (0, 0)
        trailing = (abs(numerator) & -abs(numerator)).bit_length() - 1
        remove = min(trailing, exponent)
        return (numerator >> remove, exponent - remove)

    def dfloating(self, value):
        self.bump("dyadic_inputs")
        need(type(value) is float and math.isfinite(value), "dyadic_finite_float")
        numerator, denominator = value.as_integer_ratio()
        need(denominator > 0 and denominator & (denominator - 1) == 0, "float_is_dyadic")
        return self.dyadic(numerator, denominator.bit_length() - 1)

    def dword(self, value):
        need(type(value) is str and len(value) <= 32, "canonical_float_hex")
        parsed = float.fromhex(value)
        need(math.isfinite(parsed) and parsed.hex() == value, "canonical_finite_word")
        return self.dfloating(parsed)

    def dadd(self, a, b):
        self.bump("dyadic_operations")
        exponent = max(a[1], b[1])
        need(max(abs(a[0]).bit_length() + exponent - a[1],
                 abs(b[0]).bit_length() + exponent - b[1]) <= BITS, "dyadic_shift_cap")
        return self.dyadic((a[0] << (exponent - a[1])) + (b[0] << (exponent - b[1])), exponent)

    def dsub(self, a, b):
        return self.dadd(a, (-b[0], b[1]))

    def dmul(self, a, b):
        self.bump("dyadic_operations")
        need(abs(a[0]).bit_length() + abs(b[0]).bit_length() <= BITS
             and a[1] + b[1] < BITS, "dyadic_product_cap")
        return self.dyadic(a[0] * b[0], a[1] + b[1])

    def to_fraction(self, value):
        return self.fraction(F(value[0], 1 << value[1]))

    def report(self):
        return dict(counts=dict(self.counts), caps=CAPS, bit_cap=BITS,
            maximum_fraction_bits=self.maximum_fraction_bits,
            maximum_dyadic_bits=self.maximum_dyadic_bits,
            scope="Checked returned Fractions; explicitly called dyadic input/add/sub/mul. "
                  "Parsing, comparisons, Python internals, integer GCD and shifts are not "
                  "claimed as separately counted scalar operations.")
