"""Outward rational margin bound for a specified binary32 rank-one contract.

This is a host numerical verifier, not an HIA implementation or a statement
that a model's execution backend satisfies the required arithmetic contract.
The caller must establish an outward bound on the exact merged update norm.
"""
from fractions import Fraction as F
from hashlib import sha256
from math import isqrt
import struct

U = F(1, 1 << 24)
SIGMA = F(1, 1 << 150)
FMAX = F((1 << 24) - 1) * (1 << 104)


def need(condition, message):
    if not condition:
        raise ValueError(message)


def f32_words(raw):
    need(type(raw) is bytes and len(raw) % 4 == 0, "complete immutable F32 words required")
    result = []
    for (bits,) in struct.iter_unpack("<I", raw):
        exponent, mantissa = (bits >> 23) & 255, bits & 0x7fffff
        need(exponent != 255, "nonfinite F32 input")
        significand = mantissa if exponent == 0 else (1 << 23) + mantissa
        shift = -149 if exponent == 0 else exponent - 150
        value = F(significand * (1 << shift)) if shift >= 0 else F(significand, 1 << -shift)
        result.append(-value if bits >> 31 else value)
    return result


def sqrt_upper(value, bits=80):
    need(type(value) is F and value >= 0, "nonnegative Fraction required")
    need(type(bits) is int and 1 <= bits <= 256, "square-root precision out of range")
    scale = 1 << bits
    numerator = value.numerator * scale * scale
    k = isqrt(numerator // value.denominator)
    if k * k * value.denominator < numerator:
        k += 1
    return F(k, scale)


def norm_upper(values):
    return sqrt_upper(sum((v * v for v in values), F(0)))


def pin(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def margin_bound(*, weight_block, features, base_logits, merged_radius, factor_b=None):
    """Bound every finite rank-one branch satisfying the stated norm/arithmetic.

    weight_block is row-major [2,d], features [d], base_logits [2]. Optional
    factor_b narrows the bound to factors with this actual B; otherwise the
    finite binary32 maximum bounds B. Every returned numeric bound is exact
    rational or an outward rational square-root bound.
    """
    w, x, s = map(f32_words, (weight_block, features, base_logits))
    d = len(x)
    need(1 <= d <= 64 and len(w) == 2 * d and len(s) == 2, "expected [2,d], [d], [2]")
    need(type(merged_radius) is F and merged_radius >= 0, "outward merged norm radius required")
    b = None if factor_b is None else f32_words(factor_b)
    need(b is None or len(b) == 2, "factor B must have two F32 words")
    b_one = 2 * FMAX if b is None else sum(map(abs, b), F(0))
    n = 2 * d
    alpha, beta = U * (2 + U), (2 + U) * SIGMA
    gamma = n * U / (1 - n * U)
    w_upper, x_upper = norm_upper(w), norm_upper(x)
    rank_one_upper = (merged_radius + U * w_upper + beta * sqrt_upper(F(2 * d))) / (1 - alpha)
    terms = {
        "rank_one_and_dot_relative": (1 + U) ** 2 * (1 + gamma) * sqrt_upper(F(2)) * rank_one_upper * x_upper,
        "dot_underflow_amplified_by_B": (1 + U) ** 2 * b_one * n * SIGMA / (1 - n * U),
        "base_logit_addition_relative": U * sum(map(abs, s), F(0)),
        "outer_absolute_rounding": 2 * (2 + U) * SIGMA,
    }
    maximum = sum(terms.values(), F(0))
    original_margin = s[1] - s[0]
    original_action = 1 if original_margin > 0 else 0
    return {
        "schema": "hepta.act-rank-one-machine-margin-bound.v1",
        "dimension": d, "rounding_node_bound": n,
        "inputs": {"weight_block": pin(weight_block), "features": pin(features), "base_logits": pin(base_logits),
                   "factor_b": None if factor_b is None else pin(factor_b)},
        "merged_radius_upper": merged_radius,
        "weight_block_norm_upper": w_upper, "feature_norm_upper": x_upper,
        "exact_rank_one_norm_upper": rank_one_upper,
        "factor_B_l1_upper": b_one,
        "terms": terms, "margin_change_upper": maximum,
        "base_margin": original_margin, "base_action": original_action,
        "target_1_impossible_under_contract": original_margin + maximum <= 0,
        "target_0_impossible_under_contract": original_margin - maximum > 0,
        "backend_contract_established_by_this_function": False,
        "merged_radius_established_by_this_function": False,
        "model_quality_or_generalization_claim": False,
    }


def serializable(value):
    if type(value) is F:
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    if type(value) is dict:
        return {k: serializable(v) for k, v in value.items()}
    if type(value) in (list, tuple):
        return [serializable(v) for v in value]
    return value
