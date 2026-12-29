"""Known-feature readout inversion with an explicit numerical fit contract.

This solves a linear observable subproblem. It neither identifies an unknown
backbone nor establishes quality away from the supplied observations.
"""
from dataclasses import dataclass
import math
import numpy as np


class ObservationMismatchError(ValueError):
    """The selected edit subspace cannot fit observations to tolerance."""


@dataclass(frozen=True)
class ReadoutInverse:
    field: np.ndarray
    diagnostics: dict


def _matrix(value, name):
    if np.iscomplexobj(value):
        raise ValueError(name + " must be real")
    array = np.asarray(value, dtype=np.float64)
    if array.ndim != 2 or min(array.shape) < 1 or not np.isfinite(array).all():
        raise ValueError(name + " must be a nonempty finite matrix")
    return array


def _nonnegative(value, name):
    if isinstance(value, (bool, np.bool_)):
        raise ValueError(name + " must be a real tolerance")
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError) as error:
        raise ValueError(name + " must be a finite nonnegative scalar") from error
    if not math.isfinite(result) or result < 0:
        raise ValueError(name + " must be a finite nonnegative scalar")
    return result


def solve_observable_readout(hidden, log_probabilities, *, prior=None,
                             rcond=None, require_consistent=True,
                             atol=1e-8, rtol=1e-8,
                             normalization_tolerance=1e-10):
    """Return the minimum-change least-squares readout in a retained subspace.

    hidden is [observations, features], log_probabilities is a complete,
    normalized finite [observations, outcomes] matrix. A bias can be included
    by appending a constant feature. prior, if supplied, is [outcomes, features].

    The update has zero output-row mean and no discarded-feature component.
    If every nonzero singular direction is retained and the equations are
    consistent, this is the unique closest exact readout to prior in Frobenius
    norm. Otherwise it is the minimum-norm least-squares update restricted to
    the retained subspace.

    require_consistent rejects a residual outside atol + rtol * abs(centered
    log probability). False explicitly permits a projected fit and returns
    its measured residual. Numerical fit does not imply population quality,
    uniqueness of the original weights, or a solved nonlinear FBSDE.
    """
    h = _matrix(hidden, "hidden")
    lp = _matrix(log_probabilities, "log_probabilities")
    if h.shape[0] != lp.shape[0] or lp.shape[1] < 2:
        raise ValueError("observation rows must match and at least two outcomes are required")
    if type(require_consistent) is not bool:
        raise ValueError("require_consistent must be boolean")
    atol = _nonnegative(atol, "atol")
    rtol = _nonnegative(rtol, "rtol")
    normalization_tolerance = _nonnegative(
        normalization_tolerance, "normalization_tolerance")
    cutoff_ratio = (max(h.shape) * np.finfo(np.float64).eps if rcond is None
                    else _nonnegative(rcond, "rcond"))
    if cutoff_ratio >= 1:
        raise ValueError("rcond must be below one")
    base = (np.zeros((lp.shape[1], h.shape[1]), dtype=np.float64) if prior is None
            else _matrix(prior, "prior").copy())
    if base.shape != (lp.shape[1], h.shape[1]):
        raise ValueError("prior must have shape [outcomes, features]")
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise", under="ignore"):
            maximum = lp.max(axis=1, keepdims=True)
            log_normalizer = maximum + np.log(np.exp(lp - maximum).sum(axis=1, keepdims=True))
            normalization_error = float(np.abs(log_normalizer).max())
            if normalization_error > normalization_tolerance:
                raise ValueError("log_probabilities are not normalized")
            centered = lp - lp.mean(axis=1, keepdims=True)
            base_centered = base - base.mean(axis=0, keepdims=True)
            residual_before = (centered if prior is None
                               else centered - h @ base_centered.T)
            u, singular, vh = np.linalg.svd(h, full_matrices=False)
            if not all(np.isfinite(value).all() for value in (u, singular, vh)):
                raise ValueError("singular factorization is not finite")
            absolute_cutoff = float(singular[0]) * cutoff_ratio
            rank = int(np.count_nonzero(singular > absolute_cutoff))
            if rank:
                update = ((residual_before.T @ u[:, :rank]) / singular[:rank]) @ vh[:rank]
                update = update - update.mean(axis=0, keepdims=True)
            else:
                update = np.zeros_like(base)
            field = base + update
            prediction = h @ (field - field.mean(axis=0, keepdims=True)).T
            residual = centered - prediction
            max_residual = float(np.abs(residual).max())
            consistent = bool(np.all(np.abs(residual) <= atol + rtol * np.abs(centered)))
            diagnostics = {
                "observations": h.shape[0], "features": h.shape[1], "outcomes": lp.shape[1],
                "numerical_rank": rank, "relative_cutoff": cutoff_ratio,
                "absolute_cutoff": absolute_cutoff,
                "smallest_retained_singular_value": float(singular[rank - 1]) if rank else None,
                "retained_condition_number": float(singular[0] / singular[rank - 1]) if rank else None,
                "retained_inverse_noise_gain": float(1 / singular[rank - 1]) if rank else None,
                "retained_observable_parameter_dimensions": (lp.shape[1] - 1) * rank,
                "remaining_parameter_dimensions": lp.shape[1] * h.shape[1] - (lp.shape[1] - 1) * rank,
                "normalization_max_abs_error": normalization_error,
                "centered_log_probability_max_abs_residual": max_residual,
                "centered_log_probability_frobenius_residual": float(np.linalg.norm(residual)),
                "update_frobenius_norm": float(np.linalg.norm(update)),
                "consistent_at_tolerance": consistent,
                "atol": atol, "rtol": rtol, "prior_supplied": prior is not None,
                "coordinate_scope": "the supplied hidden feature coordinates",
                "population_quality_evaluated": False,
                "original_weight_uniqueness_claimed": False,
            }
    except FloatingPointError as error:
        raise ValueError("numerical scale exceeds the float64 solver profile") from error
    if not np.isfinite(field).all():
        raise ValueError("recovered field is not finite")
    if any(isinstance(value, float) and not math.isfinite(value)
           for value in diagnostics.values()):
        raise ValueError("diagnostic scale exceeds the float64 solver profile")
    if require_consistent and not consistent:
        raise ObservationMismatchError(
            "centered observation residual exceeds tolerance: max_abs=" + repr(max_residual))
    return ReadoutInverse(field=field, diagnostics=diagnostics)
