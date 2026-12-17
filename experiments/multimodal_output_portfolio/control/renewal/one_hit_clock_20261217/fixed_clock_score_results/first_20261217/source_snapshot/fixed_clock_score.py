"""Fixed-clock first-hit/survival log density and first-order physical score.

NumPy/F64 reference. Observations are (hit, elapsed) or (survival, terminal_gap);
the mark and observation are fixed sample coordinates. The clock is a fixed
external Python float. This module neither samples nor differentiates a
numerical inverse CDF. Its analytic score belongs to the ideal continuous law.
"""

import math

import numpy as np

from ..initial_gap_20261217.initial_gap_kernel import initial_gap_log_density_score


PARAMETERS = ("initial_gap", "drift", "sigma", "barrier")
STATE_COORDINATES = ("duration", "post_gap", "post_voltage")
SURVIVAL_REFERENCE_BLOB = "607ec103d97a4abb6fa4805a658b5abbfb5fc996"
_NORMAL_MIN = np.finfo(np.float64).tiny


def _f64(value, name):
    array = np.asarray(value)
    if array.dtype != np.dtype(np.float64):
        raise TypeError(name + " must have float64 dtype")
    if not array.size or not np.all(np.isfinite(array)):
        raise ValueError(name + " must be nonempty and finite")
    return array


def fixed_clock_log_density_score(
    hit, observation, initial_gap, drift, sigma, barrier, *, clock
):
    """Broadcast joint log density, score and fixed-observation state Jacobian.

    hit must have bool dtype. observation is s in (0, clock) on a hit and U>0
    on survival. The four physical parameters use the sampler's compact
    profile; clock may be any positive F64 <=2, subject to numerical rejection.
    Output score has shape batch+(4,), state has batch+(3,), and state_jacobian
    has batch+(3,4). No event-probability score is added to these joint densities.
    Arrays must already be detached from any sampling/autograd graph.
    """
    mark = np.asarray(hit)
    if mark.dtype != np.dtype(np.bool_) or not mark.size:
        raise TypeError("hit must be a nonempty bool scalar/array")
    if type(clock) is not float or not math.isfinite(clock) or not 0.0 < clock <= 2.0:
        raise ValueError("clock must be a fixed Python F64 float in (0,2]")
    observation = _f64(observation, "observation")
    physical = tuple(
        _f64(value, name)
        for value, name in zip(
            (initial_gap, drift, sigma, barrier), PARAMETERS, strict=True
        )
    )
    for value, name, low, high in zip(
        physical, PARAMETERS, (1.0 / 16, -1.0, 0.5, 0.25), (2.0, 1.0, 2.0, 2.0),
        strict=True,
    ):
        if np.any((value < low) | (value > high)):
            raise ValueError(name + " outside the admitted sampler profile")
    mark, observed, gap, mu, scale, bound = np.broadcast_arrays(
        mark, observation, *physical
    )
    if np.any(observed <= 0) or np.any(mark & (observed >= clock)):
        raise ValueError("hit requires 0<s<clock; survival requires U>0")

    shape = observed.shape
    log_density = np.empty(shape, dtype=np.float64)
    score = np.zeros(shape + (4,), dtype=np.float64)
    try:
        with np.errstate(over="raise", under="raise", divide="raise", invalid="raise"):
            variance_clock = scale * scale * clock
            if np.any(variance_clock < _NORMAL_MIN):
                raise ArithmeticError("clock variance is zero/subnormal")
            if np.any(mark):
                elapsed, g, m, sig = (
                    value[mark] for value in (observed, gap, mu, scale)
                )
                variance_hit = sig * sig * elapsed
                if np.any(variance_hit < _NORMAL_MIN):
                    raise ArithmeticError("hit variance is zero/subnormal")
                residual = g - m * elapsed
                standardized_square = (residual / np.sqrt(variance_hit)) ** 2
                log_density[mark] = (
                    np.log(g) - np.log(sig) - 0.5 * math.log(2.0 * math.pi)
                    - 1.5 * np.log(elapsed) - 0.5 * standardized_square
                )
                score[mark] = np.stack((
                    1.0 / g - residual / variance_hit,
                    residual / (sig * sig),
                    (standardized_square - 1.0) / sig,
                    np.zeros_like(g),
                ), axis=-1)
            if np.any(~mark):
                u, g, m, sig, b = (
                    value[~mark] for value in (observed, gap, mu, scale, bound)
                )
                reference = initial_gap_log_density_score(
                    np.zeros(u.shape, dtype=np.int64), u, g, m, sig, b, clock
                )
                log_density[~mark] = reference["log_density"]
                score[~mark] = reference["score"][..., :4]
            state = np.stack((
                np.where(mark, observed, clock),
                np.where(mark, bound, observed),
                np.where(mark, 0.0, bound - observed),
            ), axis=-1)
    except FloatingPointError as error:
        raise ArithmeticError("fixed-clock density intermediate outside F64 profile") from error
    if not all(np.all(np.isfinite(value)) for value in (log_density, score, state)):
        raise ArithmeticError("fixed-clock density, score or state is nonfinite")
    if np.any(score[..., 3] != 0.0):
        raise ArithmeticError("fixed-initial-gap barrier law score must be zero")

    jacobian = np.zeros(shape + (3, 4), dtype=np.float64)
    jacobian[..., 1, 3] = mark
    jacobian[..., 2, 3] = ~mark
    return {
        "log_density": log_density,
        "score": score,
        "state": state,
        "state_jacobian": jacobian,
        "parameter_shapes": tuple(value.shape for value in physical),
    }
