"""Fixed-feature readout updates with a retained feature matrix.

Protects previous observations under an unchanged feature map. This routine
does not evaluate task quality or grant any model activation.
"""
import numpy as np

from .observable_readout import (
    ObservationMismatchError, ReadoutInverse, _matrix, _nonnegative,
)


def retained_readout(retained_hidden, hidden, log_probabilities, *, prior,
                     atol=1e-8, rtol=1e-8, normalization_tolerance=1e-10):
    """Fit new observations in the nullspace of the retained feature rows.

    Tolerances apply elementwise to centered logits on new rows. Retained
    logits and the common-row mean use only the absolute tolerance. The
    numerical rank cutoff is scaled to the input before projection.
    """
    a = _matrix(retained_hidden, "retained_hidden")
    x = _matrix(hidden, "hidden")
    lp = _matrix(log_probabilities, "log_probabilities")
    w = _matrix(prior, "prior")
    atol = _nonnegative(atol, "atol")
    rtol = _nonnegative(rtol, "rtol")
    tol = _nonnegative(normalization_tolerance, "normalization_tolerance")
    n, d = x.shape
    v = lp.shape[1]
    if a.shape[1] != d or lp.shape[0] != n or v < 2 or w.shape != (v, d):
        raise ValueError("inconsistent observations or feature dimensions")
    eps = np.finfo(np.float64).eps
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise", under="ignore"):
            norm = np.logaddexp.reduce(lp, axis=1)
            if not np.isfinite(norm).all() or np.abs(norm).max() > tol:
                raise ValueError("log_probabilities are not normalized")
            # A row basis avoids an explicit square kernel on wide problems.
            _, s, vt = np.linalg.svd(a, full_matrices=False)
            keep = s > max(a.shape) * eps * s[0]
            basis = vt[keep]
            z = x - (x @ basis.T) @ basis
            if len(basis) == d:
                z = np.zeros_like(x)
            u, singular, rt = np.linalg.svd(z, full_matrices=False)
            cutoff = 8 * max(d, n, len(a)) * eps * np.linalg.norm(x, ord="fro")
            if not all(np.isfinite(m).all() for m in (s, vt, u, singular, rt, cutoff)):
                raise ValueError("non-finite factorization")
            rank = int(np.count_nonzero(singular > cutoff))
            centered = lp - lp.mean(1, keepdims=True)
            residual = centered - x @ (w - w.mean(0)).T
            change = np.zeros_like(w)
            if rank:
                change = (residual.T @ u[:, :rank] / singular[:rank]) @ rt[:rank]
                change -= (change @ basis.T) @ basis
                change -= change.mean(0)
            field = w + change
            # Recheck the returned array, including rounding from adding the
            # change to the prior. Block the retained logit comparison.
            drift = 0.0
            for offset in range(0, len(a), 32):
                block = a[offset:offset + 32]
                delta = block @ field.T - block @ w.T
                drift = max(drift, float(np.abs(delta).max()))
            gauge = float(np.abs(field.mean(0) - w.mean(0)).max())
            error = np.abs(centered - x @ (field - field.mean(0)).T)
            limit = atol + rtol * np.abs(centered)
            if not all(np.isfinite(m).all() for m in (field, drift, gauge, error, limit)):
                raise ValueError("non-finite result")
            if drift > atol or gauge > atol or not np.all(error <= limit):
                raise ObservationMismatchError("retained or new fit exceeds tolerance")
    except FloatingPointError as exc:
        raise ValueError("numerical scale exceeds the float64 profile") from exc
    return ReadoutInverse(field, {
        "retained_rank": len(basis),
        "projected_rank": rank,
        "projection_cutoff": float(cutoff),
        "retained_logit_drift": drift,
        "common_row_drift": gauge,
        "new_centered_residual": float(error.max()),
        "observations": n,
        "retained_observations": len(a),
        "features": d,
        "outcomes": v,
        "population_quality_evaluated": False,
    })
