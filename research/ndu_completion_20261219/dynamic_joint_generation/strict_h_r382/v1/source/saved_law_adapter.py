"""SOURCE_ONLY adapter for one exactly normalized saved binary64 law.

This is not the machine risk expression, an ideal softmax law, a new waveform
MSE evaluation, or a full recursive value. All input provenance remains external.
"""
from fractions import Fraction
from math import isqrt
from strict_h import (BETA_WORD, DELTA_WORD, IntervalFailure,
                      binary64_fraction, inverse_interval)


def _bounded(value):
    if type(value) is not Fraction:
        raise IntervalFailure("Fraction required")
    if max(abs(value.numerator).bit_length(),
           value.denominator.bit_length()) > 4096:
        raise IntervalFailure("saved-law rational bit budget exhausted")
    return value


def sqrt_interval(value, bits):
    value = _bounded(value)
    if value < 0 or type(bits) is not int or not 40 <= bits <= 192:
        raise IntervalFailure("sqrt domain or precision")
    scaled_numerator = value.numerator << (2 * bits)
    if scaled_numerator.bit_length() > 8192:
        raise IntervalFailure("sqrt integer budget exhausted")
    integer = isqrt(scaled_numerator // value.denominator)
    exact = integer * integer * value.denominator == scaled_numerator
    scale = 1 << bits
    return (Fraction(integer, scale),
            Fraction(integer if exact else integer + 1, scale))


def normalized_saved_rhs(probability_words, payoff_words, rate_word, bits=104):
    if (type(probability_words) is not tuple or type(payoff_words) is not tuple or
            len(probability_words) != len(payoff_words) or
            not 1 <= len(probability_words) <= 128):
        raise IntervalFailure("one complete aligned law with 1..128 atoms")
    raw = tuple(binary64_fraction(w) for w in probability_words)
    payoffs = tuple(binary64_fraction(w) for w in payoff_words)
    if any(p < 0 for p in raw) or not any(p > 0 for p in raw):
        raise IntervalFailure("nonnegative positive-mass saved law required")
    if any(not -4 <= y <= 0 for y in payoffs):
        raise IntervalFailure("saved payoff outside [-4,0]")
    total = _bounded(sum(raw, Fraction(0)))
    probabilities = tuple(_bounded(p / total) for p in raw)
    mean = _bounded(sum((p * y for p, y in zip(probabilities, payoffs)),
                        Fraction(0)))
    variance = _bounded(sum(
        (p * (y - mean) ** 2 for p, y in zip(probabilities, payoffs)),
        Fraction(0)))
    rate = binary64_fraction(rate_word)
    if rate > 0:
        raise IntervalFailure("nonpositive frozen rate required")
    beta, delta = binary64_fraction(BETA_WORD), binary64_fraction(DELTA_WORD)
    psi = sqrt_interval(_bounded(1 + variance / delta), bits)
    low = _bounded(mean - beta * delta * (psi[1] - 1) + delta * rate)
    high = _bounded(mean - beta * delta * (psi[0] - 1) + delta * rate)
    return {
        "scope": "EXACT_NORMALIZED_SAVED_BINARY64_LAW_AND_RATE",
        "raw_probability_sum": total,
        "probabilities": probabilities,
        "payoffs": payoffs,
        "mean": mean,
        "variance": variance,
        "beta": beta,
        "delta": delta,
        "rate": rate,
        "psi_interval": psi,
        "rhs_interval": (low, high),
        "isqrt_calls": 1,
        "ideal_softmax_law_established": False,
        "machine_risk_equal_established": False,
        "unrounded_waveform_mse_established": False,
        "recursive_continuation_identity_established": False,
    }


def enclose_saved_node(probability_words, payoff_words, rate_word,
                       h_target, output_bits=80):
    law = normalized_saved_rhs(probability_words, payoff_words, rate_word,
                               output_bits + 24)
    inverse = inverse_interval(*law["rhs_interval"], h_target, output_bits)
    return {"law": law, "inverse": inverse}
