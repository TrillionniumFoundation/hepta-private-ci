"""Exact finite-grid qualification for one fractional retention coordinate.

This module neither samples a random word nor evaluates a model. Constraints
are c * (candidate - reference) <= slack, with a prequalified reference.
"""

from fractions import Fraction


def ceil_fraction(value):
    return -((-value.numerator) // value.denominator)


def select_threshold(reference, constraints, bits):
    if type(bits) is not int or not 1 <= bits <= 64:
        raise ValueError("BIT_DOMAIN")
    if not isinstance(reference, Fraction) or not 0 <= reference <= 1:
        raise ValueError("REFERENCE_DOMAIN")
    if len(constraints) > 128:
        raise ValueError("ROW_CAP")
    quantities = [reference]
    for coefficient, slack in constraints:
        if not isinstance(coefficient, Fraction) or not isinstance(slack, Fraction):
            raise ValueError("RATIONAL_INPUT_REQUIRED")
        quantities.extend((coefficient, slack))
    if any(max(abs(v.numerator).bit_length(), v.denominator.bit_length()) > 1024
           for v in quantities):
        raise ValueError("RATIONAL_BITS_CAP")
    if any(slack < 0 for _, slack in constraints):
        return {"status": "REFERENCE_REJECTED"}

    lower, upper = -reference, 1 - reference
    for coefficient, slack in constraints:
        if coefficient > 0:
            upper = min(upper, slack / coefficient)
        elif coefficient < 0:
            lower = max(lower, slack / coefficient)
    if not lower <= 0 <= upper:
        raise ArithmeticError("QUALIFIED_REFERENCE_NOT_IN_INTERVAL")
    denominator = 1 << bits
    first = ceil_fraction(denominator * (reference + lower))
    last_fraction = denominator * (reference + upper)
    last = last_fraction.numerator // last_fraction.denominator
    interval = {"lower_error": str(lower), "upper_error": str(upper),
                "integer_min": str(first), "integer_max": str(last),
                "bits": bits, "denominator": str(denominator)}
    if first > last:
        return {"status": "GRID_INFEASIBLE", **interval}
    if not 0 <= first <= last <= denominator:
        raise ArithmeticError("GRID_INTERVAL_DOMAIN")

    target = reference * denominator
    floor_target = target.numerator // target.denominator
    alternatives = {min(last, max(first, floor_target)),
                    min(last, max(first, floor_target + 1))}
    numerator = min(alternatives, key=lambda k: (abs(Fraction(k) - target), k))
    candidate = Fraction(numerator, denominator)
    error = candidate - reference
    residuals = [slack - coefficient * error for coefficient, slack in constraints]
    if any(residual < 0 for residual in residuals):
        raise ArithmeticError("EXACT_FINAL_GATE_FAILED")
    if not abs(error) < Fraction(1, denominator):
        raise ArithmeticError("ADJACENT_GRID_BOUND_FAILED")
    endpoint = "STOP_ALL" if numerator == 0 else (
        "KEEP_ALL" if numerator == denominator else "COMPARE_WORD")
    return {"status": "QUALIFIED_DYADIC", **interval,
            "numerator": str(numerator), "candidate": str(candidate),
            "error": str(error), "gate_residuals": [str(v) for v in residuals],
            "endpoint": endpoint,
            "unsigned_word_threshold": str(numerator) if endpoint == "COMPARE_WORD" else None,
            "uniform_word_assumption_verified": False,
            "actual_policy_quality_claim": False}
