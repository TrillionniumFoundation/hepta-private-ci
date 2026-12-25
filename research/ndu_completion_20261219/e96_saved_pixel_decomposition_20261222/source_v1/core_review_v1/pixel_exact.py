"""Exact saved-output arithmetic. No model, AD, LP, exp or log."""
from fractions import Fraction as F
import math
import struct

BITS = 16384
GRID = 160
Q = 1 << 52
DEN = 1 << 208
CAPS = dict(integer_operations=160000000, integer_checks=180000000,
            fraction_operations=100000, IEEE_words=24000000)


def need(ok, code):
    if not ok:
        raise ValueError(code)


def record(value):
    need(type(value) is F, "exact_fraction_record")
    return dict(numerator_hex=hex(value.numerator), denominator_hex=hex(value.denominator))


class Work:
    def __init__(self, checkpoint):
        self.checkpoint = checkpoint
        self.attempted = dict.fromkeys(CAPS, 0)
        self.returned = dict.fromkeys(CAPS, 0)
        self.maximum_integer_bits = self.maximum_fraction_bits = 0
        self.first_failure = None

    def start(self, kind):
        self.attempted[kind] += 1
        if self.attempted[kind] > CAPS[kind]:
            self.fail("operation_cap:" + kind)
        if self.attempted[kind] & 4095 == 0:
            self.checkpoint()

    def fail(self, code):
        if self.first_failure is None:
            self.first_failure = code
        raise ValueError(code)

    def integer(self, value):
        self.start("integer_checks")
        need(type(value) is int, "integer_type")
        bits = abs(value).bit_length()
        self.maximum_integer_bits = max(self.maximum_integer_bits, bits)
        if bits > BITS:
            self.fail("integer_bit_cap")
        self.returned["integer_checks"] += 1
        return value

    def op(self, name, a, b):
        self.start("integer_operations")
        if name == "add":
            value = a + b
        elif name == "sub":
            value = a - b
        elif name == "mul":
            value = a * b
        elif name == "shift":
            need(type(b) is int and 0 <= b <= 4096, "bounded_nonnegative_shift")
            value = a << b
        elif name == "floor":
            need(type(b) is int and b > 0, "positive_integer_divisor")
            value = a // b
        else:
            raise ValueError("registered_integer_operation")
        value = self.integer(value)
        self.returned["integer_operations"] += 1
        return value

    def add(self, a, b):
        return self.op("add", a, b)

    def sub(self, a, b):
        return self.op("sub", a, b)

    def mul(self, a, b):
        return self.op("mul", a, b)

    def shift(self, a, b):
        return self.op("shift", a, b)

    def total(self, values):
        value = 0
        for item in values:
            value = self.add(value, item)
        return value

    def frac(self, numerator, denominator=1):
        self.start("fraction_operations")
        self.integer(numerator)
        self.integer(denominator)
        need(denominator > 0, "positive_fraction_denominator")
        value = F(numerator, denominator)
        return self.fend(value)

    def fop(self, name, a, b):
        self.start("fraction_operations")
        need(type(a) is type(b) is F, "Fraction_operands")
        if name == "add":
            value = a + b
        elif name == "sub":
            value = a - b
        elif name == "mul":
            value = a * b
        elif name == "div":
            need(b != 0, "nonzero_fraction_divisor")
            value = a / b
        else:
            raise ValueError("registered_fraction_operation")
        return self.fend(value)

    def fend(self, value):
        bits = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
        self.maximum_fraction_bits = max(self.maximum_fraction_bits, bits)
        if bits > BITS:
            self.fail("fraction_bit_cap")
        self.returned["fraction_operations"] += 1
        return value

    def parse(self, value, bits=4096):
        need(type(value) is dict and set(value) == {"numerator_hex", "denominator_hex"},
             "two_fraction_fields")
        parts = []
        for key in ("numerator_hex", "denominator_hex"):
            text = value[key]
            need(type(text) is str and len(text) <= 4 + (bits + 3) // 4,
                 "bounded_fraction_text")
            item = self.integer(int(text, 16))
            need(hex(item) == text and abs(item).bit_length() <= bits, "canonical_fraction_integer")
            parts.append(item)
        result = self.frac(*parts)
        need(result.numerator == parts[0] and result.denominator == parts[1], "reduced_fraction")
        return result

    def word(self, bits, width=64, unit=False):
        self.start("IEEE_words")
        need(type(bits) is int and width in (32, 64) and 0 <= bits < 1 << width,
             "bounded_IEEE_input")
        mb, eb, bias = (52, 11, 1023) if width == 64 else (23, 8, 127)
        sign, exponent = bits >> (width - 1), (bits >> mb) & ((1 << eb) - 1)
        mantissa = bits & ((1 << mb) - 1)
        need(exponent != (1 << eb) - 1, "finite_saved_IEEE_word")
        if exponent:
            mantissa += 1 << mb
            power = exponent - bias - mb
        else:
            power = 1 - bias - mb
        if mantissa == 0:
            answer = (0, 0)
        else:
            answer = (-mantissa if sign else mantissa, power)
        if unit:
            need((not sign or mantissa == 0) and
                 (bits & ((1 << (width - 1)) - 1)) <= (bias << mb), "saved_word_in_unit_interval")
        self.returned["IEEE_words"] += 1
        return answer

    def literal(self, text):
        need(type(text) is str and len(text) <= 32, "bounded_saved_F64_literal")
        value = float.fromhex(text)
        need(math.isfinite(value) and value.hex() == text, "canonical_F64_literal")
        return self.word(struct.unpack("<Q", struct.pack("<d", value))[0])

    def from_dyadic(self, pair):
        value, power = pair
        return self.frac(self.shift(value, max(0, power)), self.shift(1, max(0, -power)))

    def grid(self, value):
        need(type(value) is F, "exact_value_before_outward_projection")
        scaled = self.shift(value.numerator, GRID)
        lo = self.op("floor", scaled, value.denominator)
        hi = -self.op("floor", -scaled, value.denominator)
        return (lo, hi)

    def report(self):
        return dict(caps=CAPS, attempted=dict(self.attempted), returned=dict(self.returned),
            bit_cap=BITS, maximum_integer_bits=self.maximum_integer_bits,
            maximum_fraction_bits=self.maximum_fraction_bits, first_failure=self.first_failure,
            scope="Registered explicit integer arithmetic, exact Fraction returns, and decoded IEEE words. "
                  "Comparisons, bit extraction, Python/GCD/codec internals are process cost, not invented operation counts.")


def scale(pair, exponent, work):
    value, power = pair
    need(type(exponent) is int and 0 <= exponent <= 1074 and exponent + power >= 0,
         "common_dyadic_grid_contains_word")
    return work.shift(value, exponent + power)


def common_exponent(pairs):
    return max((max(0, -power) for value, power in pairs if value), default=0)


def image_terms(target, before, after, work):
    """One image: exact output-space linear term and nonnegative squared term."""
    need(len(target) == len(before) == len(after) == 64, "sixty_four_pixel_coordinates")
    exponent = common_exponent(target + before + after)
    unit = work.shift(1, exponent)
    weights, linear, square = [], 0, 0
    for t, y0, y1 in zip(target, before, after):
        tv, old, new = (scale(v, exponent, work) for v in (t, y0, y1))
        need(0 <= tv <= unit and 0 <= old <= unit and 0 <= new <= unit,
             "oracle_admitted_target_and_images")
        weight = work.add(unit, work.mul(3, tv))
        weights.append(weight)
        delta, error = work.sub(new, old), work.sub(old, tv)
        linear = work.add(linear, work.mul(work.mul(2, weight), work.mul(error, delta)))
        square = work.add(square, work.mul(weight, work.mul(delta, delta)))
    denominator = work.mul(work.mul(unit, unit), work.total(weights))
    need(square >= 0, "nonnegative_output_space_square")
    return work.frac(linear, denominator), work.frac(square, denominator)
