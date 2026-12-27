"""Exact UNCLIPPED affine coupled-loss reference. CACHE DRAFT; never executed.

No fit loop, model, export, selector, clipping, I/O or NumPy is called here.
Data use Q24 input words; targets and parameters are finite binary64 dyadics.
Proposal generation/projection is a separately admitted implementation.
Actual rounded parameters are checked across all four columns atomically.
"""
from fractions import Fraction

Q24 = 1 << 24
COLUMNS = 4
MAX_ROWS, MAX_FEATURES, MAX_BITS = 320, 800, 8192
KAPPA = Fraction(1, 4)  # Proposed fixed choice; preregister before any new fit.


class Invalid(ValueError):
    pass


def need(condition, name):
    if not condition:
        raise Invalid(name)


def fraction(pair):
    need(type(pair) is tuple and len(pair) == 2
         and all(type(x) is int for x in pair) and pair[1] > 0,
         "canonical integer rational pair")
    value = Fraction(*pair)
    need((value.numerator, value.denominator) == pair, "reduced rational")
    need(max(abs(value.numerator).bit_length(), value.denominator.bit_length(), 1)
         <= MAX_BITS, "bounded rational")
    return value


def public(value):
    need(max(abs(value.numerator).bit_length(), value.denominator.bit_length(), 1)
         <= MAX_BITS, "bounded exported rational")
    return (value.numerator, value.denominator)


def binary64_dyadic(pair):
    value = fraction(pair)
    denominator = value.denominator
    need(denominator & (denominator - 1) == 0, "dyadic denominator")
    if value == 0:
        return value
    n = abs(value.numerator)
    while n % 2 == 0:
        n //= 2
    need(n.bit_length() <= 53 and denominator.bit_length() <= 1075
         and abs(value) < (1 << 1024), "finite binary64 representable dyadic")
    # The raw binary64 word and its pin also need caller admission.
    return value


def prepare(features_q24, targets_dyadic, masks, ridge_pair, constraint_profile):
    """Uniform weight 1/N, legal-menu centering; no clipping of predictions."""
    need(type(features_q24) is tuple and 1 <= len(features_q24) <= MAX_ROWS, "rows")
    n, d = len(features_q24), len(features_q24[0])
    need(1 <= d <= MAX_FEATURES, "feature width")
    need(type(targets_dyadic) is tuple and type(masks) is tuple
         and len(targets_dyadic) == len(masks) == n, "row joins")
    x, y, active = [], [], [0] * COLUMNS
    for row, target, mask in zip(features_q24, targets_dyadic, masks):
        need(type(row) is tuple and len(row) == d
             and all(type(z) is int and abs(z) <= Q24 for z in row), "Q24 features")
        need(type(mask) is tuple and len(mask) == COLUMNS
             and all(type(v) is bool for v in mask) and any(mask), "legal menu")
        need(type(target) is tuple and len(target) == COLUMNS, "four target slots")
        converted = []
        for a in range(COLUMNS):
            if mask[a]:
                value = binary64_dyadic(target[a])
                need(abs(value) <= Fraction(1, 16), "teacher/64 target range")
                converted.append(value)
                active[a] += 1
            else:
