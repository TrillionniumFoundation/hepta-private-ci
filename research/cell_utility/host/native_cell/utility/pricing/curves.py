"""Exact score breakpoints. At equality use the non-preparation action."""
import numpy as np

from prefix import DOMAINS, Q
from stream_owner import require
from .latency import PATHS
from .models import BASE, FULL, MODELS, TARGETS

PRICE = .01


def pack(rows):
    values = np.asarray([[r[2][k] for k in MODELS] for r in rows], dtype=np.int64)
    labels = np.asarray([r[3] for r in rows], dtype=np.int64)
    require(len(rows) and values.min() >= 0 and values.max() <= Q, "bounded forecasts")
    return values, labels


def knots(values, models):
    return np.unique(np.r_[0, values[:, [MODELS.index(k) for k in models]].ravel(), Q])


def rates(grid, scores, y, w):
    idx = np.searchsorted(grid, scores)
    require((grid[idx] == scores).all(), "incomplete grid")
    wrong_positive = np.bincount(idx, (1-y)*w, minlength=len(grid))
    wrong_negative = np.bincount(idx, y*w, minlength=len(grid))
    fp = np.r_[np.cumsum(wrong_positive[::-1])[::-1][1:], 0.]
    return np.stack([fp, np.cumsum(wrong_negative)], axis=1)


def limits(grid, pair):
    # Column 0 is the attainable value at the left endpoint. Column 1 is the upper-end left limit.
    x = np.stack([grid[:-1], grid[1:]], axis=1)/Q
    return pair[:-1, 0:1]*x+pair[:-1, 1:2]*(1-x)


def integrate(grid, edge):
    return float(np.diff(grid/Q)@edge.mean(axis=1))


def positive(grid, edge):
    # Total width of strict improvement. Endpoint-only differences have zero Lebesgue measure.
    left, right = np.where(abs(edge) < 1e-14, 0., edge).T
    fraction = ((left > 0) & (right > 0)).astype(float)
    crossing = (left > 0) != (right > 0)
    fraction[crossing] = (np.maximum(left, right)/np.where(crossing, abs(right-left), 1.))[crossing]
    return float(np.diff(grid/Q)@fraction)


def extremes(grid, gain, charge):
    vals = np.r_[(gain-charge).ravel(), -charge]
    def describe(i):
        return dict(value=float(vals[i]), q24=int(grid[(i+1)//2]), left_limit=bool(i % 2))
    return dict(worst=describe(int(vals.argmin())), best=describe(int(vals.argmax())),
                positive_width=positive(grid, gain-charge))


def contrast(grid, values, y, w, alt=FULL):
    left = rates(grid, values[:, MODELS.index(BASE)], y, w)
    right = rates(grid, values[:, MODELS.index(alt)], y, w)
    return limits(grid, left-right)


def costs(lock):
    return {k:lock["latency"]["median_ns"][k]/1e9 for k in PATHS}


def panel(rows, weights, seconds):
    if not rows:
        return None
    values, y = pack(rows)
    w = np.asarray(weights, float)
    require(abs(w.sum()-1) < 1e-12, "mass")
    brier, table, comparisons = {}, {}, {}
    for j, model in enumerate(MODELS):
        brier[model] = float(w@(values[:, j]/Q-y)**2)
        grid = knots(values, [model])
        pair = rates(grid, values[:, j], y, w)
        table[model] = [[int(q), float(fp), float(fn)] for q, (fp, fn) in zip(grid, pair, strict=True)]
        require(abs(2*integrate(grid, limits(grid, pair))-brier[model]) < 1e-11, "integral identity")
    for model in MODELS:
        grid = knots(values, [BASE, model])
        gain = contrast(grid, values, y, w, model)
        if model != BASE:
            comparisons[model] = extremes(grid, gain, 0.)
    grid = knots(values, [BASE, FULL])
    gain = contrast(grid, values, y, w)
    gross = integrate(grid, gain)
    require(abs(gross-(brier[BASE]-brier[FULL])/2) < 1e-11, "integrated savings")
    priced = {}
    for k, duration in seconds.items():
        c = duration*PRICE
        priced[k] = dict(seconds=duration, paid=gross-c, at_one=gross-duration,
                         break_even_per_s=gross/duration if gross >= 0 else None,
                         **extremes(grid, gain, c))
    return dict(decisions=len(rows), calls=int(y.sum()), brier=brier, integrated=gross,
                free=comparisons, joint_cost=priced, segments=table)


def simultaneous(data, grid, observed, charge):
    rng = np.random.default_rng(184307)
    boot = np.zeros((10000, observed.size))
    average = np.zeros_like(observed)
    for d in DOMAINS:
        trials = [data[d][t] for t in TARGETS]
        task_rows = []
        for pair in zip(*trials, strict=True):
            deltas = []
            for task in pair:
                values, y = pack(task)
                deltas.append(contrast(grid, values, y, np.full(len(task), 1/len(task))))
            task_rows.append(np.mean(deltas, axis=0))
        n = len(task_rows)
        weights = rng.multinomial(n, [1/n]*n, size=len(boot))
        boot += weights@np.asarray(task_rows).reshape(n, -1)/(n*len(DOMAINS))
        average += np.mean(task_rows, axis=0)/len(DOMAINS)
    require(np.max(np.abs(average-observed)) < 1e-11, "weight consistency")
    radius = float(np.quantile(np.max(abs(boot-observed.ravel()), axis=1), .95))
    delta = boot.reshape(len(boot), -1, 2).mean(axis=2)@np.diff(grid/Q)
    return dict(paired_95_free=np.quantile(delta, [.025, .975]).tolist(),
                paired_95_net=np.quantile(delta-charge, [.025, .975]).tolist(),
                band_radius=radius, positive_lower_width=positive(grid, observed-charge-radius))


def summarize(data, lock):
    by_group, rows, weights, parallel, costs_all = {}, [], [], [], []
    for domain in DOMAINS:
        by_group[domain] = {}
        for target in TARGETS:
            tasks = data[domain][target]
            flat = [r for task in tasks for r in task]
            mass = [1/(len(task)*len(tasks)) for task in tasks for _ in task]
            seconds = costs(lock[domain][target])
            costs_all.append(seconds)
            by_group[domain][target] = panel(flat, mass, seconds)
            rows.extend(flat)
            weights.extend(np.asarray(mass)/(len(DOMAINS)*len(TARGETS)))
            parallel.extend((r, seconds) for r in flat if r[0] in (2,4))
    mean = {k:float(np.mean([s[k] for s in costs_all])) for k in PATHS}
    result = panel(rows, weights, mean)
    values, y = pack(rows)
    grid = knots(values, [BASE, FULL])
    observed = contrast(grid, values, y, np.asarray(weights))
    result["inference"] = simultaneous(data, grid, observed, mean["native"]*PRICE)
    after = None
    if parallel:
        mean = {k:float(np.mean([s[k] for _, s in parallel])) for k in PATHS}
        after = panel([r for r, _ in parallel], np.full(len(parallel), 1/len(parallel)), mean)
    return dict(primary=result, by_group=by_group, after_parallel=after)
