"""Two-way retrieval. Correct ties by their expectation, never by file order."""
import math
import numpy as np


def hit(scores, positives, ks=(1, 5, 10)):
    """Per-query probability of at least one true match in the top k.

    positives[i] gives all indices in the gallery relevant to query i.
    Tied candidates are sampled uniformly without replacement.
    """
    if scores.ndim != 2 or not np.isfinite(scores).all():
        raise ValueError("invalid retrieval matrix")
    if len(positives) != len(scores) or max(ks) > scores.shape[1]:
        raise ValueError("invalid positives or gallery size")
    good = np.take_along_axis(scores, positives, axis=1)
    best = good.max(axis=1, keepdims=True)
    ahead = (scores > best).sum(1)
    tied = (scores == best).sum(1)
    correct = (good == best).sum(1)
    miss, rows = np.ones(len(scores)), []
    for j in range(max(ks)):
        # Once all wrong candidates in the tie are exhausted, miss stays at zero.
        f = np.maximum(tied - correct - j, 0) / np.maximum(tied - j, 1)
        miss *= f
        rows.append(1 - miss)
    cdf = np.vstack([np.zeros_like(miss), rows])
    return cdf[np.maximum(np.array(ks)[:, None] - ahead, 0), np.arange(len(scores))].T


def by_image(scores, count=5):
    """Each row is one independent query group, with both retrieval directions."""
    n, total = scores.shape
    if total != n * count:
        raise ValueError("incomplete caption groups")
    i2t = hit(scores, np.arange(total).reshape(n, count))
    t2i = hit(scores.T, np.repeat(np.arange(n), count)[:, None])
    return np.column_stack((i2t, t2i.reshape(n, count, -1).mean(1)))


def chance(n, count=5):
    ks = (1, 5, 10)
    return [1 - math.comb(n * count - count, k) / math.comb(n * count, k) for k in ks] + [k / n for k in ks]


def paired_ci(reference, other, seed=202611):
    """Fixed-gallery mean Recall (six columns), clustered on query image."""
    d = np.mean(np.asarray(reference) - np.asarray(other), axis=(0, 2)) * 100
    rng = np.random.default_rng(seed)
    means = d[rng.integers(len(d), size=(2000, len(d)))].mean(1)
    return np.round([d.mean(), *np.quantile(means, [.025, .975])], 5).tolist()
