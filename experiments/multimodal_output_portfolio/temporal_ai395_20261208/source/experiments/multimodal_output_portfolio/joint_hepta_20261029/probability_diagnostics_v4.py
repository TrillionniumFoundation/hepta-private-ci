"""Exact finite-K likelihood bias and unbiased particle-pair calibration.

Binary64 calculations are independent references, not outward-rounded
certificates. Negative unbiased squared-error estimates are retained.
"""

import math

import numpy as np


def likelihood_bound_counterexample(theta, count):
    """A normalized finite model whose every finite-K bound is miscalibrated.

    Z is fair binary. Conditional Y=(-,0,+) probabilities are
    (.25+.6*theta, .5-.4*theta, .25-.2*theta) and their mirror.
    The data law is the theta=1 marginal (.45,.1,.45).
    """
    if (type(theta) not in (int, float) or not math.isfinite(theta) or not 0. <= theta <= 1.
            or type(count) is not int or not 1 <= count <= 1024):
        raise ValueError("Use theta in [0,1] and an explicitly enumerated finite K")
    weights = [math.comb(count, b) / 2 ** count for b in range(count + 1)]
    slopes = [-.2 + .8 * b / count for b in range(count + 1)]
    masses = [.25 + theta * a for a in slopes]
    center = .5 - .4 * theta
    bound = .9 * math.fsum(w * math.log(q) for w, q in zip(weights, masses, strict=True)) + .1 * math.log(center)
    first = .9 * math.fsum(w * a / q for w, a, q in zip(weights, slopes, masses, strict=True)) - .04 / center
    second = -.9 * math.fsum(w * (a / q) ** 2 for w, a, q in zip(weights, slopes, masses, strict=True)) - .016 / center ** 2
    outer = .25 + .2 * theta
    marginal_score = .9 * math.log(outer) + .1 * math.log(center)
    return {"theta": float(theta), "K": count, "expected_bound": bound,
            "bound_first_derivative": first, "bound_second_derivative": second,
            "true_marginal_expected_log_score": marginal_score,
            "data_law": [.45, .1, .45], "model_marginal": [outer, center, outer],
            "jensen_gap": marginal_score - bound,
            "squared_calibration_error": 2 * (outer - .45) ** 2 + (center - .1) ** 2}


def finite_k_maximizer(count):
    left, right = 0., 1.
    if (likelihood_bound_counterexample(left, count)["bound_first_derivative"] <= 0.
            or likelihood_bound_counterexample(right, count)["bound_first_derivative"] >= 0.):
        raise ArithmeticError("The proven finite-K derivative bracket was not numerically resolved")
    for _ in range(80):
        middle = (left + right) / 2.
        if middle == left or middle == right:
            break
        if likelihood_bound_counterexample(middle, count)["bound_first_derivative"] > 0.:
            left = middle
        else:
            right = middle
    result = likelihood_bound_counterexample((left + right) / 2., count)
    result.update(root_bracket=[left, right], outward_rounding_certified=False,
                  true_marginal_score_unique_maximizer=1.)
    return result


def particle_pair_calibration(probabilities, reference):
    """Unbiased squared distance of the model's marginal class law to q.

    Each row is a normalized conditional class distribution from an independent
    latent particle, conditional on the same input. q is fixed independent of
    those particles. A one-hot observed label also gives an unbiased Brier-loss
    estimate, whose data expectation is a strictly proper categorical score.
    """
    probabilities = np.asarray(probabilities, dtype=np.float64)
    reference = np.asarray(reference, dtype=np.float64)
    if (probabilities.ndim != 2 or len(probabilities) < 2 or probabilities.shape[1] < 2
            or reference.shape != probabilities.shape[1:] or not np.isfinite(probabilities).all()
            or not np.isfinite(reference).all() or np.any(probabilities < 0.) or np.any(reference < 0.)
            or not np.allclose(probabilities.sum(1), 1., atol=1e-12, rtol=0.)
            or not math.isclose(float(reference.sum()), 1., abs_tol=1e-12, rel_tol=0.)):
        raise ValueError("Supply complete normalized class laws; no truncation or renormalization")
    average = probabilities.mean(0)
    plug_in = float(np.square(average - reference).sum())
    correction = float(np.square(probabilities - average).sum() / (len(probabilities) * (len(probabilities) - 1)))
    return {"mean_probability": average.tolist(), "plug_in_squared_error": plug_in,
            "estimated_MC_upward_bias": correction, "unbiased_pair_squared_error": plug_in - correction,
            "negative_estimates_clipped": False, "finite_PRNG_independence_certified": False}
