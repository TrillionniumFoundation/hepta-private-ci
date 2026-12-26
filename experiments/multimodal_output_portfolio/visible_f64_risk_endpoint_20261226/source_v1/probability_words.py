"""Exact decoding of probability words; no floating arithmetic or model call."""
from fractions import Fraction as Q

MAX_P_BITS = 1075
MAX_INTERMEDIATE_BITS = 4096
SQ = 1 << 20
Q_MAX = 256 * SQ
GRID = 256

class ProbabilityInputError(ValueError):
    pass

def integer(value, label, lower, upper):
    if type(value) is not int or not lower <= value <= upper:
        raise ProbabilityInputError(label + ": exact bounded int required")
    return value

def rational(value, label, lower, upper, bits):
    if (type(value) is not Q or not lower <= value <= upper
            or abs(value.numerator).bit_length() > bits
            or value.denominator.bit_length() > bits):
        raise ProbabilityInputError(label + ": bounded exact Fraction required")
    return value

def checked(value):
    """Post-operation bound; an oversized result was already computed."""
    if type(value) is int:
        bits = abs(value).bit_length()
    elif type(value) is Q:
        bits = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
    else:
        raise ProbabilityInputError("Checked arithmetic requires int or Fraction")
    if bits > MAX_INTERMEDIATE_BITS:
        raise ProbabilityInputError("Exact intermediate bit cap")
    return value

def decode_probability_word(word):
    """Canonical big-endian u64 hexadecimal, including retained negative zero."""
    if (type(word) is not str or len(word) != 16
            or any(c not in "0123456789abcdef" for c in word)):
        raise ProbabilityInputError("Canonical lowercase 16-hex probability word required")
    raw = int(word, 16)
    sign = raw >> 63
    exponent = (raw >> 52) & 2047
    tail = raw & ((1 << 52) - 1)
    magnitude = raw & ((1 << 63) - 1)
    if exponent == 2047:
        raise ProbabilityInputError("NaN or infinite probability word")
    if sign and magnitude:
        raise ProbabilityInputError("Negative nonzero probability")
    if magnitude > 0x3ff0000000000000:
        raise ProbabilityInputError("Probability exceeds one")
    if exponent == 0:
        value = Q(tail, 1 << 1074)
    else:
        mantissa = (1 << 52) + tail
        shift = exponent - 1023 - 52
        value = Q(mantissa << shift, 1) if shift >= 0 else Q(mantissa, 1 << (-shift))
    rational(value, "decoded p", Q(), Q(1), MAX_P_BITS)
    return {
        "schema": "risk.probability-word.v1",
        "word_be_hex": word, "encoding": "ieee754.binary64.big-endian-bits",
        "sign_bit": sign, "exponent_bits": exponent, "fraction_bits": tail,
        "negative_zero_preserved": bool(sign and magnitude == 0),
        "exact_value": value, "floating_arithmetic_performed": False,
    }

def upper_endpoint(p, q0, q1):
    """The endpoint is a risk bound parameter, never a successor-law change."""
    rational(p, "p", Q(), Q(1), MAX_P_BITS)
    integer(q0, "q0", 0, Q_MAX)
    integer(q1, "q1", 0, Q_MAX)
    numerator = checked(GRID * p.numerator)
    denominator = p.denominator
    if q1 >= q0:
        n = (numerator + denominator - 1) // denominator
        direction = "ceil"
    else:
        n = numerator // denominator
        direction = "floor"
    p_safe = Q(n, GRID)
    actual_quantized = checked((1 - p) * Q(q0, SQ) + p * Q(q1, SQ))
    envelope = Q((GRID - n) * q0 + n * q1, GRID * SQ)
    extra = checked(envelope - actual_quantized)
    max_extra = Q(abs(q1 - q0), GRID * SQ)
    if not (0 <= n <= GRID and 0 <= extra <= max_extra):
        raise ArithmeticError("Internal endpoint invariant")
    return {
        "schema": "risk.probability-upper-endpoint.v1",
        "original_p": p, "risk_numerator": n, "risk_denominator": GRID,
        "risk_endpoint": p_safe, "direction": direction,
        "q0": q0, "q1": q1, "budget_scale": SQ,
        "original_p_quantized_child_mixture": actual_quantized,
        "risk_endpoint_child_mixture": envelope,
        "probability_slack": extra, "probability_slack_upper": max_extra,
        "probability_role": "risk_upper_parameter_only",
        "changes_event_law_or_sampling_or_C0": False,
    }
