"""Exact scalar F32 NDU planning for an independently authenticated affine payoff law.

Pure Fraction arithmetic: no IO, float conversions, model, optimizer or gradients.
The caller must separately establish the complete payoff law and protected interval.
"""
from fractions import Fraction as Q
from exact_affine_planner import nonnegative_f32_value, MAX_F32_WORD

MAX_INPUT_BITS = 4096
FIELDS = ("m0", "m1", "v0", "c", "v1", "beta", "delta")

def need(ok, message):
    if not ok:
        raise ValueError(message)

def sign(x):
    return (x > 0) - (x < 0)

def exact_q(x):
    return type(x) is Q and max(abs(x.numerator).bit_length(), x.denominator.bit_length()) <= MAX_INPUT_BITS

def law_checked(law):
    need(type(law) is dict and set(law) == set(FIELDS), "EXACT_AFFINE_MOMENT_FIELDS")
    need(all(exact_q(law[k]) for k in FIELDS), "BOUNDED_EXACT_RATIONAL_MOMENTS")
    need(law["beta"] > 0 and law["delta"] > 0, "POSITIVE_NDU_PARAMETERS")
    need(law["v0"] >= 0 and law["v1"] >= 0 and law["c"]**2 <= law["v0"]*law["v1"],
         "POSITIVE_SEMIDEFINITE_AFFINE_COVARIANCE")
    return law

def mean_variance_scale(law, z):
    need(type(z) is Q and z >= 0, "NONNEGATIVE_EXACT_PARAMETER")
    mu = law["m0"] + law["m1"]*z
    variance = law["v0"] + 2*law["c"]*z + law["v1"]*z*z
    need(variance >= 0, "PSD_VARIANCE_RECHECK")
    return mu, 1 + variance/law["delta"]

def derivative_sign_checked(law, z):
    _, scale = mean_variance_scale(law, z)
    m, h, beta = law["m1"], law["c"] + law["v1"]*z, law["beta"]
    if m == 0:
        return -sign(h)
    if h == 0:
        return sign(m)
    if sign(m) != sign(h):
        return sign(m)
    squared = m*m*scale - beta*beta*h*h
    return sign(squared) if m > 0 else -sign(squared)

def derivative_sign(law, z):
    return derivative_sign_checked(law_checked(law), z)

def radical_difference_sign(d, s1, s2):
    """Return sign(d + sqrt(s1) - sqrt(s2)), with both scales >= 1."""
    need(all(type(x) is Q for x in (d, s1, s2)) and s1 >= 1 and s2 >= 1,
         "EXACT_NDU_RADICAL_DOMAIN")
    if d < 0:
        return -radical_difference_sign(-d, s2, s1)
    if d == 0:
        return sign(s1 - s2)
    k = d*d + s1 - s2
    if k >= 0:
        return 1
    return sign(4*d*d*s1 - k*k)

def objective_difference_sign(law, z1, z2):
    """Exact sign of J(z2)-J(z1); no square-root approximation."""
    law_checked(law)
    m1, s1 = mean_variance_scale(law, z1)
    m2, s2 = mean_variance_scale(law, z2)
    return radical_difference_sign((m2-m1)/(law["beta"]*law["delta"]), s1, s2)

def maximize_scalar_f32(law, low_word, high_word):
    law_checked(law)
    need(type(low_word) is int and type(high_word) is int
         and 0 <= low_word <= high_word <= MAX_F32_WORD, "NONEMPTY_NONNEGATIVE_FINITE_WORD_INTERVAL")
    counts = {"derivative_sign_calls": 0, "bisection_comparisons": 0,
              "objective_difference_calls": 0, "F32_decodes": 0}
    def decode(word):
        counts["F32_decodes"] += 1
        return nonnegative_f32_value(word)
    def slope(word):
        counts["derivative_sign_calls"] += 1
        return derivative_sign_checked(law, decode(word))
    candidate_words = None
    bracket = None
    tie = False
    if law["v1"] == 0:
        need(law["c"] == 0, "ZERO_VARIANCE_FORCES_ZERO_COVARIANCE")
        chosen = high_word if law["m1"] > 0 else low_word
        candidate_words = (chosen,)
        tie = law["m1"] == 0 and low_word != high_word
        reason = "LINEAR_OBJECTIVE_ENDPOINT_OR_LOW_WORD_TIE"
    elif low_word == high_word:
        chosen = low_word
        candidate_words = (chosen,)
        reason = "SINGLETON_INTERVAL"
    elif slope(low_word) <= 0:
        chosen = low_word
        candidate_words = (chosen,)
        reason = "NONINCREASING_FROM_LEFT_ENDPOINT"
    elif slope(high_word) >= 0:
        chosen = high_word
        candidate_words = (chosen,)
        reason = "NONDECREASING_THROUGH_RIGHT_ENDPOINT"
    else:
        left, right = low_word + 1, high_word
        while left < right:
            midpoint = (left + right)//2
            counts["bisection_comparisons"] += 1
            if slope(midpoint) <= 0:
                right = midpoint
            else:
                left = midpoint + 1
        need(counts["bisection_comparisons"] <= 31, "FINITE_WORD_BISECTION_BOUND")
        bracket = left
        candidate_words = (left-1, left)
        first, second = (decode(word) for word in candidate_words)
        counts["objective_difference_calls"] += 1
        comparison = objective_difference_sign(law, first, second)
        chosen = candidate_words[1] if comparison > 0 else candidate_words[0]
        tie = comparison == 0
        reason = "FIRST_NONPOSITIVE_DERIVATIVE_NEIGHBORS"
    value = decode(chosen)
    mean, scale = mean_variance_scale(law, value)
    return {"schema": "hepta.scalar-affine-ndu.f32-result.v1",
            "status": "EXACT_SCALAR_WORD_OPTIMUM_CONDITIONAL_ON_CALLER_LAW",
            "word": chosen, "value": value, "candidate_words": candidate_words,
            "first_nonpositive_derivative_word": bracket, "objective_tie": tie,
            "tie_rule": "LOWEST_WORD", "reason": reason, "counts": counts,
            "exact_objective": {"mean": mean, "scale": scale,
                                "beta": law["beta"], "delta": law["delta"]},
            "complete_payoff_law_authenticated": False,
            "protected_word_interval_authenticated": False,
            "whole_network_optimality_claimed": False,
            "weight_bytes_written": 0, "model_calls": 0, "gradient_calls": 0}
