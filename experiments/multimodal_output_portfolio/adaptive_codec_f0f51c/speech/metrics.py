"""Finite-sample diagnostics. The sampling cluster is a speaker, not a seed."""

import math
from itertools import combinations_with_replacement, product

import numpy as np
from regression import net


def ce(m):
    return -np.log(m) / 4


def routes_to_rewards(q, routes):
    actions = np.atleast_2d(routes)
    if (
        actions.ndim != 2
        or not np.issubdtype(actions.dtype, np.integer)
        or len(actions) == 0
        or actions.shape[1] != len(q)
        or actions.min() < 0
        or actions.max() > 4
    ):
        raise ValueError("invalid actions")
    mask = actions.clip(max=3)
    r = net(q)[np.arange(len(q)), mask]
    return r, mask


def summarize(q, routes, people):
    reward, mask = routes_to_rewards(q, routes)
    n = len(q)
    if n != 120 * people:
        raise ValueError("unbalanced speakers")
    quality = q[np.arange(n), mask]
    m = np.exp(-4 * reward)
    clusters = m.reshape(len(reward), 2, people, 60).mean((0, 1, 3))
    stats = {
        "ce": float(ce(m.mean())),
        "ce_by_fit": ce(m.mean(1)).tolist(),
        "mean": float(reward.mean()),
        "ce_by_disclosure": ce(m.reshape(len(reward), 2, -1).mean((0, 2))).tolist(),
        "gross_mean": float((reward + mask / 64).mean()),
        "mean_cost": float(mask.mean() / 64),
        "quality": quality.mean((0, 1)).tolist(),
        "route_counts": np.bincount(np.ravel(routes), minlength=5).tolist(),
        "tasks": int(reward.size),
    }
    return stats, clusters


def signs(delta):
    """One-sided exact sign enumeration, conditional on exchangeable signs."""
    observed = math.fsum(delta)
    larger = sum(
        math.fsum(x * y for x, y in zip(delta, sign, strict=True)) >= observed
        for sign in product((-1, 1), repeat=len(delta))
    )
    return float(larger / 2 ** len(delta))


def bootstrap_table(n):
    """All n^n bootstrap samples grouped by multiplicity; no Monte Carlo."""
    if not 2 <= n <= 8:
        raise ValueError("cluster count")
    counts = np.array(
        [
            np.bincount(v, minlength=n)
            for v in combinations_with_replacement(range(n), n)
        ]
    )
    weights = np.array(
        [
            math.factorial(n) // math.prod(math.factorial(int(x)) for x in row)
            for row in counts
        ],
        dtype=np.int64,
    )
    if int(weights.sum()) != n**n:
        raise ValueError("wrong bootstrap weights")
    return counts, weights


def comparisons(groups, primary, others):
    if primary in others or not others or len(others) != len(set(others)):
        raise ValueError("invalid comparison family")
    selected = groups[primary]
    n = len(selected)
    counts, weights = bootstrap_table(n)
    table = {}
    for name in others:
        other = groups[name]
        difference = other - selected
        if not np.isfinite(difference).all() or min(selected) <= 0 or min(other) <= 0:
            raise ValueError("invalid risk moments")
        # Normalizing by n cancels when taking differences of log CE.
        values = ce(counts @ selected) - ce(counts @ other)
        idx = np.argsort(values)
        cuts = np.searchsorted(np.cumsum(weights[idx]), np.array([0.025, 0.975]) * n**n)
        table[name] = {
            "delta_ce": float(ce(selected.mean()) - ce(other.mean())),
            "wins": int((difference > 0).sum()),
            "losses": int((difference < 0).sum()),
            "ties": int((difference == 0).sum()),
            "bootstrap_95": values[idx[cuts]].tolist(),
            "p_sign": signs(difference),
        }
    ordered = sorted(others, key=lambda name: table[name]["p_sign"])
    previous = 0
    for i, name in enumerate(ordered):
        here = (len(ordered) - i) * table[name]["p_sign"]
        previous = min(1, max(previous, here))
        table[name]["p_holm"] = previous
    return table
