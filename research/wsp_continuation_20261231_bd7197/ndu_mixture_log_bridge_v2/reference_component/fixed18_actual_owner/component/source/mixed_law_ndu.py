"""Exact finite-law NDU extrema and a bounded complete gain cover.

Inputs are exact rational complete payoffs. No IO, RNG, gradient, model, or
native execution. The caller must separately authenticate the complete law.
"""
from fractions import Fraction as Q
from math import isqrt

MAX_STATES = 64
MAX_INPUT_BITS = 512
MAX_CELLS = 256
MAX_SQRT_BITS = 256


def need(condition, code):
    if not condition:
        raise ValueError(code)


def exact_input(x):
    return type(x) is Q and max(abs(x.numerator).bit_length(), x.denominator.bit_length()) <= MAX_INPUT_BITS


def sign(x):
    return (x > 0) - (x < 0)


def radical_sign(d, a, b):
    """Exact sign(d + sqrt(a) - sqrt(b)), including zero radicands."""
    need(all(type(x) is Q for x in (d, a, b)) and a >= 0 and b >= 0, "EXACT_NONNEGATIVE_RADICALS")
    if d < 0:
        return -radical_sign(-d, b, a)
    if d == 0:
        return sign(a - b)
    if a == 0:
        return sign(d * d - b)
    k = d * d + a - b
    if k >= 0:
        return 1
    return sign(4 * d * d * a - k * k)


def validate(A, B, payoff, beta, delta, low, high):
    need(type(A) is tuple and type(B) is tuple and type(payoff) is tuple
         and 1 <= len(A) <= MAX_STATES and len(A) == len(B) == len(payoff), "FINITE_EQUAL_LENGTH_TUPLES")
    need(all(exact_input(x) for x in (*A, *B, *payoff, beta, delta, low, high)), "BOUNDED_EXACT_INPUTS")
    need(all(x >= 0 for x in (*A, *B)) and sum(A, Q()) == sum(B, Q()) == 1, "NORMALIZED_PROBABILITY_LAWS")
    need(beta >= 0 and delta > 0 and 0 <= low <= high <= 1, "NDU_AND_MIXTURE_DOMAIN")
    m0 = sum((p * g for p, g in zip(A, payoff)), Q())
    mB = sum((p * g for p, g in zip(B, payoff)), Q())
    q0 = sum((p * g * g for p, g in zip(A, payoff)), Q())
    qB = sum((p * g * g for p, g in zip(B, payoff)), Q())
    need(q0 >= m0 * m0 and qB >= mB * mB, "ENDPOINT_VARIANCES")
    return {"m0": m0, "d": mB - m0, "q0": q0, "e": qB - q0,
            "beta": beta, "delta": delta, "low": low, "high": high}


def value_at(moments, theta):
    need(type(theta) is Q and moments["low"] <= theta <= moments["high"], "FIXED_MOMENT_DOMAIN")
    mean = moments["m0"] + moments["d"] * theta
    variance = moments["q0"] + moments["e"] * theta - mean * mean
    need(variance >= 0, "FEASIBLE_VARIANCE")
    beta, delta = moments["beta"], moments["delta"]
    return {"rational": mean + beta * delta,
            "negative_sqrt_radicand": beta * beta * delta * (delta + variance)}


def compare_values(left, right):
    """Sign of (left rational-sqrt) minus (right rational-sqrt)."""
    return radical_sign(left["rational"] - right["rational"],
                        right["negative_sqrt_radicand"], left["negative_sqrt_radicand"])


def extrema_fixed_payoff(A, B, payoff, beta, delta, low, high):
    m = validate(A, B, payoff, beta, delta, low, high)
    left, right = value_at(m, low), value_at(m, high)
    maximum_theta = high if compare_values(right, left) > 0 else low
    maximum = right if maximum_theta == high else left
    stationary = None
    if low == high:
        minimum_theta, minimum, reason = low, left, "SINGLETON_DOMAIN"
    elif beta == 0:
        minimum_theta = high if m["d"] < 0 else low
        minimum = right if minimum_theta == high else left
        reason = "LINEAR_MEAN_ENDPOINT"
    elif m["d"] == 0:
        minimum_theta = high if m["e"] > 0 else low
        minimum = right if minimum_theta == high else left
        reason = "CONSTANT_MEAN_MAXIMUM_VARIANCE_ENDPOINT"
    else:
        a = m["e"] / (2 * m["d"])
        radius_squared = m["q0"] - m["e"] * m["m0"] / m["d"] + a * a
        need(radius_squared >= 0, "COMPLETED_SQUARE_RADIUS")
        k = delta + radius_squared
        t = k / (1 + beta * beta * delta)
        lower_mean_theta, upper_mean_theta = ((low, high) if m["d"] > 0 else (high, low))
        lower_mean = m["m0"] + m["d"] * lower_mean_theta
        upper_mean = m["m0"] + m["d"] * upper_mean_theta
        if radical_sign(a - lower_mean, Q(), t) <= 0:
            minimum_theta = lower_mean_theta
            minimum = value_at(m, minimum_theta)
            reason = "CLAMP_STATIONARY_TO_LOW_MEAN"
        elif radical_sign(a - upper_mean, Q(), t) >= 0:
            minimum_theta = upper_mean_theta
            minimum = value_at(m, minimum_theta)
            reason = "CLAMP_STATIONARY_TO_HIGH_MEAN"
        else:
            need(radius_squared - t >= 0, "INTERIOR_STATIONARY_VARIANCE")
            minimum_theta = {"rational": (a - m["m0"]) / m["d"],
                             "sqrt_coefficient": -1 / m["d"], "sqrt_radicand": t}
            minimum = {"rational": a + beta * delta,
                       "negative_sqrt_radicand": k * (1 + beta * beta * delta)}
            stationary = {"mean_rational": a, "negative_sqrt_radicand": t,
                          "variance": radius_squared - t}
            reason = "INTERIOR_GLOBAL_MINIMUM_OF_CONVEX_LAW_OBJECTIVE"
    return {"schema": "hepta.mixed-law-ndu.extrema.v1", "minimum": minimum,
            "minimum_theta": minimum_theta, "minimum_reason": reason, "stationary": stationary,
            "maximum": maximum, "maximum_theta": maximum_theta,
            "endpoint_values": (left, right), "moments": m,
            "complete_payoff_law_authenticated": False, "actual_policy_adoption_admitted": False}


def separate_extrema_gain_lower(A, B, candidate, baseline, beta, delta, low, high):
    g = extrema_fixed_payoff(A, B, candidate, beta, delta, low, high)
    h = extrema_fixed_payoff(A, B, baseline, beta, delta, low, high)
    lower = {"rational": g["minimum"]["rational"] - h["maximum"]["rational"],
             "positive_sqrt_radicand": h["maximum"]["negative_sqrt_radicand"],
             "negative_sqrt_radicand": g["minimum"]["negative_sqrt_radicand"]}
    return {"candidate": g, "baseline": h, "gain_lower": lower,
            "gain_lower_sign": radical_sign(lower["rational"], lower["positive_sqrt_radicand"], lower["negative_sqrt_radicand"]),
            "exact_minimum_gain_claimed": False, "actual_policy_adoption_admitted": False}


def sqrt_interval(value, bits):
    need(type(value) is Q and value >= 0 and type(bits) is int and 1 <= bits <= MAX_SQRT_BITS,
         "BOUNDED_SQRT_PRECISION")
    scale = 1 << bits
    scaled_numerator = value.numerator << (2 * bits)
    root = isqrt(scaled_numerator // value.denominator)
    lower = Q(root, scale)
    upper = lower if root * root * value.denominator == scaled_numerator else Q(root + 1, scale)
    return lower, upper


def value_interval(value, bits):
    lo, hi = sqrt_interval(value["negative_sqrt_radicand"], bits)
    return value["rational"] - hi, value["rational"] - lo


def derivative_lipschitz(m):
    def vp(theta):
        return m["e"] - 2 * m["d"] * (m["m0"] + m["d"] * theta)
    return abs(m["d"]) + m["beta"] * max(abs(vp(m["low"])), abs(vp(m["high"]))) / 2


def complete_gain_cover(A, B, candidate, baseline, beta, delta, low, high, cells, bits):
    need(type(cells) is int and 1 <= cells <= MAX_CELLS, "FIXED_COMPLETE_COVER_SIZE")
    need(type(bits) is int and 1 <= bits <= MAX_SQRT_BITS, "FIXED_PRECISION")
    g = validate(A, B, candidate, beta, delta, low, high)
    h = validate(A, B, baseline, beta, delta, low, high)
    constant = derivative_lipschitz(g) + derivative_lipschitz(h)
    width = (high - low) / cells
    radius = width / 2
    records = []
    for index in range(cells):
        center = low + (Q(index) + Q(1, 2)) * width
        gl, gu = value_interval(value_at(g, center), bits)
        hl, hu = value_interval(value_at(h, center), bits)
        lower, upper = gl - hu, gu - hl
        records.append({"index": index, "center": center, "radius": radius,
                        "center_lower": lower, "center_upper": upper,
                        "cell_global_lower": lower - constant * radius})
    lower = min(r["cell_global_lower"] for r in records)
    upper = min(r["center_upper"] for r in records)
    need(lower <= upper, "COMPLETE_GAIN_BOUND_ORDER")
    return {"schema": "hepta.mixed-law-ndu.complete-gain-cover.v1", "records": tuple(records),
            "global_minimum_gain_lower": lower, "global_minimum_gain_upper": upper,
            "remaining_gap": upper - lower, "lipschitz": constant,
            "cells": cells, "sqrt_bits": bits, "whole_frozen_interval_covered": True,
            "strict_positive_gain_proved_for_supplied_law": lower > 0,
            "complete_payoff_law_authenticated": False, "actual_policy_adoption_admitted": False,
            "new_model_gradient_RNG_or_HIA_calls": 0}
