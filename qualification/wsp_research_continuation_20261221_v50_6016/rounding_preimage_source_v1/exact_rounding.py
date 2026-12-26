"""Source-only integer/rational RNE64 arithmetic for the bounded Q circuit.

No host floating arithmetic, libraries, model loads or work on import.
Signed zero is preserved by word add/multiply; inequalities use numeric zero.
"""
from fractions import Fraction
from collections import Counter

SIGN = 1 << 63
MAG = SIGN - 1
MAX_BITS = 8192
RANGE_EXPONENT = 510


def need(value, message):
    if not value:
        raise ValueError(message)


class Arithmetic:
    def __init__(self, operation_cap, check_budget):
        need(type(operation_cap) is int and operation_cap > 0, "positive fixed cap")
        self.cap = operation_cap
        self.check_budget = check_budget
        self.counts = Counter()
        self.total = 0
        self.max_numerator_bits = 0
        self.max_denominator_bits = 0

    def take(self, name):
        self.check_budget()
        need(self.total < self.cap, "frozen arithmetic operation cap")
        self.total += 1
        self.counts[name] += 1

    def bounded(self, value):
        need(type(value) is Fraction, "exact Fraction value")
        nb, db = abs(value.numerator).bit_length(), value.denominator.bit_length()
        self.max_numerator_bits = max(self.max_numerator_bits, nb)
        self.max_denominator_bits = max(self.max_denominator_bits, db)
        need(max(nb, db) <= MAX_BITS, "normalized rational bit cap")
        return value

    def value(self, word):
        self.take("binary64_word_decodes")
        need(type(word) is int and 0 <= word < 1 << 64, "binary64 word")
        exponent, fraction = (word >> 52) & 2047, word & ((1 << 52) - 1)
        need(exponent != 2047, "finite binary64 word")
        if exponent:
            mantissa, shift = (1 << 52) | fraction, exponent - 1023 - 52
        else:
            mantissa, shift = fraction, -1074
        if word & SIGN:
            mantissa = -mantissa
        out = Fraction(mantissa << shift, 1) if shift >= 0 else Fraction(mantissa, 1 << -shift)
        return self.bounded(out)

    def neighbour(self, word, upwards):
        self.take("binary64_numeric_neighbours")
        value = self.value(word)
        need(abs(value) < 1 << RANGE_EXPONENT, "internal finite neighbour range")
        if (word & MAG) == 0:
            return 1 if upwards else SIGN | 1
        if word & SIGN:
            result = word - 1 if upwards else word + 1
        else:
            result = word + 1 if upwards else word - 1
        return 0 if (result & MAG) == 0 else result

    def rounded(self, value, zero_sign=0, kind="exact_binary64_roundings"):
        self.take(kind)
        self.bounded(value)
        need(zero_sign in (0, SIGN), "explicit zero sign")
        need(abs(value) < 1 << RANGE_EXPONENT, "bounded pre-rounding value")
        if value == 0:
            return zero_sign
        sign = SIGN if value < 0 else 0
        numerator, denominator = abs(value.numerator), value.denominator
        exponent = numerator.bit_length() - denominator.bit_length()
        below = numerator < (denominator << exponent) if exponent >= 0 else (numerator << -exponent) < denominator
        if below:
            exponent -= 1
        shift = max(exponent - 52, -1074)
        if shift >= 0:
            denominator <<= shift
        else:
            numerator <<= -shift
        mantissa, remainder = divmod(numerator, denominator)
        twice = remainder * 2
        if twice > denominator or (twice == denominator and (mantissa & 1)):
            mantissa += 1
        if mantissa == 0:
            return sign
        if shift == -1074 and mantissa < 1 << 52:
            return sign | mantissa
        if mantissa == 1 << 53:
            mantissa >>= 1
            shift += 1
        need(1 << 52 <= mantissa < 1 << 53, "normalized rounded significand")
        encoded_exponent = shift + 52 + 1023
        need(1 <= encoded_exponent < 2047, "finite normal rounded exponent")
        return sign | (encoded_exponent << 52) | (mantissa - (1 << 52))

    def add(self, left, right):
        self.take("software_RN64_add_intents")
        value = self.bounded(self.value(left) + self.value(right))
        zero_sign = SIGN if (left == SIGN and right == SIGN) else 0
        out = self.rounded(value, zero_sign, "software_RN64_add_roundings")
        self.counts["software_RN64_add_completed"] += 1
        return out

    def multiply(self, left, right):
        self.take("software_RN64_mul_intents")
        value = self.bounded(self.value(left) * self.value(right))
        out = self.rounded(value, (left ^ right) & SIGN, "software_RN64_mul_roundings")
        self.counts["software_RN64_mul_completed"] += 1
        return out

    def ceil64(self, value, closed):
        self.take("binary64_exact_cut_projections")
        need(type(closed) is bool, "explicit cut closure")
        word = self.rounded(value, kind="inverse_projection_RN64_roundings")
        actual = self.value(word)
        if actual < value or (actual == value and not closed):
            word = self.neighbour(word, True)
        return 0 if (word & MAG) == 0 else word

    def lower_rounding_cut(self, threshold):
        self.take("rounding_halfspace_cuts")
        previous = self.neighbour(threshold, False)
        midpoint = self.bounded((self.value(previous) + self.value(threshold)) / 2)
        return midpoint, (threshold & 1) == 0

    def inverse_add(self, threshold, constant):
        self.take("inverse_fixed_additions")
        midpoint, closed = self.lower_rounding_cut(threshold)
        difference = self.bounded(midpoint - self.value(constant))
        return self.ceil64(difference, closed)
