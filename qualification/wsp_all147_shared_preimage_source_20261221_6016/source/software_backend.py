"""Source-only adapter to the retained, unchanged exact RN64 reference.

This is not an installed HIA backend or an execution qualification. Constructing
it needs a future frozen operation cap, callback, and complete source identities.
"""
from exact_rounding import Arithmetic
from exact_words import compare, exact_f32_lift, finite
from planning_contracts import need

REFERENCE_SHA256 = "efdd76e5abdbc3e1d29eb542524c3dcc1845b72052bbe047965855e6d1441d7e"
WORDS_SHA256 = "c29b4d73540fac81e52f3e415460f609c56ca5ab2de3c76cc2aba3db88cd0b11"


class ExactSoftwareBackend:
    def __init__(self, operation_cap, check_budget, implementation_sha256,
                 numeric_profile_sha256):
        for digest in (implementation_sha256, numeric_profile_sha256):
            need(type(digest) is str and len(digest) == 64 and
                 all(c in "0123456789abcdef" for c in digest), "declared source/profile digest")
        self.arithmetic = Arithmetic(operation_cap, check_budget)
        self.implementation_sha256 = implementation_sha256
        self.numeric_profile_sha256 = numeric_profile_sha256

    def mul(self, left, right):
        return self.arithmetic.multiply(left, right)

    def add(self, left, right):
        return self.arithmetic.add(left, right)

    def compare(self, left, right):
        self.arithmetic.take("exact_numeric_word_comparisons")
        return compare(left, right)

    def next_distinct(self, word):
        return self.arithmetic.neighbour(word, True)

    def inverse_add(self, threshold, constant):
        return self.arithmetic.inverse_add(threshold, constant)

    def signed_units1074(self, word):
        self.arithmetic.take("dyadic_units1074_decodes")
        need(finite(word), "finite binary64 input")
        exponent = (word >> 52) & 2047
        fraction = word & ((1 << 52) - 1)
        units = fraction if exponent == 0 else ((1 << 52) | fraction) << (exponent - 1)
        return -units if word >> 63 else units

    def validate_finite_bound(self, word, power):
        need(type(power) is int and 0 <= power <= 510, "declared bound exponent")
        units = self.signed_units1074(word)
        need(abs(units) <= 1 << (1074 + power), "complete finite magnitude bound")

    def lower_midpoint_scaled1075(self, threshold):
        self.arithmetic.take("integer_rounding_halfspace_cuts")
        previous = self.arithmetic.neighbour(threshold, False)
        numerator = self.signed_units1074(previous) + self.signed_units1074(threshold)
        need(abs(numerator).bit_length() <= 1585, "bounded inverse midpoint")
        return numerator, (threshold & 1) == 0

    def lift_f32(self, word):
        self.arithmetic.take("exact_f32_to_f64_word_lifts")
        return exact_f32_lift(word)
