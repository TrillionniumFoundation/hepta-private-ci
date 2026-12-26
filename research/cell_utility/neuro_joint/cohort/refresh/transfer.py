"""Exchangeable within-service endpoints. No score labels in the numerical fitting path."""
from itertools import permutations

import numpy as np
from scipy.stats import rankdata

from ..links import coefficients
from ..samples import SEED, SOURCES, check

ARMS = ("frozen_joint", "frozen_profile", "current_joint", "current_profile",
        "random", "identity", "all", "local")


def by_service(providers):
    roster = np.array([np.flatnonzero(providers == i) for i in range(SOURCES)])
    check(roster.shape == (SOURCES, 4), "four providers per service")
    return roster


def rank_agreement(a, b):
    def ranks(x):
        v = rankdata(x, method="average", axis=-1)
        v -= v.mean(axis=-1, keepdims=True)
        scale = np.linalg.norm(v, axis=-1, keepdims=True)
        check((scale > 0).all(), "flat ranking")
        return v / scale
    return (ranks(a)*ranks(b)).sum(axis=-1)


def stability(scores, graph, providers):
    """Use service labels only here, outside selection."""
    a, b = graph[:, 0], graph[:, 1]
    shared = (a[..., :, None] == b[..., None, :]).any(axis=-1).mean(axis=-1)
    x, y = providers[a], providers[b]
    categories = np.maximum((x == y).mean(axis=-1), (x == y[..., ::-1]).mean(axis=-1))
    check((categories >= shared).all(), "group matching")
    grouped = scores[..., by_service(providers)].mean(axis=-1)
    rows = dict(address=shared, same_service_replacement=categories-shared,
                changed_service=1-categories, retained_service=categories,
                endpoint_rho=rank_agreement(scores[:, 0], scores[:, 1]),
                service_rho=rank_agreement(grouped[:, 0], grouped[:, 1]))
    return {k: dict(mean=float(v.mean()), min_source=float(v.mean(axis=0).min()),
                    max_source=float(v.mean(axis=0).max())) for k, v in rows.items()}


def substitute(own, materials, edges, providers):
    """All distinct within-class two-provider fits, never fitting a repeated endpoint."""
    catalog = by_service(providers)
    labels = providers[edges]
    alternatives = np.zeros((4, 4, len(edges), 321))
    for i in range(4):
        for j in range(4):
            pair = np.column_stack([catalog[labels[:, 0], i], catalog[labels[:, 1], j]])
            same = labels[:, 0] == labels[:, 1]
            need = ~same | (i < j)
            if need.any():
                # The local label vector remains unchanged across substitutes.
                partial = type(own)(own.gram[need], own.rhs[need], own.profile[need])
                alternatives[i, j, need] = coefficients(partial, materials, len(providers), pair[need])
            if j < i:
                alternatives[i, j, same] = alternatives[j, i, same]
    return alternatives


def slots(edges, providers):
    where = np.empty_like(providers)
    where[by_service(providers)] = np.arange(4)
    return where[edges]


def observed(table, edges, providers):
    loc = slots(edges, providers)
    r, s = np.indices(loc.shape[:2])
    return table[r, loc[..., 0], loc[..., 1], s]


def reassign(table, edges, providers, draws=9999):
    """A common within-service permutation per round preserves shared senders."""
    reps, _, _, receivers = table.shape
    labels = providers[edges]
    old = slots(edges, providers)
    same = labels[..., 0] == labels[..., 1]
    check(((~same) | (old[..., 0] != old[..., 1])).all(), "duplicate address")
    valid = ~same[:, None, None, :] | ~np.eye(4, dtype=bool)[None, :, :, None]
    expected = (table * valid).sum(axis=(1, 2)) / valid.sum(axis=(1, 2))
    actual = observed(table, edges, providers)
    candidates = np.array(list(permutations(range(4))), np.int8)
    rng = np.random.default_rng([SEED, 80])
    null = np.empty(draws)
    r, s = np.indices((reps, receivers))
    for j in range(0, draws, 128):
        h = min(128, draws-j)
        idx = rng.integers(0, 24, size=(h, reps, SOURCES))
        trial = np.arange(h)[:, None, None]
        def slot(side):
            code = idx[trial, r, labels[..., side]]
            return candidates[code, old[..., side]]
        null[j:j+h] = table[r, slot(0), slot(1), s].mean(axis=(1, 2))
    value = float(actual.mean())
    gain = float(expected.mean()) - value
    # Count numerical ties conservatively.
    p = (1 + int((null <= value + 1e-14).sum())) / (draws+1)
    return dict(observed=value, expected=float(expected.mean()), gain=gain,
                alternatives=int(np.where(same, 6, 16).sum()), same_pairs=int(same.sum()),
                draws=draws, p=p, mc_mean=float(null.mean()), mc_sd=float(null.std(ddof=1)),
                null_95=np.quantile(null, [.025, .975]).tolist(),
                improved_sources=int(((expected-actual).mean(axis=0) > 0).sum()),
                passed=bool(p <= .05 and gain >= .001))


def contrast(candidate, other, counts):
    """Average both orientations within each source before paired resampling."""
    values = other - candidate
    per_source = values.mean(axis=(0, 1))
    mean = float(per_source.mean())
    forward, reverse = values.mean(axis=(0, 2)).tolist()
    interval = np.quantile(counts @ per_source / SOURCES, [.025, .975]).tolist()
    wins = int((per_source > 0).sum())
    return dict(gain=mean, by_source=per_source.tolist(), forward=forward, reverse=reverse,
                wins=wins, worst=float(per_source.min()), interval_95=interval,
                passed=mean >= .001 and wins >= 14 and min(forward, reverse, interval[0]) > 0)
