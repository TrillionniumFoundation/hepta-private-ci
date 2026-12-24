"""Raw tree policies, conservative switches and a count-only shrinkage rule."""
from dataclasses import dataclass

import numpy as np

from ..compact.fields import N
from ..compact.protocols import priors
from ..directions.local import candidates, fit
from ..directions.pipes import execute
from ..directions.reduce import LIVE, SEEDS as RANDOM_SEEDS, slots
from ..directions.wire import replay
from ..robust.experiment import LAYOUTS, assignments, tree
from ..scaling.optimize import full
from ..selector import check
from .ownership import SEEDS, prepare


RAW = ("full", "axis", "ward", "random", "pool", "peer_pool", "solo", "half_missing")
ARMS = (*RAW, "refit", "off", "off_refit", "smooth", "smooth_refit")


def switches(raw, refit, validation_tasks):
    """Shapes are (rows, layouts, arms) and (rows,). No current labels."""
    v = validation_tasks
    check(len(refit) == len(raw) and v >= 0 and int(v) == v, "switch input")
    alpha = v / (v+1)
    base, shared = raw[:, :, RAW.index("solo")], raw[:, :, RAW.index("axis")]
    local = np.broadcast_to(refit[:, None], base.shape)
    extras = np.stack((local, shared if v >= 2 else base, shared if v >= 2 else local,
                       alpha*shared + (1-alpha)*base, alpha*shared + (1-alpha)*local), axis=2)
    return np.concatenate((raw, extras), axis=2)


def axis(group, p, counts, order):
    table, positions, price = replay(p[order], counts[order], "axis", 0)
    labels = np.empty(N, dtype=int)
    labels[order] = positions
    predictions, half = [], []
    for i, item in enumerate(group.local):
        m, mu = candidates(item, labels[i], table)
        estimate = fit(item, m, mu).prior
        predictions.append(estimate)
        if not group.validation_tasks[i]:
            check(np.array_equal(estimate, item[0]), "raw assistance without validation")
            estimate = (item[0] + np.average(mu, axis=0, weights=m))/2
        half.append(estimate)
    return np.stack(predictions)[:, None, :], price, labels, np.stack(half)


@dataclass(frozen=True)
class Policy:
    group: object
    priors: np.ndarray
    info: dict


def freeze(training, mode, seed):
    group = prepare(training, mode, seed)
    p = np.stack([x[0] for x in group.local])
    counts = np.stack([slots(m) for m in group.models])
    reference = priors(full(group.local))
    canonical = {"pool": tree(group, p, counts, np.arange(N), "pool", 0)}
    pool = canonical["pool"][0]
    costs, outcomes = [], []
    missing = group.validation_tasks == 0
    for k, order in enumerate(assignments(seed)):
        actual, price, groups, half = axis(group, p, counts, order)
        results = {"axis": (actual, price, groups)}
        costs.append(price)
        for method in ("ward", "random"):
            draw = RANDOM_SEEDS[LAYOUTS*SEEDS.index(seed)+k] if method == "random" else 0
            results[method] = tree(group, p, counts, order, method, draw)
            check(results[method][1] == price, "cost mismatch")
        if not k:
            canonical.update(results)
        ward, random = (results[key][0][:, 0] for key in ("ward", "random"))
        for x in (reference, actual[:, 0], ward, random):
            check(np.array_equal(x[missing], p[missing]), "missing-data mismatch")
        outcomes.append(np.stack((reference, actual[:, 0], ward, random,
                                  pool[:, 0], pool[:, 1], p, half)))
    info = dict(seed=seed, coverage=group.coverage, prices=costs, pool_bytes=canonical["pool"][1]["total"])
    if seed == SEEDS[0]:
        for method, draw in LIVE:
            if method not in canonical:
                canonical[method] = tree(group, p, counts, np.arange(N), method, draw)
        expected, budgets, ids = zip(*(canonical[k] for k, _ in LIVE), strict=True)
        info["live"] = execute(group.packets, counts, expected, budgets, ids)
    return Policy(group, np.stack(outcomes), info)
