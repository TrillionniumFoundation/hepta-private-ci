"""Exact F32 norm checks and conditional enclosure of the legacy F64 gate.

No model imports, backend calls, filesystem writes, or implicit pow assumption.
"""
from fractions import Fraction
from math import isqrt
import struct

U64 = Fraction(1, 1 << 53)
MAX_WORDS = 1 << 20


def f32_values(raw):
    if not isinstance(raw, bytes) or len(raw) % 4 or not 1 <= len(raw) // 4 <= MAX_WORDS:
        raise ValueError("expected 1..2^20 F32 words")
    out = []
    for (bits,) in struct.iter_unpack("<I", raw):
        sign, exponent, fraction = bits >> 31, (bits >> 23) & 255, bits & 0x7fffff
        if exponent == 255:
            raise ValueError("nonfinite F32 word")
        mantissa = fraction if exponent == 0 else (1 << 23) + fraction
        shift = -149 if exponent == 0 else exponent - 150
        value = (Fraction(mantissa << shift) if shift >= 0
                 else Fraction(mantissa, 1 << -shift))
        out.append(-value if sign else value)
    return out


def nonnegative_fraction(value, name):
    if type(value) not in (int, Fraction) or value < 0:
        raise ValueError(name + " must be a nonnegative exact int/Fraction")
    return Fraction(value)


def f64_word(raw):
    if not isinstance(raw, bytes) or len(raw) != 8:
        raise ValueError("expected one F64 word")
    bits = struct.unpack("<Q", raw)[0]
    if (bits >> 52) & 2047 == 2047:
        raise ValueError("nonfinite F64 word")
    return Fraction.from_float(struct.unpack("<d", raw)[0])


def gamma(nodes):
    if type(nodes) is not int or not 0 <= nodes <= MAX_WORDS + 2:
        raise ValueError("unsupported arithmetic node bound")
    product = nodes * U64
    return product / (1 - product)


def sqrt_upper(value, bits=80):
    value = nonnegative_fraction(value, "radicand")
    if type(bits) is not int or not 0 <= bits <= 512:
        raise ValueError("unsupported outward grid")
    scale = 1 << bits
    root = isqrt(value.numerator * scale * scale // value.denominator)
    if root * root * value.denominator < value.numerator * scale * scale:
        root += 1
    return Fraction(root, scale)


def exact_candidate_norm(candidate, reference, limit):
    x, w = f32_values(candidate), f32_values(reference)
    if len(x) != len(w):
        raise ValueError("candidate/reference extent mismatch")
    limit = nonnegative_fraction(limit, "limit")
    denominator = sum((v * v for v in w), Fraction())
    if denominator == 0:
        raise ValueError("zero reference norm")
    numerator = sum(((a - b) ** 2 for a, b in zip(x, w)), Fraction())
    return {"words": len(w), "delta_squared": numerator,
            "reference_squared": denominator, "limit": limit,
            "exact_budget_pass": numerator <= limit * limit * denominator,
            "original_machine_gate_evaluated": False,
            "source_of_budget": "additional exact ideal-budget check"}


def machine_gate_radius(reference, limit, *, pow_relative_error,
                        fixed_denominator_f64=None):
    """Conditional superset of all candidates accepted by a bound legacy gate.

    pow_relative_error is mandatory and must be justified by the caller's
    separately bound arithmetic contract. This function does not establish it.
    A fixed denominator is valid only for the identical observed reduction.
    """
    w = f32_values(reference)
    limit = nonnegative_fraction(limit, "limit")
    eps = nonnegative_fraction(pow_relative_error, "pow_relative_error")
    if eps >= 1:
        raise ValueError("pow relative error must be below one")
    denominator = sum((v * v for v in w), Fraction())
    if denominator == 0:
        raise ValueError("zero reference norm")
    nodes = len(w)
    lower_n = 1 - gamma(nodes + 2)
    if fixed_denominator_f64 is None:
        upper_d = (1 + gamma(nodes - 1)) * denominator
        denominator_scope = "all reductions within the stated node contract"
    else:
        upper_d = f64_word(fixed_denominator_f64)
        if not (1 - gamma(nodes - 1)) * denominator <= upper_d <= (
                1 + gamma(nodes - 1)) * denominator or upper_d <= 0:
            raise ValueError("observed denominator violates arithmetic contract")
        denominator_scope = "one identical bound denominator observation"
    squared = upper_d * limit * limit / ((1 - eps) ** 2 * (1 - U64) * lower_n)
    return {"words": nodes, "reference_squared": denominator,
            "denominator_upper": upper_d, "denominator_scope": denominator_scope,
            "limit": limit, "pow_relative_error": eps,
            "radius_squared_upper": squared, "radius_upper": sqrt_upper(squared),
            "conditional_on_external_arithmetic_contract": True,
            "backend_contract_established_by_this_function": False,
            "pow_contract_established_by_this_function": False,
            "global_gate_or_model_quality_established": False}
