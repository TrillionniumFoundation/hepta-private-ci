"""Independent exact-rational binary64 add/multiply reference; no HIA import."""
from fractions import Fraction

SIGN = 1 << 63
EXP = 0x7ff0000000000000
FRAC = (1 << 52) - 1


def finite(word):
    return type(word) is int and 0 <= word < (1 << 64) and word & EXP != EXP


class Reference:
    def __init__(self, checkpoint):
        self.checkpoint = checkpoint
        self.calls = {"add": 0, "mul": 0}
        self.returned = {"add": 0, "mul": 0}
        self.fraction_values_checked = 0
        self.max_fraction_bits = 0
        self.max_integer_bits = 0

    def integers(self, *values):
        for value in values:
            size = abs(value).bit_length()
            self.max_integer_bits = max(self.max_integer_bits, size)
            if size > 8192:
                raise ValueError("reference_integer_bit_limit")

    def checked(self, value):
        self.fraction_values_checked += 1
        size = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
        self.max_fraction_bits = max(self.max_fraction_bits, size)
        if size > 8192 or self.fraction_values_checked > 40000:
            raise ValueError("reference_fraction_limit")
        return value

    def exact(self, word):
        if not finite(word):
            raise ValueError("reference_finite_input_required")
        exponent = (word >> 52) & 0x7ff
        mantissa = word & FRAC
        if exponent:
            mantissa += 1 << 52
        power = exponent - 1075 if exponent else -1074
        if word & SIGN:
            mantissa = -mantissa
        if power >= 0:
            value = Fraction(mantissa << power)
        else:
            value = Fraction(mantissa, 1 << -power)
        return self.checked(value)

    def nearest_integer(self, numerator, denominator):
        self.integers(numerator, denominator)
        q, r = divmod(numerator, denominator)
        return q + int(2 * r > denominator or (2 * r == denominator and q & 1))

    def rounded(self, value, zero_sign=0):
        self.checked(value)
        if not value:
            return zero_sign
        sign = SIGN if value < 0 else 0
        numerator, denominator = abs(value.numerator), value.denominator
        exponent = numerator.bit_length() - denominator.bit_length()
        below = (numerator < (denominator << exponent) if exponent >= 0
                 else numerator << -exponent < denominator)
        exponent -= int(below)
        if exponent < -1022:
            significand = self.nearest_integer(numerator << 1074, denominator)
            if significand > 1 << 52:
                raise ValueError("reference_subnormal_rounding_internal")
            return sign | significand
        power = exponent - 52
        significand = self.nearest_integer(
            numerator if power >= 0 else numerator << -power,
            denominator << power if power >= 0 else denominator)
        if significand == 1 << 53:
            significand >>= 1
            exponent += 1
        if exponent > 1023:
            return sign | EXP
        if not (1 << 52) <= significand < (1 << 53):
            raise ValueError("reference_normal_rounding_internal")
        return sign | ((exponent + 1023) << 52) | (significand - (1 << 52))

    def apply(self, op, left, right):
        self.checkpoint()
        if op not in (0, 2) or not finite(left) or not finite(right):
            raise ValueError("reference_operation_or_input")
        name = "add" if op == 0 else "mul"
        self.calls[name] += 1
        if sum(self.calls.values()) > 9000:
            raise ValueError("reference_operation_limit")
        a, b = self.exact(left), self.exact(right)
        if op == 0:
            value = self.checked(a + b)
            # Exact cancellation is +0. Two input zeros are -0 only if both -0.
            zero_sign = SIGN if not a and not b and left & right & SIGN else 0
        else:
            value = self.checked(a * b)
            zero_sign = (left ^ right) & SIGN
        result = self.rounded(value, zero_sign)
        self.returned[name] += 1
        return result

    def report(self):
        return {"attempted_reference_operations": dict(self.calls),
                "returned_reference_operations": dict(self.returned),
                "fraction_values_checked": self.fraction_values_checked,
                "maximum_fraction_bits": self.max_fraction_bits,
                "maximum_integer_bits": self.max_integer_bits,
                "fraction_and_integer_bit_limit": 8192,
                "operation_limit": 9000, "fraction_value_limit": 40000}


def affine_reference(wire, reference):
    if type(wire) is not bytes or len(wire) != 120888:
        raise ValueError("reference_wire")
    word = lambda offset: int.from_bytes(wire[offset:offset + 8], "little")
    outputs = []
    for row in range(32):
        accumulator = 0
        for column in range(128):
            product = reference.apply(2, word(6680 + 8 * (128 * row + column)),
                                      word(119864 + 8 * column))
            if not finite(product):
                raise ValueError("reference_product_nonfinite")
            accumulator = reference.apply(0, accumulator, product)
            if not finite(accumulator):
                raise ValueError("reference_sum_nonfinite")
        accumulator = reference.apply(0, accumulator, word(6424 + 8 * row))
        if not finite(accumulator):
            raise ValueError("reference_bias_sum_nonfinite")
        outputs.append(accumulator)
    return b"".join(value.to_bytes(8, "little") for value in outputs)
