"""Two-pass mixtures with an explicit change to the validation information boundary."""
from dataclasses import dataclass

import numpy as np

from ..compact.fields import D, N, SLOTS
from ..directions.local import fit
from ..directions.reduce import SEEDS as DRAWS, slots
from ..gates.train import (REGIMES, decide, held_terms, leave_one, private_rows)
from ..projection.study import forecast
from ..robust.experiment import LAYOUTS, assignments
from ..robust.partitions import DOMAINS, receivers
from ..scarce.ownership import prepare, sample
from ..selector import check
from ..statistics.estimators import tree
from .pipes import audit
from .wire import BINS, candidates, centroids, local, optimal, reduce_gate


SEEDS = tuple(range(2412418, 2412426))
GATES = ("pooled", "global", "position", "size", "length", "random_cluster",
         "exact4", "exact6", "continuous4", "weighted4", "shrink4", "half4",
         "continuous6", "weighted6", "half6")
CANDIDATE = np.array([0, 0, 0, 0, 0, 1, 0, 2, 0, 0, 0, 0, 2, 2, 2])
ARMS = ("refit", "ward4", "random4", "ward6", *GATES)


@dataclass(frozen=True)
class Policy:
    group: object
    bank: np.ndarray
    weights: np.ndarray
    info: dict


def clusters(p, counts, seed, orders):
    prices = {}
    first = []
    layouts = []
    for k, order in enumerate(orders):
        parts = []
        for mode in ("ward", "random"):
            draw = DRAWS[SEEDS.index(seed)*LAYOUTS+k] if mode == "random" else 0
            table, ids, price = centroids(p[order], counts[order], mode, draw)
            prices.setdefault("centroids", price)
            check(prices["centroids"] == price, "centroid price")
            if k == 0 and mode == "ward":
                first = (table, ids)
            labels = np.empty(N, dtype=int)
            labels[order] = ids
            parts.append([candidates(x, labels[i], table) for i, x in enumerate(p)])
        six, cost = tree(order, p, counts, "ward", 0)
        prices.setdefault("old", cost)
        check(prices["old"] == cost, "old price")
        layouts.append([*parts, six])
    return [[tuple(entry[i] for entry in row) for row in layouts] for i in range(N)], first, prices


def bank(item, sources):
    return np.stack([[fit(item, *m).prior for m in row] for row in sources])


def leave_terms(private, sources):
    pieces = []
    actions = 0
    for j, key in enumerate(private.records):
        fold = leave_one(private, j)
        priors = bank(fold.moments, sources)
        panel = sample(private.validation, [key])
        x = panel.inputs
        actions += len(x.raw)
        base = fold.refit.predict(x)[0]
        out = forecast(private.model, x, priors.reshape(-1, D))
        pieces.append(held_terms(base, out.reshape(len(base), LAYOUTS, 3), panel.y))
    terms = np.stack(pieces)
    a, b = terms.mean(axis=0)
    # Average squared disagreement and gain, each task has equal weight.
    return a, 2*b-a, decide(terms)[0], actions


def pooled_values(A, G, bins):
    x = np.bincount(bins, weights=A, minlength=BINS)
    y = np.bincount(bins, weights=G, minlength=BINS)
    return optimal(x, y)[bins]


def roundtrip(order, A, G, bins, prices):
    rows = np.stack([local(bins[i], A[i], G[i]) for i in order])
    q, bill = reduce_gate(rows)
    prices.setdefault("coefficients", bill)
    check(prices["coefficients"] == bill, "inconsistent second-pass cost")
    return q[bins]/255., rows, q


def assignments_by_feature(weak, long, seed, k, order):
    random = np.empty(N, dtype=int)
    random[order] = np.random.default_rng([seed, k, 985]).permutation(np.arange(N) % BINS)
    return (2*weak+long, np.zeros(N, dtype=int), random, weak, long)


def freeze(training, mode, seed, live=True):
    group = prepare(training, mode, seed)
    p = np.stack([m.prior[SLOTS] for m in group.models])
    counts = np.stack([slots(m) for m in group.models])
    orders = assignments(seed)
    sources, first, price = clusters(p, counts, seed, orders)
    A, G = np.zeros((2,N,LAYOUTS,3))
    banks = np.empty((N,LAYOUTS,3,D))
    own = np.empty((N,LAYOUTS,3,3))
    actions = np.zeros(N, dtype=np.int64)
    for i, private in private_rows(training, group, mode, seed):
        A[i], G[i], own[i], actions[i] = leave_terms(private, sources[i])
        banks[i] = bank(group.local[i], sources[i])
    check((actions > 0).all() and group.validation_tasks.sum() > 0, "validation inventory")
    weak = (2*group.fit_trials < group.validation_tasks).astype(int)
    long = (actions >= 16*group.validation_tasks).astype(int)
    pair = 2*weak + long
    proxy = {d: np.bincount(pair[receivers(j)], minlength=4).tolist()
             for j,d in enumerate(DOMAINS)}
    info = dict(seed=seed, prices=price, buckets=proxy, validation_actions=int(actions.sum()),
                folds=int(group.validation_tasks.sum()))
    weights = []
    for k, order in enumerate(orders):
        bins = assignments_by_feature(weak, long, seed, k, order)
        parts = []
        for j, chosen in enumerate((*bins, pair)):
            idx = int(j == 5)
            values, rows, q = roundtrip(order, A[:, k, idx], G[:, k, idx], chosen, price)
            if seed == SEEDS[0] and live and k == j == 0:
                check(np.array_equal(order, np.arange(N)), "canonical layout")
                info["live"] = audit(p, counts, *first, rows, q, price["centroids"], price["coefficients"])
            parts.append(values)
        for idx in (0, 2):
            parts.append(pooled_values(A[:, k, idx], G[:, k, idx], pair))
        continuous, weighted = own[:, k, :, 2], own[:, k, :, 1]
        half = np.full(N, .5)
        parts.extend((continuous[:, 0], weighted[:, 0], (continuous[:, 0]+half)/2, half,
                      continuous[:, 2], weighted[:, 2], half))
        check(len(parts) == len(GATES), "arm definitions")
        weights.append(np.stack(parts, axis=1))
    price["combined"] = price["centroids"]["total"] + price["coefficients"]["total"]
    alpha = np.stack(weights, axis=1)
    check(np.all((alpha >= 0) & (alpha <= 1)), "mixture weights")
    return Policy(group, banks, alpha, info)


def predict(policy, i, inputs):
    base = policy.group.refits[i].predict(inputs)[0]
    raw = forecast(policy.group.models[i], inputs, policy.bank[i].reshape(-1, D))
    out = raw.reshape(len(base), LAYOUTS, 3)
    anchor = np.broadcast_to(base[:, None, None], (len(base), LAYOUTS, 1))
    mixed = anchor + policy.weights[i]*(out[:, :, CANDIDATE]-anchor)
    result = np.concatenate((anchor, out, mixed), axis=2)
    check(result.shape == (len(base), LAYOUTS, len(ARMS)) and
          np.all((result >= -1e-10) & (result <= 1+1e-10)), "invalid forecast")
    return result
