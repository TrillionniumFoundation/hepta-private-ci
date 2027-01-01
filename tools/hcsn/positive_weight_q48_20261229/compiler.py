"""Exact positive Q48 weight compilation and a bounded integer reference.

This module does not execute an HIA kernel or quantize decay rates.
"""
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path

SIZE = 151
BITS = 48
MASS = 1 << BITS
STATE_LIMIT = 1 << 64
SOURCE_SHA256 = "51dbefeffef009b093179292f4b20966025ca8ff23e9ccc821912552d5514e1b"


def load_source():
    path = Path(__file__).resolve().parent.parent / "analytic_target_20261229/RESULTS.portable_v2.json"
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SOURCE_SHA256:
        raise ValueError("frozen analytic result SHA256 mismatch")
    return json.loads(raw)


def compile_weights(weights):
    if len(weights) != SIZE:
        raise ValueError("the fixed 151-weight shape is required")
    if any(not math.isfinite(w) or w <= 0 for w in weights):
        raise ValueError("finite strictly positive weights required")
    exact = [Fraction.from_float(float(w)) for w in weights]
    total = sum(exact)
    shares = [MASS * w / total for w in exact]
    integers = [s.numerator // s.denominator for s in shares]
    remainder = MASS - sum(integers)
    order = sorted(range(SIZE), key=lambda i: (-(shares[i] - integers[i]), i))
    for i in order[:remainder]:
        integers[i] += 1
    if min(integers) <= 0 or sum(integers) != MASS:
        raise ValueError("positive exact-mass quantization is not admitted")
    distance = sum(abs(Fraction(q, MASS) - w) for q, w in zip(integers, exact))
    bound = Fraction(SIZE, MASS) + abs(total - 1)
    if distance > bound or distance > Fraction(1, 10**12):
        raise ValueError("exact weight perturbation exceeds its declared budget")
    return integers, {"input_exact_mass": str(total),
                      "exact_l1_distance": str(distance),
                      "exact_l1_bound": str(bound),
                      "minimum_integer_weight": min(integers),
                      "fraction_bits": BITS, "integer_mass": sum(integers)}


def round_scaled_integer(value):
    """Divide by 2**48, rounding nearest with ties to even for either sign."""
    quotient, remainder = divmod(abs(value), MASS)
    if 2 * remainder > MASS or (2 * remainder == MASS and quotient % 2):
        quotient += 1
    return -quotient if value < 0 else quotient


def weighted_state(integer_weights, raw_states):
    if len(integer_weights) != SIZE or len(raw_states) != SIZE:
        raise ValueError("fixed weight/state dimensions required")
    if any(type(q) is not int or q <= 0 for q in integer_weights) or sum(integer_weights) != MASS:
        raise ValueError("positive integer weights with exact Q48 mass required")
    if any(type(x) is not int or abs(x) > STATE_LIMIT for x in raw_states):
        raise ValueError("signed Q61 state lies outside the declared raw bound")
    accumulator = sum(q * x for q, x in zip(integer_weights, raw_states))
    if abs(accumulator) > 1 << 112:
        raise ArithmeticError("proved signed-i128 accumulator range was exceeded")
    return round_scaled_integer(accumulator)
