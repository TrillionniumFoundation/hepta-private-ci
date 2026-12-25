"""Saved-word rational algebra only; no new derivative, probability evaluator or optimizer."""
from fractions import Fraction as F
import math
import struct

Q, DEN = 1 << 52, 1 << 208
ROWS, DIM = 512, 64


def need(ok, name):
    if not ok:
        raise ValueError(name)


def sign(value):
    return (value > 0) - (value < 0)


def record(value):
    need(type(value) is F, "fraction_record_type")
    return dict(numerator_hex=hex(value.numerator), denominator_hex=hex(value.denominator))


class Arithmetic:
    def __init__(self, checkpoint, cap=100000000, bits=16384):
        self.checkpoint, self.cap, self.bits = checkpoint, cap, bits
        self.attempts = self.returned = self.max_bits = self.blocked = 0

    def _reserve(self):
        if self.attempts >= self.cap:
            self.blocked += 1
            raise ValueError("saved_algebra_operation_cap")
        self.attempts += 1
        if self.attempts % 4096 == 0:
            self.checkpoint()

    def _finish(self, value):
        need(type(value) is F, "exact_fraction_required")
        width = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
        self.max_bits = max(self.max_bits, width)
        need(width <= self.bits, "saved_algebra_derived_fraction_bit_cap")
        self.returned += 1
        return value

    def ratio(self, n, d=1):
        need(type(n) is type(d) is int and d != 0
             and max(abs(n).bit_length(), abs(d).bit_length()) <= self.bits, "bounded_ratio_input")
        self._reserve()
        return self._finish(F(n, d))

    def integer(self, value):
        return self.ratio(value)

    def number(self, value):
        need(type(value) is dict and set(value) == {"numerator_hex", "denominator_hex"},
             "exact_fraction_record")
        a, b = value["numerator_hex"], value["denominator_hex"]
        need(type(a) is type(b) is str and len(a) <= self.bits // 4 + 4
             and len(b) <= self.bits // 4 + 3, "bounded_fraction_strings")
        n, d = int(a, 16), int(b, 16)
        need(a == hex(n) and b == hex(d) and d > 0
             and max(abs(n).bit_length(), d.bit_length()) <= self.bits, "canonical_fraction_integers")
        value = self.ratio(n, d)
        need(record(value) == {"numerator_hex": a, "denominator_hex": b}, "reduced_fraction")
        return value

    def f64(self, value):
        need(type(value) is float and math.isfinite(value), "finite_saved_float")
        self._reserve()
        return self._finish(F.from_float(value))

    def word(self, value):
        need(type(value) is str and len(value) <= 32, "bounded_f64_hex_word")
        v = float.fromhex(value)
        need(math.isfinite(v) and v.hex() == value, "canonical_f64_hex_word")
        return self.f64(v)

    def add(self, a, b):
        self._reserve()
        return self._finish(a + b)

    def sub(self, a, b):
        self._reserve()
        return self._finish(a - b)

    def mul(self, a, b):
        self._reserve()
        return self._finish(a * b)

    def div(self, a, b):
        need(b != 0, "nonzero_fraction_divisor")
        self._reserve()
        return self._finish(a / b)

    def neg(self, a):
        self._reserve()
        return self._finish(-a)

    def absolute(self, a):
        self._reserve()
        return self._finish(abs(a))

    def total(self, values):
        out = self.integer(0)
        for value in values:
            out = self.add(out, value)
        return out

    def dot(self, a, b):
        need(len(a) == len(b), "matching_saved_dot_dimensions")
        return self.total(self.mul(x, y) for x, y in zip(a, b))

    def vector(self, values, length=64):
        need(type(values) is list and len(values) == length, "complete_saved_vector")
        return tuple(self.number(v) for v in values)

    def report(self):
        return dict(attempts=self.attempts, returned=self.returned, blocked_before_operation=self.blocked,
                    maximum_observed_bits=self.max_bits, bit_cap=self.bits,
                    operation_cap=self.cap, scope="All generated Fraction results in this saved-data refold.")


def f64s(payload, arithmetic):
    return [arithmetic.f64(x) for (x,) in struct.iter_unpack("<d", payload)]


def numerator_words(payload):
    need(len(payload) == 320 * 4 * 8, "one_saved_law_row")
    out = []
    for limbs in struct.iter_unpack("<QQQQ", payload):
        value = sum(word << (64 * j) for j, word in enumerate(limbs))
        need(0 <= value <= DEN, "saved_leaf_numerator_range")
        out.append(value)
    need(sum(out) == DEN, "saved_leaf_numerator_sum")
    return out


def expectation(nums, values, arithmetic):
    need(len(nums) == len(values) == 320, "complete_saved_expectation")
    return arithmetic.div(arithmetic.total(
        arithmetic.mul(arithmetic.integer(n), x) for n, x in zip(nums, values)),
        arithmetic.integer(DEN))


def decomposition(n0, n1, x0, x1, before, after, dn, arithmetic):
    a = arithmetic
    need(len(n0) == len(n1) == len(x0) == len(x1) == len(dn) == 320
         and type(before) is type(after) is F and all(type(v) is F for v in dn),
         "complete_reused_exact_decomposition_inputs")
    need(all(v == y - x for v, x, y in zip(dn, n0, n1)),
         "same_shared_leaf_numerator_differences")
    dx = [a.sub(y, x) for x, y in zip(x0, x1)]
    baseline_score_change = expectation(n0, dx, a)
    law_change = a.div(a.dot(dn, x0), a.integer(DEN))
    interaction = a.div(a.dot(dn, dx), a.integer(DEN))
    delta = a.sub(after, before)
    need(delta == a.total((baseline_score_change, law_change, interaction)),
         "exact_saved_law_score_decomposition")
    return dict(before=before, after=after, delta=delta,
                fixed_law_score=baseline_score_change, fixed_score_law=law_change,
                interaction=interaction)


class Dyadic:
    """Outward sum: prevents unrelated local-normalizer denominators from growing without bound."""
    def __init__(self, arithmetic, power=160):
        self.a, self.power, self.lo, self.hi, self.terms = arithmetic, power, 0, 0, 0

    def add(self, value):
        n, d = value.numerator << self.power, value.denominator
        self.lo += n // d
        self.hi += -((-n) // d)
        self.terms += 1
        need(max(abs(self.lo).bit_length(), abs(self.hi).bit_length()) <= self.a.bits,
             "dyadic_sum_integer_cap")

    def interval(self, divisor=1):
        need(type(divisor) is int and divisor > 0, "positive_fixed_interval_divisor")
        den = (1 << self.power) * divisor
        return self.a.ratio(self.lo, den), self.a.ratio(self.hi, den)

    def record(self, divisor=1):
        lo, hi = self.interval(divisor)
        return dict(lo=record(lo), hi=record(hi), terms=self.terms, rounding_power=self.power)
