"""Exact-dyadic affine envelopes for a pinned binary64 49-product score tree.

This is a numerical bound component, not a checkpoint editor or source attester.
The parameter alpha is shared by every coordinate. Actual scores need not be
monotone in alpha. All coefficients and rounding allowances are exact rationals.
"""
from dataclasses import dataclass
from fractions import Fraction
import math
import sys

F = Fraction
U = F(1, 1 << 53)
ETA = F(1, 1 << 1074)
MAX_FINITE = F(sys.float_info.max)
DEPTH = 10
ADDITIONS = 49
TREE_FACTOR = (1 + U) ** DEPTH
RELATIVE_ALLOWANCE = 2 * U + (TREE_FACTOR - 1) * (1 + U)


def exact_word(value):
    value = float(value)
    if not math.isfinite(value):
        raise ValueError("finite binary64 word required")
    return F(value)


def endpoint_words(values):
    if len(values) != 49:
        raise ValueError("complete 49-coordinate input")
    return tuple(exact_word(x) for x in values)


def outward(value, lower):
    """A finite directed enclosure of an exact rational, with readback checks."""
    if not isinstance(value, F) or abs(value) > MAX_FINITE:
        raise ArithmeticError("finite directed enclosure unavailable")
    word = float(value)
    if (lower and F(word) > value) or (not lower and F(word) < value):
        word = math.nextafter(word, -math.inf if lower else math.inf)
    if not math.isfinite(word) or (F(word) > value if lower else F(word) < value):
        raise ArithmeticError("directed conversion failed exact readback")
    return word


@dataclass(frozen=True)
class Envelope:
    intercept: F
    slope: F
    absolute_product_bound: F
    hidden_l1: F
    error: F
    all_intermediates_bound: F

    def interval_exact(self, lo, hi):
        lo, hi = exact_word(lo), exact_word(hi)
        if not 0 <= lo <= hi <= 1:
            raise ValueError("inclusive binary64 parameter interval in [0,1]")
        left, right = self.intercept + lo * self.slope, self.intercept + hi * self.slope
        return min(left, right) - self.error, max(left, right) + self.error

    def interval_words(self, lo, hi):
        lower, upper = self.interval_exact(lo, hi)
        return outward(lower, True), outward(upper, False)

    def serializable(self):
        return {name: [getattr(self, name).numerator, getattr(self, name).denominator]
                for name in self.__dataclass_fields__}


def build(hidden, parent, endpoint):
    """Enclose the original tree over every nonnegative F64 alpha in [0,1].

    q_j(alpha) is one correctly rounded exact affine interpolation. Each q word
    lies between its original endpoints. Products are rounded once. The reduction
    has eight lanes, five additions in each lane, a three-level pair tree, the
    last product, and the outer +0: 49 additions, maximum leaf depth 10.

    Preconditions: RN-even, gradual underflow, separate multiply and add, this
    exact tree, and no overflow. The conservative intermediate check below makes
    finite arithmetic a derived premise. A different reduction is not admitted.
    """
    h, p, q = map(endpoint_words, (hidden, parent, endpoint))
    if any(abs(x) > 1 for x in h) or h[48] != 1:
        raise ValueError("original bounded H49 with final bias coordinate 1")
    intercept = sum((x * y for x, y in zip(h, p)), F())
    slope = sum((x * (z - y) for x, y, z in zip(h, p, q)), F())
    absolute = sum((abs(x) * max(abs(y), abs(z))
                    for x, y, z in zip(h, p, q)), F())
    hidden_l1 = sum(map(abs, h), F())
    # Interpolation plus product rounding: 2*u*M + (||h||_1+49)*eta/2.
    # The tree adds (T-1)*((1+u)*M+49*eta/2)+49*T*eta/2.
    error = RELATIVE_ALLOWANCE * absolute + (hidden_l1 + 98 * TREE_FACTOR) * ETA / 2
    # This also bounds every subtree, because every absolute term is nonnegative.
    all_intermediates = TREE_FACTOR * ((1 + U) * absolute + 98 * ETA / 2)
    if all_intermediates > MAX_FINITE:
        raise ArithmeticError("overflow premise unresolved; do not prune")
    return Envelope(intercept, slope, absolute, hidden_l1, error, all_intermediates)


def intersect(affine, independent_box):
    """Intersection of two already qualified enclosures, never a new authority."""
    lower, upper = max(affine[0], independent_box[0]), min(affine[1], independent_box[1])
    if not (math.isfinite(lower) and math.isfinite(upper)) or lower > upper:
        raise ArithmeticError("enclosure conflict; do not prune")
    return lower, upper
