"""Exact rational coefficient, shape, error, and range derivations."""

from decimal import Decimal, localcontext, ROUND_CEILING
from fractions import Fraction
from math import comb, factorial

from monotone import COEFFICIENTS, Q, R, U64_MAX


def fraction_record(value):
    with localcontext() as context:
        context.prec = 60
        context.rounding = ROUND_CEILING
        decimal = str(Decimal(value.numerator) / Decimal(value.denominator))
    return {"numerator": value.numerator, "denominator": value.denominator,
            "decimal_rounded_up": decimal}


def exact_coefficients(channel):
    exponential = [Fraction((-1) ** k, factorial(k)) for k in range(21)]
    if channel == "call":
        monomial = exponential.copy()
        monomial[0] -= 1
        monomial[1] += 1
    elif channel == "risk":
        monomial = [Fraction(0)] * 22
        for k, value in enumerate(exponential):
            monomial[k] += value
            monomial[k + 1] += value
    else:
        raise ValueError("unknown channel")
    degree = len(monomial) - 1
    return [sum(monomial[k] * 4**k * Fraction(comb(index, k), comb(degree, k))
                for k in range(index + 1)) for index in range(degree + 1)]


def nearest_nonnegative(value):
    return (2 * value.numerator + value.denominator) // (2 * value.denominator)


def channel_derivation(channel):
    coefficients = exact_coefficients(channel)
    degree = len(coefficients) - 1
    rounded = [nearest_nonnegative(value * Q) for value in coefficients]
    if rounded != list(COEFFICIENTS[channel]):
        raise AssertionError("literal implementation coefficients differ from rational derivation")
    differences = [b - a for a, b in zip(coefficients, coefficients[1:])]
    ordered = all(delta >= 0 for delta in differences) if channel == "call" else all(delta <= 0 for delta in differences)
    errors = [abs(value - Fraction(encoded, Q)) for value, encoded in zip(coefficients, rounded)]
    if not ordered or min(coefficients) < 0 or max(errors) > Fraction(1, 2 * Q):
        raise AssertionError("Bernstein coefficient shape or quantization claim failed")
    if channel == "risk" and max(coefficients) > 1:
        raise AssertionError("risk coefficient exceeds one")
    remainder = Fraction(4**21, factorial(21))
    polynomial_error = remainder if channel == "call" else 5 * remainder
    encoded_error = polynomial_error + Fraction(2 * degree + 1, 2 * Q)
    real_error = encoded_error + Fraction(1, 2 * Q)
    numerator_bound = R * max(rounded)
    if numerator_bound > U64_MAX:
        raise AssertionError("convex numerator exceeds unsigned 64-bit range")
    intervals = [(value, value) for value in rounded]
    levels = []
    for level in range(1, degree + 1):
        next_intervals = []
        for left, right in zip(intervals, intervals[1:]):
            next_intervals.append((min(left[0], right[0]), max(left[1], right[1])))
        levels.append({"level": level, "output_intervals": next_intervals,
                       "largest_product_or_sum_bound": R * max(pair[1] for pair in next_intervals)})
        intervals = next_intervals
    return {"degree": degree, "convex_combinations": degree * (degree + 1) // 2,
            "checked_arithmetic_operations": 2 * degree * (degree + 1) + 1,
            "exact_coefficients": [fraction_record(value) for value in coefficients],
            "encoded_coefficients": rounded, "exact_coefficients_ordered": ordered,
            "coefficient_quantization_error": [fraction_record(error) for error in errors],
            "polynomial_error": fraction_record(polynomial_error),
            "encoded_input_error": fraction_record(encoded_error),
            "nearest_real_input_error": fraction_record(real_error),
            "largest_product_or_sum_bound": numerator_bound,
            "all_intermediates_also_fit_signed_i64": numerator_bound < 1 << 63,
            "levels": levels,
            "monotonicity": "nondecreasing" if channel == "call" else "nonincreasing"}


def proof_record():
    channels = {name: channel_derivation(name) for name in COEFFICIENTS}
    return {"schema": "hcsn.hia.monotone-q28.analytic.v1", "q": Q,
            "encoded_domain": [0, R], "abi": "u64 -> u64", "channels": channels,
            "scope": "Conditional all-input arithmetic/shape proof for the specified integer algorithm; no actual HIA admission or native refinement assertion."}
