"""Only local fit and validation panels enter the gate. Peer summaries are fixed."""
from dataclasses import dataclass

import numpy as np

from ..compact.fields import N, SLOTS, narrow
from ..compact.protocols import priors
from ..directions.local import fit as grouped
from ..directions.reduce import SEEDS as DRAWS, slots
from ..policy import fit
from ..projection.study import forecast
from ..robust.experiment import LAYOUTS, assignments
from ..robust.partitions import receivers
from ..scarce.ownership import allocation, prepare, private_packet, sample
from ..scaling.optimize import full
from ..selector import check, decode
from ..statistics.estimators import summaries, tree
from ..statistics.wire import replay


SEEDS = tuple(range(2412410, 2412418))
REGIMES = ("balanced", "fit_skew")
OPTIONS = ("ward", "random", "mixed", "local")
GATES = ("hard", "weighted", "continuous")
GATED = tuple(k+"_"+gate for k in OPTIONS for gate in GATES)
ARMS = ("solo", "refit", "full", "half", *OPTIONS, *GATED)


@dataclass(frozen=True)
class Sources:
    summary: np.ndarray
    trees: tuple


@dataclass(frozen=True)
class Private:
    model: object
    fit_panel: object
    validation: tuple
    records: tuple


@dataclass(frozen=True)
class Fold:
    refit: object
    moments: tuple
    tasks: int


@dataclass(frozen=True)
class Policy:
    group: object
    full: np.ndarray
    bank: np.ndarray
    weights: np.ndarray
    cv_delta: np.ndarray
    info: dict


def tables(models, seed):
    p = np.stack([m.prior[SLOTS] for m in models])
    counts = np.stack([slots(m) for m in models])
    root, bill = replay(p, counts, "joint")
    info = dict(mixed=bill)
    layouts = []
    for j, order in enumerate(assignments(seed)):
        methods = []
        for k in OPTIONS[:2]:
            draw = DRAWS[SEEDS.index(seed)*LAYOUTS+j] if k == "random" else 0
            rows, price = tree(order, p, counts, k, draw)
            info.setdefault(k, price)
            check(info[k] == price, "changing layout cost")
            methods.append(rows)
        layouts.append(methods)
    check(info["ward"] == info["random"], "unmatched random")
    return [Sources(summaries(p[i], counts[i], root),
                    tuple(tuple(method[i] for method in row) for row in layouts))
            for i in range(N)], info


def private_rows(training, group, regime, seed):
    for d in range(3):
        first, second = zip(*training[4*d:4*d+4], strict=True)
        fit_cases, _ = allocation(regime, seed, d, 0, first[0].inputs.n)
        validation, _ = allocation(regime, seed, d, 1, second[0].inputs.n)
        for i, assigned, records in zip(receivers(d), fit_cases, validation, strict=True):
            model = group.models[i]
            train = sample(first, assigned)
            check(len({t for t, _ in records}) == len(records) == group.validation_tasks[i]
                  and len(records) >= 4, "one distinct held task per trial required")
            check(private_packet(model, sample(second, records), records) == group.packets[i],
                  "validation ownership")
            yield i, Private(model, train, second, tuple(records))


def leave_one(local, j):
    check(0 <= j < len(local.records), "unknown task")
    rest = local.records[:j] + local.records[j+1:]
    check(all(t != local.records[j][0] for t, _ in rest), "shared validation task")
    validation = sample(local.validation, rest)
    moments = narrow(decode(private_packet(local.model, validation, rest)))
    return Fold(fit(local.fit_panel, validation), moments, len(rest))


def prior_bank(moments, v, sources):
    p, u, b = moments
    t = 4/(16*v)
    local = np.clip((b*p + u + t*p)/(b+t), 0., 1.)
    mixed = grouped(moments, np.full(3, (N-1)/3), sources.summary).prior
    return np.stack([[*(grouped(moments, *item).prior for item in row), mixed, local]
                     for row in sources.trees])


def pair_forecast(model, refit, bank, inputs):
    base = refit.predict(inputs)[0]
    row = forecast(model, inputs, bank.reshape(-1, bank.shape[-1]))
    return base, row.reshape(len(base), len(bank), len(OPTIONS))


def held_terms(base, candidates, labels):
    # Each local task contributes one term regardless of its row count.
    check(len(labels) == len(base) > 0 and len(candidates) == len(base), "held lengths")
    residual = (labels-base)[:, None, None]
    delta = candidates - base[:, None, None]
    a = (delta**2).mean(axis=0)
    b = (delta*residual).mean(axis=0)
    check(np.allclose(a-2*b, ((candidates-labels[:, None, None])**2).mean(axis=0)
                      - np.mean((labels-base)**2), atol=1e-12, rtol=0), "risk identity")
    return np.stack((a, b))


def decide(terms):
    v = len(terms)
    a, b = np.mean(terms, axis=0)
    check(v >= 4 and (a >= 0).all() and np.isfinite([a, b]).all(), "validation evidence")
    gain = 2*b-a
    hard = (gain > 0).astype(float)
    weighted = 1/(1+np.exp(-8*v*gain))
    continuous = np.clip(np.divide(b, a, out=np.zeros_like(a), where=a > 1e-14), 0, 1)
    weights = np.stack((hard, weighted, continuous), axis=-1)
    delta = a[..., None]*weights**2 - 2*b[..., None]*weights
    check(np.all((weights >= 0) & (weights <= 1)), "mixture")
    regular = a > 1e-14
    check(np.all(delta[regular, 2] <= delta[regular].min(axis=1)+1e-12) and
          np.all(delta[..., 2] <= 1e-12), "quadratic optimum")
    return weights, delta


def crossfit(local, sources):
    held = []
    for j, choice in enumerate(local.records):
        fold = leave_one(local, j)
        bank = prior_bank(fold.moments, fold.tasks, sources)
        panel = sample(local.validation, [choice])
        p, forecasted = pair_forecast(local.model, fold.refit, bank, panel.inputs)
        held.append(held_terms(p, forecasted, panel.y))
    return decide(np.stack(held))


def freeze(training, regime, seed):
    group = prepare(training, regime, seed)
    sources, costs = tables(group.models, seed)
    reference = priors(full(group.local))
    banks, decisions, estimated = [None]*N, [None]*N, [None]*N
    for i, private in private_rows(training, group, regime, seed):
        check(banks[i] is None, "duplicate assignment")
        decisions[i], estimated[i] = crossfit(private, sources[i])
        banks[i] = prior_bank(group.local[i], len(private.records), sources[i])
    folds = int(group.validation_tasks.sum())
    info = dict(seed=seed, bytes=costs, local_tasks=group.validation_tasks.tolist(),
                folds=folds, refits=folds+N, direct_full=N,
                grouped_quadratics=(folds+N)*2*LAYOUTS, summary_quadratics=folds+N,
                slot_updates=folds+N)
    return Policy(group, reference, np.stack(banks), np.stack(decisions), np.stack(estimated), info)


def predict(policy, i, inputs):
    model = policy.group.models[i]
    base, candidates = pair_forecast(model, policy.group.refits[i], policy.bank[i], inputs)
    full_pred = forecast(model, inputs, policy.full[i:i+1])[:, 0]
    control = np.stack((model.predict(inputs)[0], base, full_pred), axis=1)
    columns = np.broadcast_to(control[:, None, :], (len(base), LAYOUTS, 3))
    half = (base[:, None]+candidates[:, :, 0])/2
    p = base[:, None, None, None]
    gated = p + policy.weights[i]*(candidates[..., None]-p)
    output = np.concatenate((columns, half[..., None], candidates, gated.reshape(len(base), LAYOUTS, -1)), axis=2)
    check(output.shape == (len(base), LAYOUTS, len(ARMS)) and
          np.all((output >= -1e-10) & (output <= 1+1e-10)), "invalid probability")
    return output
