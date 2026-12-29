"""Exact scalar predicates only: no model, data, I/O, optimizer or adoption.
Source-only; no new execution or test result. Authentication of input records
and validity of supplied enclosures are external duties, not proved here.
"""
from fractions import Fraction as Q
import re

WORD = re.compile(r"[0-9a-f]{16}")
FIELDS = ("weight_minus", "weight_plus", "increment_minus", "increment_plus",
          "rho", "kappa", "a", "lower", "upper")
MAX_BITS = 65536


def bounded(x):
    if type(x) is not Q:
        raise TypeError("Exact Fraction required")
    if max(abs(x.numerator).bit_length(), x.denominator.bit_length()) > MAX_BITS:
        raise ValueError("Exact intermediate bit cap exceeded")
    return x


def pair(x):
    bounded(x)
    return (x.numerator, x.denominator)


def word(s):
    """Finite binary64 bits -> exact rational; no floating arithmetic."""
    if type(s) is not str or WORD.fullmatch(s) is None:
        raise ValueError("Lowercase big-endian binary64 word")
    bits = int(s, 16)
    exponent = (bits >> 52) & 2047
    mantissa = bits & ((1 << 52) - 1)
    if exponent == 2047:
        raise ValueError("Nonfinite word")
    if exponent:
        mantissa |= 1 << 52
        shift = exponent - 1023 - 52
    else:
        shift = -1074
    if bits >> 63:
        mantissa = -mantissa
    return bounded(Q(mantissa << shift) if shift >= 0
                   else Q(mantissa, 1 << (-shift)))


def rational(p):
    if (type(p) is not tuple or len(p) != 2
            or any(type(v) is not int for v in p) or p[1] <= 0
            or max(abs(p[0]).bit_length(), p[1].bit_length()) > MAX_BITS):
        raise ValueError("Bounded exact integer pair")
    return bounded(Q(p[0], p[1]))


def compare_saved_returns(old_word, candidate_word, margin_word):
    old, new, margin = map(word, (old_word, candidate_word, margin_word))
    if margin < 0:
        raise ValueError("Predeclared nonnegative margin")
    difference = bounded(new - old)
    excess = bounded(difference - margin)
    return {
        "input_words": (old_word, candidate_word, margin_word),
        "returned_value_difference": pair(difference),
        "difference_minus_margin": pair(excess),
        "strict_saved_return_improvement": excess > 0,
        "scope": "completed return words, conditional on caller authentication",
        "real_graph_enclosure_generated": False,
        "hard_ce_certified": False,
        "automatic_adoption": False,
    }


def local_c0_box_certificate(words):
    """Whole-box sufficient gate for fixed exact-input real scalar C0."""
    if type(words) is not dict or set(words) != set(FIELDS):
        raise ValueError("Exact nine-field operand mapping")
    v = {name: word(words[name]) for name in FIELDS}
    w0, w1 = v["weight_minus"], v["weight_plus"]
    if w0 <= 0 or w1 <= 0:
        raise ValueError("Both genuine atoms need positive raw mass")
    if min(v["rho"], v["kappa"], v["a"]) < 0:
        raise ValueError("Nonnegative fixed preference coefficients")
    width = bounded(v["upper"] - v["lower"])
    dx = bounded(v["increment_plus"] - v["increment_minus"])
    if width <= 0 or dx == 0:
        raise ValueError("Positive box width and distinct 1D increments")
    total = bounded(w0 + w1)
    q, p = bounded(w0 / total), bounded(w1 / total)
    dx2 = bounded(dx * dx)
    covariance = bounded(bounded(p * q) * dx2)
    penalty = bounded(bounded(2 * v["a"] * width) / dx2)
    margin = bounded(min(p, q) - penalty)
    return {
        "input_words": tuple((name, words[name]) for name in FIELDS),
        "normalized_weights": (pair(q), pair(p)),
        "exact_population_covariance": pair(covariance),
        "full_box_width": pair(width),
        "absolute_penalty_child_slope_upper": pair(penalty),
        "child_numerator_lower": pair(margin),
        "sum_of_child_derivatives_upper": pair(bounded(Q(1) / bounded(1 + v["rho"]))),
        "whole_box_monotonicity_certified": margin > 0,
        "scope": "real scalar suboperator of exact input words only",
        "whole_tree_or_ieee_certificate": False,
        "gate_failure_means": "sufficient certificate not established",
        "automatic_adoption": False,
    }

def compare_valid_enclosures(old_interval, candidate_interval, margin):
    """Conditional scalar lemma; does not construct/authenticate enclosures."""
    def admit(interval):
        if type(interval) is not tuple or len(interval) != 2:
            raise ValueError("Exact two-endpoint interval")
        low, high = map(rational, interval)
        if low > high:
            raise ValueError("Ordered enclosure")
        return low, high
    old_low, old_high = admit(old_interval)
    new_low, new_high = admit(candidate_interval)
    delta = rational(margin)
    if delta < 0:
        raise ValueError("Predeclared nonnegative margin")
    lower = bounded(new_low - old_high)
    return {
        "old_interval": (pair(old_low), pair(old_high)),
        "candidate_interval": (pair(new_low), pair(new_high)),
        "gain_lower": pair(lower),
        "strict_improvement_if_enclosures_valid": lower > delta,
        "enclosure_validity_verified_here": False,
        "automatic_adoption": False,
    }


def hard_ce_constraint_if_enclosed(candidate_ce_lower, baseline_upper):
    """Scalar comparison conditional on valid actual-hard-CE bounds."""
    lower, upper = map(rational, (candidate_ce_lower, baseline_upper))
    return {
        "feasible_if_bounds_are_valid_actual_hard_ce": lower >= upper,
        "margin": pair(bounded(lower - upper)),
        "input_provenance_verified_here": False,
        "fixed_M_diagnostic_is_not_an_accepted_source": True,
        "automatic_adoption": False,
    }
