"""Blind estimators accept only fit-time state. Informed readouts get local moments."""
from dataclasses import dataclass

import numpy as np

from ..compact.fields import N, SLOTS
from ..compact.protocols import priors
from ..directions.local import candidates, fit
from ..directions.reduce import KEEP, SEEDS as RANDOM_SEEDS, pooled, slots
from ..directions.wire import replay as group_replay
from ..robust.experiment import LAYOUTS, assignments
from ..scaling.optimize import full
from ..scarce.ownership import prepare
from ..selector import check
from .pipes import audit
from .wire import RULES, own, replay, same


SEEDS = tuple(range(2412402, 2412410))
REGIMES = ("balanced", "fit_skew")
REMOTE = ("equal", "weighted", "counts")
GROUPING = ("ward", "axis", "random")
BLIND = ("solo", *REMOTE, *("half_"+k for k in REMOTE), *("cal_"+k for k in REMOTE),
         "pool", "equal_exact", "cal_exact", "cal_nearest", "cal_tree_mean")
INFORMED = ("scalar_equal", "scalar_weighted", "scalar_counts", "mixed", "slot_equal",
            "slot_local", "full", *GROUPING)
EXTRA = ("refit", "blend_mixed", "blend_full", "blend_ward")
BASIC = BLIND + INFORMED
ARMS = BASIC + EXTRA


def calibrate(counts, center):
    n, k = counts
    return (k + 4*center) / (n + 4)


def summaries(prior, counts, total):
    current = own(prior, counts, "joint")
    eq, wt, n, k = total.x - current.x
    mass = total.mass - current.mass
    check(n.sum() == mass > 0 and (n >= k).all() and (k >= 0).all(), "peer counts")
    result = np.stack((eq / ((N-1)*255), wt / (mass*255), pooled(np.stack((n, k)))))
    check(np.all((0 <= result) & (result <= 1)), "bad peer prior")
    return result


def blind(p, counts, summaries_, inclusive):
    return dict(solo=p, pool=inclusive,
                **dict(zip(REMOTE, summaries_, strict=True)),
                **{"half_"+key: (p+m)/2 for key, m in zip(REMOTE, summaries_, strict=True)},
                **{"cal_"+key: calibrate(counts, m) for key, m in zip(REMOTE, summaries_, strict=True)})


def nearest(p, counts, mass, centroids):
    d2 = ((centroids[:, KEEP] - p[KEEP])**2).sum(axis=1)
    return dict(cal_nearest=calibrate(counts, centroids[d2.argmin()]),
                cal_tree_mean=calibrate(counts, np.average(centroids, axis=0, weights=mass)))


def informed(item, counts, v, summary):
    check(v >= 4, "insufficient validation")
    p, u, b = item
    t = 4 / (16*v)
    def slot(center):
        return np.clip((b*p + u + t*center)/(b + t), 0., 1.)

    scalar = {"scalar_"+key: fit(item, np.array([N-1]), m[None, :]).prior
              for key, m in zip(REMOTE, summary, strict=True)}
    mixed = fit(item, np.full(3, (N-1)/3), summary)
    return dict(mixed=mixed.prior, slot_equal=slot(calibrate(counts, summary[0])),
                slot_local=slot(p), **scalar)


def merged(p, counts):
    results = {rule: replay(p, counts, rule) for rule in RULES}
    joint = results["joint"][0]
    check(np.array_equal(joint.x[0], results["equal"][0].x[0]) and
          np.array_equal(joint.x[1], results["weighted"][0].x[1]) and
          np.array_equal(joint.x[2:], results["counts"][0].x[2:]) and
          joint.mass == results["weighted"][0].mass == results["counts"][0].mass,
          "standalone versus joint")
    return results


def tree(order, p, counts, rule, seed):
    table, group, price = group_replay(p[order], counts[order], rule, seed)
    inverse = np.empty(N, dtype=int)
    inverse[order] = group
    return [candidates((p[i],), inverse[i], table) for i in range(N)], price


@dataclass(frozen=True)
class Policy:
    group: object
    priors: np.ndarray
    info: dict


def freeze(training, regime, seed):
    group = prepare(training, regime, seed)
    p = np.stack([m.prior[SLOTS] for m in group.models])
    counts = np.stack([slots(m) for m in group.models])
    results = merged(p, counts)
    joint = results["joint"][0]
    info = dict(seed=seed, bytes={k: bill for k, (_, bill) in results.items()},
                fit_actions=joint.mass, validation_tasks=group.validation_tasks.tolist(),
                coverage=group.coverage)
    if seed == SEEDS[0]:
        info["live"] = audit(p, counts, results)
    inclusive = pooled(joint.x[2:])
    reference = priors(full(group.local))
    equal_error = weighted_error = 0.
    weights = counts[:, 0].sum(axis=1)
    saved = []
    for i, item in enumerate(group.local):
        check(np.array_equal(p[i], item[0]), "moment prior changed")
        values = summaries(p[i], counts[i], joint)
        remote = np.arange(N) != i
        exact = p[remote].mean(axis=0)
        weighted = np.average(p[remote], axis=0, weights=weights[remote])
        equal_error = max(equal_error, float(np.abs(values[0]-exact).max()))
        weighted_error = max(weighted_error, float(np.abs(values[1]-weighted).max()))
        saved.append(dict(**blind(p[i], counts[i], values, inclusive), equal_exact=exact,
                          cal_exact=calibrate(counts[i], exact),
                          **informed(item, counts[i], group.validation_tasks[i], values),
                          full=reference[i]))
    check(max(equal_error, weighted_error) <= .5/255 + 1e-12, "quantization bound")
    info.update(equal_max_error=equal_error, weighted_max_error=weighted_error)
    predictions = []
    for j, order in enumerate(assignments(seed)):
        # Integer additivity makes layout irrelevant. Also verify the wire.
        if j:
            output, cost = replay(p[order], counts[order], "joint")
            check(same(output, joint) and cost == results["joint"][1], "layout dependence")
        state = [dict(x) for x in saved]
        for method in GROUPING:
            draw = RANDOM_SEEDS[LAYOUTS*SEEDS.index(seed)+j] if method == "random" else 0
            entries, price = tree(order, p, counts, method, draw)
            info.setdefault("selection", price)
            check(price == info["selection"], "unmatched costs")
            for i, (mass, means) in enumerate(entries):
                if method == "ward":
                    state[i].update(nearest(p[i], counts[i], mass, means))
                state[i][method] = fit(group.local[i], mass, means).prior
        predictions.append(np.stack([[s[k] for k in BASIC] for s in state]))
    return Policy(group, np.stack(predictions, axis=1), info)
