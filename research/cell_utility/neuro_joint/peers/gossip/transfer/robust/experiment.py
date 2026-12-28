"""Pair exact same tree positions across the three clustering policies."""
from dataclasses import dataclass

import numpy as np

from ..compact.fields import N
from ..compact.protocols import priors
from ..directions.local import readout
from ..directions.pipes import execute
from ..directions.reduce import LIVE, SEEDS as TREE_SEEDS, slots
from ..directions.wire import replay
from ..scaling.optimize import full
from ..selector import RIDGE, check
from .partitions import SEEDS, TRIALS, owners


ARM = ("full", "ward", "axis", "random", "pool", "peer_pool", "solo", "refit")
EXTRA = ("original12", "quarter_ridge")
LAYOUTS = 4


def assignments(seed):
    return [np.arange(N)] + [
        np.random.default_rng([seed, version, 889]).permutation(N)
        for version in range(1, LAYOUTS)]


def tree(group, p, counters, order, rule, draw):
    table, groups, bill = replay(p[order], counters[order], rule, draw)
    mapped = np.empty(N, dtype=int)
    if rule == "pool":
        mapped[:] = 255
    else:
        mapped[order] = groups
    values = np.stack([readout(item, counters[i], mapped[i], table)
                       for i, item in enumerate(group.local)])
    return values, bill, mapped


@dataclass(frozen=True)
class Policy:
    models: tuple
    refits: tuple
    tasks: np.ndarray
    priors: np.ndarray
    info: dict


def freeze(training, mode, seed, live=False):
    group = owners(training, mode, seed)
    p = np.stack([x[0] for x in group.local])
    reference = priors(full(group.local))
    counts = np.stack([slots(x) for x in group.models])
    canonical = {}
    pool = tree(group, p, counts, np.arange(N), "pool", 0)
    canonical["pool"] = pool
    draws, prices = [], []
    info = dict(seed=seed, coverage=group.coverage, pooled_bytes=pool[1]["total"])
    additional = []
    if mode == "repeat":
        ordinary = priors(full(group.local[:TRIALS]))
        diluted = priors(full(group.local[:TRIALS], ridge=RIDGE/4))
        deviation = float(np.abs(np.tile(diluted, (4, 1)) - reference).max())
        check(deviation < 1e-6, "copy regularization")
        info["copy_ridge_error"] = deviation
        additional = [np.tile(x, (4, 1)) for x in (ordinary, diluted)]
    for j, order in enumerate(assignments(seed)):
        methods = {}
        for key in ("ward", "axis", "random"):
            draw = TREE_SEEDS[LAYOUTS * SEEDS.index(seed) + j] if key == "random" else 0
            result, bill, ids = tree(group, p, counts, order, key, draw)
            methods[key] = result[:, 0]
            if j == 0:
                canonical[key] = result, bill, ids
            if key == "ward":
                prices.append(bill)
            else:
                check(prices[-1] == bill, "unmatched bytes")
        draws.append(np.stack((reference, methods["ward"], methods["axis"], methods["random"],
                               pool[0][:, 0], pool[0][:, 1], p, *additional)))
    info["prices"] = prices
    if live:
        for rule, draw in LIVE:
            if rule not in canonical:
                canonical[rule] = tree(group, p, counts, np.arange(N), rule, draw)
        check(seed == SEEDS[0] and np.array_equal(canonical["axis"][0], canonical["fallback"][0]),
              "live trial indexing")
        expected, costs, grouping = zip(*(canonical[k] for k, _ in LIVE), strict=True)
        info["live"] = execute(group.packets, counts, expected, costs, grouping)
    return Policy(group.models, group.refits, group.tasks, np.stack(draws), info)
