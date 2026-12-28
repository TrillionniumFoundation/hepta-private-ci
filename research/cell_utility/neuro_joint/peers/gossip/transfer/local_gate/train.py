"""No validation-derived state leaves a receiver. Only fit packets use the network."""
from dataclasses import dataclass

import numpy as np

from ..compact.fields import D, N, SLOTS
from ..directions.local import fit
from ..directions.reduce import SEEDS as DRAWS, slots
from ..gates.train import REGIMES, held_terms, leave_one, private_rows
from ..projection.study import forecast
from ..robust.experiment import LAYOUTS, assignments
from ..scarce.ownership import prepare, sample
from ..selector import check
from ..statistics.estimators import tree


SEEDS = tuple(range(2412426, 2412434))
RULES = ("ward", "random")
METHODS = ("refit", "quarter", "half", "three_quarters", "pure",
           "hard", "weighted", "continuous", "shrunk", "reliable", "logistic64")
ARMS = tuple(rule+"_"+key for rule in RULES for key in METHODS)


@dataclass(frozen=True)
class Policy:
    group: object
    priors: np.ndarray
    weights: np.ndarray
    held_change: np.ndarray
    info: dict


def choose(held):
    """Input shape is tasks x 2 x layouts x candidates. Task order is immaterial."""
    v = len(held)
    check(v >= 2 and held.shape[1] == 2 and np.isfinite(held).all() and
          np.all((held[:, 0] >= 0) & (held[:, 0] <= 1+1e-10)) and
          np.all(np.abs(held[:, 1]) <= 1+1e-10), "invalid held terms")
    a, g = held.mean(axis=0)
    u = np.var(held[:, 1], axis=0, ddof=1)/v
    c = np.clip(np.divide(a+g, 2*a, out=np.zeros_like(a), where=a > 1e-14), 0., 1.)
    rho = np.maximum(0., 1-np.divide(u, g**2, out=np.ones_like(g), where=g**2 > 1e-14))
    reliable = .5 + rho*(c-.5)
    fixed = [np.full_like(a, t) for t in (0., .25, .5, .75, 1.)]
    alpha = np.stack((*fixed, (g > 0).astype(float), 1/(1+np.exp(-8*v*g)),
                      c, (c+.5)/2, reliable, 1/(1+np.exp(-64*g))), axis=-1)
    check(((0 <= alpha) & (alpha <= 1)).all(), "gate outside range")
    delta = alpha-.5
    return alpha, a[..., None]*delta**2-g[..., None]*delta


def build(models, seed):
    p = np.stack([m.prior[SLOTS] for m in models])
    counters = np.stack([slots(m) for m in models])
    prices, layouts = {}, []
    for j, order in enumerate(assignments(seed)):
        methods = []
        for name in RULES:
            draw = DRAWS[LAYOUTS*SEEDS.index(seed)+j] if name == "random" else 0
            rows, cost = tree(order, p, counters, name, draw)
            prices.setdefault(name, cost)
            check(prices[name] == cost, "tree price")
            methods.append(rows)
        layouts.append(methods)
    check(prices["ward"] == prices["random"], "random cost")
    return [[tuple(m[i] for m in row) for row in layouts] for i in range(N)], prices


def bank(item, groups):
    return np.stack([[fit(item, *entry).prior for entry in row] for row in groups])


def crossfit(private, groups):
    held = []
    for j, record in enumerate(private.records):
        fold = leave_one(private, j)
        fitted = bank(fold.moments, groups)
        trial = sample(private.validation, [record])
        p = fold.refit.predict(trial.inputs)[0]
        q = forecast(private.model, trial.inputs, fitted.reshape(-1, D))
        a, b = held_terms(p, q.reshape(len(p), LAYOUTS, len(RULES)), trial.y)
        held.append(np.stack((a, 2*b-a)))
    return choose(np.stack(held))


def freeze(training, mode, seed):
    group = prepare(training, mode, seed)
    sources, prices = build(group.models, seed)
    models, weights, held = [None]*N, [None]*N, [None]*N
    for i, private in private_rows(training, group, mode, seed):
        weights[i], held[i] = crossfit(private, sources[i])
        models[i] = bank(group.local[i], sources[i])
    folds = int(group.validation_tasks.sum())
    info = dict(seed=seed, prices=prices, folds=folds, refits=folds+N,
                solves=(folds+N)*LAYOUTS*len(RULES))
    return Policy(group, np.stack(models), np.stack(weights), np.stack(held), info)


def predict(policy, i, inputs):
    p = policy.group.refits[i].predict(inputs)[0]
    raw = forecast(policy.group.models[i], inputs, policy.priors[i].reshape(-1, D))
    d = raw.reshape(len(p), LAYOUTS, len(RULES)) - p[:, None, None]
    result = p[:, None, None, None] + policy.weights[i]*d[..., None]
    check(np.all((result >= -1e-10) & (result <= 1+1e-10)), "out of range")
    return result.reshape(len(p), LAYOUTS, len(ARMS)), d
