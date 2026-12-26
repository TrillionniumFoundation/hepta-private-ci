"""Exact host reference and conservative integer encodings. No native calls.

This module is source-only until the new profile is reviewed and frozen.
The supplied upper cost ratio is an assumption, not an exp implementation.
"""
from fractions import Fraction

U32_MAX = (1 << 32) - 1
U16_MAX = (1 << 16) - 1
ACCEPT, DENY, INVALID = 1, 0, 2
GENERAL_PROFILE = "hepta.hia.visible-risk-budget.general.v1"
HALF_PROFILE = "hepta.hia.visible-risk-budget.half.v1"
HALF_PROBABILITY_WORDS = (512, 513, 1024, 1025, 1026)
HALF_FEE_WORDS = (65537, 65538)


def admit_abi(arguments):
    """Preserve original JSON integers; reject bool, coercion and wrap."""
    if type(arguments) is not list or len(arguments) != 5:
        raise ValueError("Exactly five original JSON arguments are required")
    if any(type(x) is not int or not 0 <= x <= U32_MAX for x in arguments):
        raise ValueError("Every original argument must be an exact u32 integer")
    return tuple(arguments)


def unpack(arguments):
    probability, fee, q0, q1, qp = admit_abi(arguments)
    d, n = divmod(probability, 512)
    fden, fnum = divmod(fee, 65536)
    if probability >= (1 << 18):
        return None, "reserved_probability_bits"
    if not 1 <= d <= 256:
        return None, "zero_or_out_of_range_denominator"
    if not 0 <= n <= d:
        return None, "numerator_exceeds_denominator"
    if not 1 <= fnum <= U16_MAX or not 1 <= fden <= U16_MAX:
        return None, "zero_fee_component"
    return (n, d, fnum, fden, q0, q1, qp), None


def exact_reference(arguments, *, profile=GENERAL_PROFILE):
    words = admit_abi(arguments)
    if profile not in (GENERAL_PROFILE, HALF_PROFILE):
        raise ValueError("Unknown explicitly versioned gate profile")
    values, reason = unpack(arguments)
    if values is None:
        return {"return_word": INVALID, "reason": reason, "arguments": words}
    if profile == HALF_PROFILE and (
            words[0] not in HALF_PROBABILITY_WORDS or words[1] not in HALF_FEE_WORDS):
        return {"return_word": INVALID, "reason": "outside_half_profile",
                "arguments": words}
    n, d, fnum, fden, q0, q1, qp = values
    left = fnum * (n * q1 + (d - n) * q0)
    right = fden * d * qp
    return {"return_word": ACCEPT if left <= right else DENY,
            "reason": "within_budget" if left <= right else "budget_exceeded",
            "arguments": words, "n": n, "d": d, "fnum": fnum, "fden": fden,
            "left_decimal": str(left), "right_decimal": str(right),
            "difference_decimal": str(right - left),
            "products_below_2_to_56": 0 <= left < (1 << 56) and
                                      0 <= right < (1 << 56)}


def fraction_verdict(arguments, *, profile=GENERAL_PROFILE):
    """Independent rational expression; does not reuse cross-products."""
    words = admit_abi(arguments)
    values, _ = unpack(arguments)
    if profile not in (GENERAL_PROFILE, HALF_PROFILE):
        raise ValueError("Unknown explicitly versioned gate profile")
    if values is None:
        return INVALID
    if profile == HALF_PROFILE and (
            words[0] not in HALF_PROBABILITY_WORDS or words[1] not in HALF_FEE_WORDS):
        return INVALID
    n, d, fnum, fden, q0, q1, qp = values
    probability = Fraction(n, d)
    mixture = (1 - probability) * q0 + probability * q1
    return ACCEPT if Fraction(fnum, fden) * mixture <= qp else DENY


def decode_return(arguments, returned, *, profile):
    admit_abi(arguments)
    if type(returned) is not int or returned not in (DENY, ACCEPT, INVALID):
        raise ValueError("Return must be exactly one of u32 codes 0, 1, 2")
    expected = exact_reference(arguments, profile=profile)
    if returned != expected["return_word"]:
        raise ValueError("Returned integer gate differs from the exact reference")
    return expected


def scaled_budget(numerator, denominator, scale, *, upper):
    """Ceil child bounds; floor parent allowance. Never clamp an overflow."""
    if (type(numerator) is not int or numerator < 0 or
            type(denominator) is not int or denominator <= 0 or
            type(scale) is not int or scale <= 0 or type(upper) is not bool):
        raise ValueError("Nonnegative rational, positive integer scale and bool direction required")
    product = numerator * scale
    result = ((product + denominator - 1) // denominator if upper
              else product // denominator)
    if result > U32_MAX:
        raise ValueError("The scaled bound is not representable; no saturation")
    return result


def encode_upper_cost_ratio(bound_numerator, bound_denominator, denominator):
    """Encode an already certified positive bound; this does not compute exp."""
    if (type(bound_numerator) is not int or bound_numerator <= 0 or
            type(bound_denominator) is not int or bound_denominator <= 0 or
            type(denominator) is not int or not 1 <= denominator <= U16_MAX):
        raise ValueError("Positive rational bound and positive u16 denominator required")
    numerator = (bound_numerator * denominator + bound_denominator - 1) // bound_denominator
    if not 1 <= numerator <= U16_MAX:
        raise ValueError("No representable upper fee ratio for this chosen denominator")
    return numerator + 65536 * denominator
