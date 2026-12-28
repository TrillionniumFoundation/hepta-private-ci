"""Analytical bounds evaluated in binary64, not directed-rounding certificates.

TV is always on the common discrete path alphabet. Image perturbations are
controlled separately on matched paths. No HIA/backend execution is performed.
"""

import math

import numpy as np


REGISTERED_LOWER = -0.09
REGISTERED_UPPER = 1.0
REGISTERED_ETA = 2.0


def nonnegative(value, name, upper=None):
    value = float(value)
    if not math.isfinite(value) or value < 0 or (upper is not None and value > upper):
        raise ValueError("Invalid " + name)
    return value


def positive(value, name):
    value = nonnegative(value, name)
    if value == 0:
        raise ValueError(name + " must be positive")
    return value


def softmax_oscillation_tv(oscillation):
    """Sharp ideal-softmax TV bound for osc(logits_b - logits_a)."""
    oscillation = nonnegative(oscillation, "logit-difference oscillation")
    value = math.tanh(oscillation / 4.0)
    if oscillation > 0 and value == 0:
        raise FloatingPointError("Positive softmax bound is not representable")
    return value


def bernoulli_logit_tv(epsilon):
    """Sharp ideal-Bernoulli TV bound for an absolute scalar-logit error."""
    return softmax_oscillation_tv(nonnegative(epsilon, "scalar-logit error"))


def softmax_logit_pair(logits_a, logits_b, *, temperature=1.0,
                       arithmetic_tv_a=None, arithmetic_tv_b=None):
    """Report ideal-softmax bound; unknown arithmetic residuals remain unknown.

    Residuals bound TV from each actually sampled normalized PMF to the ideal
    softmax of its corresponding rounded logit vector. Supplying zero is an
    explicit exact-softmax assumption, not a measurement of floating arithmetic.
    """
    a, b = np.asarray(logits_a, np.float64), np.asarray(logits_b, np.float64)
    if a.ndim != 1 or a.shape != b.shape or not a.size or not np.isfinite(a).all() or not np.isfinite(b).all():
        raise ValueError("Expected two finite equal nonempty logit vectors")
    temperature = positive(temperature, "temperature")
    with np.errstate(over="raise", invalid="raise"):
        delta = (b - a) / temperature
        oscillation = float(delta.max() - delta.min())
    ideal = softmax_oscillation_tv(oscillation)
    residuals = [None if v is None else nonnegative(v, "arithmetic TV residual", 1.0)
                 for v in (arithmetic_tv_a, arithmetic_tv_b)]
    actual = None if None in residuals else min(1.0, ideal + sum(residuals))
    return {"effective_logit_oscillation": oscillation, "ideal_softmax_tv_bound": ideal,
            "arithmetic_tv_residuals": residuals, "sampled_pmf_tv_bound": actual,
            "is_outward_rounded_certificate": False}


def conditional_path_tv(step_bounds):
    """One minus the product of matching probabilities, padded with absorbing steps.

    Each bound must cover every jointly reachable equal discrete prefix at that
    depth; averaging sampled-state errors does not meet this precondition.
    """
    bounds = [nonnegative(v, "conditional TV bound", 1.0) for v in step_bounds]
    if any(v == 1.0 for v in bounds):
        return 1.0
    result = -math.expm1(math.fsum(math.log1p(-v) for v in bounds))
    if any(v > 0 for v in bounds) and result == 0:
        raise FloatingPointError("Positive path bound is not representable")
    return result


def hepta_path_tv(initial_token, root_action, text_token, after_text_action,
                  after_image_action, image_then_text_token):
    """Branch-aware four-draw bound for STOP/T/TI/I/IT, including controller draws."""
    first = conditional_path_tv([initial_token, root_action])
    after_t = conditional_path_tv([text_token, after_text_action])
    after_i = conditional_path_tv([after_image_action, image_then_text_token])
    return conditional_path_tv([first, max(after_t, after_i)])


def weighted_quality_error(pixel_linf_error):
    """Sharp squared-error quality bound for common targets and pixels in [0,1]."""
    epsilon = nonnegative(pixel_linf_error, "pixel Linf error", 1.0)
    return epsilon * (2.0 - epsilon)


def entropic_joint_modulus(path_tv, reward_linf_error, eta, reward_span):
    """Sharp abstract-law/reward CE modulus with a shared interval of given span.

    Both rewards must lie in that interval and differ by at most epsilon on
    every common path. Sharpness in this class need not be jointly attainable
    under a particular image decoder, quality function, and cost assignment.
    """
    delta = nonnegative(path_tv, "path TV", 1.0)
    span = nonnegative(reward_span, "reward span")
    epsilon = min(span, nonnegative(reward_linf_error, "reward Linf error"))
    eta = positive(eta, "eta")
    if delta == 0.0 or span == 0.0:
        return epsilon
    if delta == 1.0 or epsilon == span:
        return span
    high, low = eta * span, eta * epsilon
    if not math.isfinite(high):
        raise FloatingPointError("eta times reward span is not representable")
    if high <= 50.0:
        numerator = math.log1p((1.0 - delta) * math.expm1(low) + delta * math.expm1(high))
    else:
        a, b = math.log1p(-delta) + low, math.log(delta) + high
        numerator = max(a, b) + math.log1p(math.exp(-abs(a - b)))
    result = numerator / eta
    if result == 0.0:
        raise FloatingPointError("Positive entropic bound is not representable")
    return min(span, result)


def entropic_tv_modulus(path_tv, eta, reward_span):
    """Existing sharp TV-only modulus, recovered by setting payoff error to zero."""
    return entropic_joint_modulus(path_tv, 0.0, eta, reward_span)


def root_ce_transfer_bound(step_tv_bounds, pixel_linf_error, *,
                           eta=REGISTERED_ETA, lower=REGISTERED_LOWER,
                           upper=REGISTERED_UPPER, quality_arithmetic_error=0.0):
    """Compose supplied complete-coverage bounds using the registered reward range.

    This function does not establish coverage, measure a backend, change a
    registered statistical profile, or grant access to evaluation datasets.
    Costs must be identical for each matched path across the two profiles.
    """
    lower, upper = float(lower), float(upper)
    if not math.isfinite(lower) or not math.isfinite(upper) or upper < lower:
        raise ValueError("Invalid shared reward interval")
    span = upper - lower
    if not math.isfinite(span):
        raise ValueError("Reward span is not representable")
    delta = conditional_path_tv(step_tv_bounds)
    quality_error = weighted_quality_error(pixel_linf_error)
    arithmetic_error = nonnegative(quality_arithmetic_error, "quality arithmetic error")
    epsilon = min(span, quality_error + arithmetic_error)
    only_tv = entropic_tv_modulus(delta, eta, span)
    joint = entropic_joint_modulus(delta, epsilon, eta, span)
    return {"path_tv_bound": delta, "pixel_linf_error": float(pixel_linf_error),
            "quality_error_bound": quality_error, "quality_arithmetic_error": arithmetic_error,
            "reward_linf_error_bound": epsilon, "shared_reward_interval": [lower, upper],
            "reward_span": span, "eta": float(eta), "tv_only_ce_modulus": only_tv,
            "additive_ce_bound": min(span, epsilon + only_tv), "joint_ce_bound": joint,
            "costs_identical_on_matched_paths_required": True,
            "all_reachable_conditional_prefixes_required": True,
            "is_outward_rounded_certificate": False, "hia_backend_measured": False}
