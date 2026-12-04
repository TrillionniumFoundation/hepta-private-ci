"""Exact Q24 affine arithmetic using only bounded signed 64-bit intermediates.

This is a numerical reference, not the Cell authority or a deployed HIA bridge.
The original Rust constructor/batch/output/receipt checks remain necessary.
"""

Q = 1 << 24
LIMIT = 8 * Q
MAX_WIDTH = 4096
I64_MIN = -(1 << 63)
I64_MAX = (1 << 63) - 1


def checked_i64(value):
    if not I64_MIN <= value <= I64_MAX:
        raise OverflowError("signed 64-bit intermediate")
    return value


def trunc_div(numerator, denominator):
    """Integer-only reference for the original Rust signed division."""
    if denominator <= 0:
        raise ValueError("positive denominator required")
    magnitude = abs(numerator) // denominator
    return -magnitude if numerator < 0 else magnitude


def affine_reference(features, weights, bias):
    """Use arbitrary precision to model the original bounded i128 numerator."""
    if len(features) != len(weights) or not 1 <= len(features) <= MAX_WIDTH:
        raise ValueError("shape")
    if any(abs(value) > LIMIT for value in [*features, *weights, bias]):
        raise ValueError("Q24 input range")
    numerator = bias * Q + sum(x * w for x, w in zip(features, weights))
    return trunc_div(numerator, Q)


def affine_split(features, weights, bias):
    """Return the exact raw score; the original output-range gate follows it."""
    if len(features) != len(weights) or not 1 <= len(features) <= MAX_WIDTH:
        raise ValueError("shape")
    if any(abs(value) > LIMIT for value in [*features, *weights, bias]):
        raise ValueError("Q24 input range")
    quotient_sum = checked_i64(bias)
    residue_sum = 0
    for feature, weight in zip(features, weights):
        product = checked_i64(feature * weight)
        quotient_sum = checked_i64(quotient_sum + (product >> 24))
        residue_sum = checked_i64(residue_sum + (product & (Q - 1)))
    floor_score = checked_i64(quotient_sum + (residue_sum >> 24))
    residue = residue_sum & (Q - 1)
    correction = int(floor_score < 0 and residue != 0)
    return checked_i64(floor_score + correction)


def checked_direct_i64(features, weights, bias):
    """The tempting narrow-accumulator implementation; not a valid full bridge."""
    numerator = checked_i64(bias * Q)
    for feature, weight in zip(features, weights):
        numerator = checked_i64(numerator + checked_i64(feature * weight))
    return trunc_div(numerator, Q)
