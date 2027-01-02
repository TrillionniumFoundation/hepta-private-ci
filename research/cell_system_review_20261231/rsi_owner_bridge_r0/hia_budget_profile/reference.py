"""Exact reference for the new one-sided R2 numeric profile, without state."""

from fractions import Fraction
from math import ceil

INVALID = 1 << 62
MAX_D = 1 << 20
MAX_A = 100000
MAX_K = 1024
U64_MAX = (1 << 64) - 1


def inverse_alpha(alpha_ppm, comparison_count):
    """Return the exact least sufficient D, or the reserved rejection value."""
    if (type(alpha_ppm) is not int or type(comparison_count) is not int
            or not 1 <= alpha_ppm <= MAX_A
            or not 1 <= comparison_count <= MAX_K):
        return INVALID
    required = Fraction(1000000 * comparison_count, alpha_ppm)
    denominator = ceil(required)
    return denominator if denominator <= MAX_D else INVALID


def valid_inverse_alpha(value):
    """Strict result decoding; truthiness would accept the nonzero sentinel."""
    return type(value) is int and 10 <= value <= MAX_D


def range_certificate(alpha_ppm, comparison_count, denominator):
    """Exact minimality and total family-bound inequalities; no allocation."""
    if not (type(alpha_ppm) is int and type(comparison_count) is int
            and 1 <= alpha_ppm <= MAX_A and 1 <= comparison_count <= MAX_K
            and valid_inverse_alpha(denominator)):
        return False
    numerator = 1000000 * comparison_count
    return (alpha_ppm * (denominator - 1) < numerator <= alpha_ppm * denominator
            and Fraction(comparison_count, denominator) <= Fraction(alpha_ppm, 1000000))
