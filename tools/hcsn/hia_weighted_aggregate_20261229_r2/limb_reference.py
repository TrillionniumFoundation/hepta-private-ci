"""Exact Q48/Q61 composition through a guarded 32-bit multiply-add primitive.

This is a host reference; native execution is established only by retained HIA
receipts. It does not claim a native 151-buffer ABI or a speed improvement.
"""
from fractions import Fraction
import hashlib
import importlib.util
from pathlib import Path

BASE = 1 << 32
MASK = BASE - 1
MASS = 1 << 48
LIMIT = 1 << 64
ACC_LIMIT = 1 << 112
PREVIOUS_COMPILER_SHA256 = "4e45a77a88c80f9de7422e9fad054879584a476d837e23daae8d84ba722ef047"


def load_weights():
    path = Path(__file__).resolve().parent.parent / "positive_weight_q48_20261229/compiler.py"
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != PREVIOUS_COMPILER_SHA256:
        raise ValueError("previous Q48 compiler identity mismatch")
    spec = importlib.util.spec_from_file_location("previous_q48_compiler", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    weights, provenance = module.compile_weights(module.load_source()["weights"]["final_positive"])
    return weights, provenance


def mac32(a, b, c, d):
    """Return a*b+c+d exactly, or reject a noncanonical unsigned limb."""
    if any(type(x) is not int or not 0 <= x < BASE for x in (a, b, c, d)):
        raise ValueError("four canonical u32 limbs required")
    return a * b + c + d


def digits(value, count):
    if type(value) is not int or not 0 <= value < BASE**count:
        raise ValueError("nonnegative value does not fit the limb vector")
    return [(value // BASE**index) % BASE for index in range(count)]


def undigits(values):
    return sum(value * BASE**index for index, value in enumerate(values))


def multiply(q, magnitude, primitive=mac32):
    if type(q) is not int or not 0 < q <= MASS:
        raise ValueError("positive Q48 weight required")
    if type(magnitude) is not int or not 0 <= magnitude <= LIMIT:
        raise ValueError("Q61 magnitude outside the complete declared range")
    result = [0] * 5
    for i, a in enumerate(digits(q, 2)):
        carry = 0
        for j, b in enumerate(digits(magnitude, 3)):
            value = primitive(a, b, result[i + j], carry)
            result[i + j], carry = value % BASE, value // BASE
        result[i + 3] = carry
    if result[4] != 0 or undigits(result) > ACC_LIMIT:
        raise ArithmeticError("proved positive product bound exceeded")
    return result[:4]


def add_nonnegative(left, right, primitive=mac32):
    if len(left) != 4 or len(right) != 4:
        raise ValueError("four-limb operands required")
    result, carry = [], 0
    for a, b in zip(left, right):
        value = primitive(1, a, b, carry)
        result.append(value % BASE)
        carry = value // BASE
    if carry or undigits(result) > ACC_LIMIT:
        raise ArithmeticError("positive-mass partial accumulator bound exceeded")
    return result


def aggregate(weights, states, primitive=mac32):
    if len(weights) != 151 or len(states) != 151:
        raise ValueError("exact 151-component shape required")
    if any(type(q) is not int or q <= 0 for q in weights) or sum(weights) != MASS:
        raise ValueError("strictly positive integer weights of exact Q48 mass required")
    if any(type(x) is not int or abs(x) > LIMIT for x in states):
        raise ValueError("signed state outside the original Q61 range")
    positive, negative = [0] * 4, [0] * 4
    for q, state in zip(weights, states):
        product = multiply(q, abs(state), primitive)
        if state >= 0:
            positive = add_nonnegative(positive, product, primitive)
        else:
            negative = add_nonnegative(negative, product, primitive)
    accumulator = undigits(positive) - undigits(negative)
    quotient, remainder = divmod(abs(accumulator), MASS)
    if 2 * remainder > MASS or (2 * remainder == MASS and quotient % 2):
        quotient += 1
    output = -quotient if accumulator < 0 else quotient
    return output, accumulator


def independent_oracle(weights, states):
    value = sum(Fraction(q) * Fraction(x) for q, x in zip(weights, states))
    return round(value / MASS), int(value)
