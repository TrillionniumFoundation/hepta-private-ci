"""Readout sensitivity and internal-mesh bounds for the frozen finite model.

The inequalities concern the declared finite operator. Floating-point bound
evaluation is checked numerically; this module is not interval arithmetic.
"""
import numpy as np


def head_arrays(weights, center, scale):
    arrays = tuple(np.asarray(v) for v in (weights, center, scale))
    w, c, s = arrays
    if any(v.dtype != np.float32 or v.ndim != 1 for v in arrays):
        raise TypeError("serialized one-dimensional FP32 head required")
    if len(w) != len(c) + 1 or c.shape != s.shape or not len(c):
        raise ValueError("head dimensions disagree")
    if any(not np.isfinite(v).all() for v in arrays) or np.any(s <= 0):
        raise ValueError("finite head and positive scale required")
    return tuple(v.astype(np.float64) for v in arrays)


def stable_predict(features, weights, center, scale):
    """Use unchanged FP32 head/state bytes with FP64 arithmetic and FP32 output.

    This is an explicit arithmetic-profile change, with no clipping, refit,
    recalibration, input rounding change or modification of hidden dynamics.
    """
    w, c, s = head_arrays(weights, center, scale)
    f = np.asarray(features)
    if f.dtype != np.float32 or f.ndim != 2 or f.shape[1] != len(c):
        raise TypeError("matching matrix of FP32 raw features required")
    if not np.isfinite(f).all():
        raise ValueError("nonfinite raw features")
    result = ((f.astype(np.float64) - c) / s) @ w[:-1] + w[-1]
    with np.errstate(over="raise", invalid="raise"):
        return result.astype(np.float32)


def real_head(features, weights, center, scale):
    """FP64 evaluation of the real affine map on the serialized constants."""
    w, c, s = head_arrays(weights, center, scale)
    return ((np.asarray(features, dtype=np.float64) - c) / s) @ w[:-1] + w[-1]


def fp32_error_bound(features, weights, center, scale):
    """Standard round-to-nearest bound, including subnormal absolute errors.

    Uses at most 2*d+1 dot/bias rounding operations. Finite intermediates and
    no flush-to-zero are assumed; FMA can only reduce this operation count.
    """
    w, c, s = head_arrays(weights, center, scale)
    f = np.asarray(features, dtype=np.float64)
    if f.ndim != 2 or f.shape[1] != len(c) or not np.isfinite(f).all():
        raise ValueError("finite feature matrix with matching width required")
    u = float(np.finfo(np.float32).eps) / 2
    eta = float(np.nextafter(np.float32(0), np.float32(1))) / 2
    count = 2 * len(c) + 1
    gamma = count * u / (1 - count * u)
    z = (f - c) / s
    normalization = (2 * u / (1 - 2 * u)) * abs(z) + eta * ((1 + u) / s + 1)
    propagation = normalization @ abs(w[:-1])
    dot_size = (abs(z) + normalization) @ abs(w[:-1]) + abs(w[-1])
    return np.nextafter(propagation + gamma * dot_size + count * eta * (1 + u)**count,
                        np.inf)


def paired_output_bound(coarse, fine, weights, center, scale):
    """Separate actual internal feature change from readout arithmetic."""
    w, _, s = head_arrays(weights, center, scale)
    raw_norm = float(np.linalg.norm(w[:-1] / s))
    difference = np.asarray(coarse, dtype=np.float64) - np.asarray(fine, dtype=np.float64)
    state_term = raw_norm * np.linalg.norm(difference, axis=1)
    arithmetic = (fp32_error_bound(coarse, weights, center, scale)
                  + fp32_error_bound(fine, weights, center, scale))
    return state_term, arithmetic


def aggregate_age(state, factor):
    """Project a finer refractory queue to coarser bins by summing mass."""
    value = np.asarray(state, dtype=np.float64)
    if value.ndim != 3 or factor < 1 or int(factor) != factor:
        raise ValueError("state matrix and positive integer refinement required")
    queue = value.shape[-1] - 26
    if queue <= 0 or queue % factor:
        raise ValueError("refinement does not divide the refractory queue")
    ages = value[..., 26:].reshape(*value.shape[:-1], queue // factor, factor).sum(-1)
    return np.concatenate((value[..., :26], ages), axis=-1)


def step_lipschitz(model, recurrent, active_mass_bound=1.):
    """L1 bound for the ideal finite one-step feedback map on admitted states."""
    features = np.asarray(model.features, dtype=np.float64)
    feature_l1 = float(np.abs(features).sum(axis=1).max())
    recurrent_l1 = float(np.abs(np.asarray(recurrent, dtype=np.float64)).sum(axis=0).max())
    if model.arm == "tanh":
        alpha = np.asarray(model.alpha, dtype=np.float64)
        drive_gain = float((alpha * abs(model.gain) / 10).sum())
        return float((1 - .5 * alpha).max()) + drive_gain * recurrent_l1 * feature_l1
    if not np.isfinite(active_mass_bound) or active_mass_bound < 1:
        raise ValueError("a mass upper bound of at least one is required")
    generator_lipschitz = 2 * .004 / (float(model.geo["dx"]) * 1.3)
    return 1 + model.dt * generator_lipschitz * active_mass_bound * recurrent_l1 * feature_l1
