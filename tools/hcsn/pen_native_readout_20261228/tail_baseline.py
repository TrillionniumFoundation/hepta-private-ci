"""Fixed, offline Pen logit comparison. No training, actions or model I/O."""

import numpy as np


def calibrate(logits: np.ndarray) -> np.ndarray:
    """Return fresh float64 scores with a capped drop below the third largest.

    Supply a nonempty batch of ten real scores per row in its original class
    order. The caller fixes the score scale and applies this operation once.
    No label, Cell output or choice of tuning parameters is used.
    """
    if np.ma.isMaskedArray(logits):
        raise ValueError("expected complete scores")
    raw = np.asarray(logits)
    if raw.ndim != 2 or raw.shape[0] == 0 or raw.shape[1] != 10:
        raise ValueError("expected a nonempty (n, 10) matrix")
    if raw.dtype.kind not in "fiu" or raw.itemsize > 8 or not np.isfinite(raw).all():
        raise ValueError("expected finite real scores")
    if raw.dtype.kind in "iu" and (int(raw.min()) < -(2**53) or int(raw.max()) > 2**53):
        raise ValueError("integer score outside the exact float64 range")

    scores = raw.astype(np.float64, copy=False)
    # Ten columns, ascending index 7. Ties at the cutoff all stay unchanged.
    cutoff = np.partition(scores, 7, axis=1)[:, 7:8]
    # For opposite finite extremes the signed gap can overflow. Its clipped
    # value is still exactly 0 or 1. Leave the caller's error mode intact.
    with np.errstate(over="ignore"):
        penalty = np.clip(cutoff - scores, 0.0, 1.0)
    return scores - penalty
