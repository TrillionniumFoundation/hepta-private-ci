"""A single frozen gauge for comparisons. Evaluation can only use fixed cuts."""

import numpy as np


def gap(logits):
    if logits.ndim != 2 or logits.shape[1] != 4 or not np.isfinite(logits).all():
        raise ValueError("four logits")
    x = np.sort(logits, axis=-1)
    return x[:, 3] - x[:, 2]


def root(cut, cue, logits):
    if (
        cue.shape != (len(logits),)
        or cue.dtype.kind not in "ui"
        or not np.isin(cue, [0, 1]).all()
    ):
        raise ValueError("question")
    threshold = np.asarray(cut["threshold"], dtype=float)
    if threshold.shape != (2,) or not np.isfinite(threshold).all():
        raise ValueError("root thresholds")
    return 2 * cue + (gap(logits) >= threshold[cue]).astype(np.int64)


def paid(cut, kind, signal):
    if kind not in (1, 2) or signal.ndim != 1 or not np.isfinite(signal).all():
        raise ValueError("paid signal")
    return (signal >= cut["change"][kind - 1]).astype(np.int64)


def grouped(cut, changes):
    return paid(cut, 1, changes[:, 0]) + 2 * paid(cut, 2, changes[:, 1])
