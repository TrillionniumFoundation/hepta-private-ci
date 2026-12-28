"""One policy for every static sensor in a continuous box.

Use policy and scenario cuts jointly. Rational upper and lower checks are
run independently of LP status by test_robust_box.py.
"""

import itertools
import json
import math

import numpy as np
from scipy.optimize import linprog

from law_control import ETA, Model
from robust import universe

BASE = (88, 91, 86, 89)


def corners(drop):
    return list(itertools.product(*[(a, a - drop) for a in BASE]))


def solve_box(error, values, policies, cap=None, anchor=None, tolerance=2.e-7):
    n, nw, _ = error.shape
    width = nw if cap is not None else 0
    slopes = list(values.T) if width else [np.zeros(n)]
    # An initial trivial bound min max(h) >= 0.
    levels = [0.] * len(slopes)
    rho = [-1.] * len(slopes)
    dirs = [None] * len(slopes)
    active = {0}
    upper, lower = np.inf, -np.inf
    best = None
    if anchor is not None:
        active.update(np.flatnonzero(anchor))
        interior_h = np.max((np.einsum("i,ijk->jk", anchor, error) ** 2).sum(1))
        assert interior_h < cap - 1.e-8
        best = anchor.copy()
        upper = np.max(anchor @ values)

    def measure(w):
        d = np.einsum("i,ijk->jk", w, error)
        return d, (d * d).sum(axis=-1)

    for iteration in range(512):
        matrix = np.stack(slopes)
        subset = sorted(active)
        var = len(subset)
        lp = linprog(np.r_[np.zeros(var), 1.], A_ub=np.column_stack((matrix[:, subset], rho)),
                     b_ub=levels, A_eq=np.r_[np.ones(var), 0.][None, :], b_eq=[1.],
                     bounds=[(0, None)] * var + [(None, None)], method="highs",
                     options={"primal_feasibility_tolerance": 1.e-9,
                              "dual_feasibility_tolerance": 1.e-9})
        if not lp.success:
            raise ArithmeticError(lp.message)
        prices = np.maximum(0., -lp.ineqlin.marginals)
        prices /= -prices @ rho
        costs = prices @ matrix
        lb = float(np.min(costs) - prices @ levels)
        # Check every column, even when only a small active set was used.
        if lb > lower:
            lower = lb
            entry = []
            for i in np.flatnonzero(prices):
                if i < width:
                    entry.append(dict(world=int(i), price=float(prices[i])))
                elif dirs[i] is not None:
                    j, d = dirs[i]
                    entry.append(dict(world=int(j), price=float(prices[i]), d=d.tolist()))
            witness = entry
        w = np.zeros(n)
        w[subset] = np.maximum(lp.x[:-1], 0)
        w /= w.sum()
        d, h = measure(w)
        if cap is None:
            wbest, obj = w, h.max()
        else:
            t = 0.
            if h.max() > cap - 1.e-10:
                t = (h.max() - cap + 1.e-10) / (h.max() - interior_h)
            wbest = t * anchor + (1 - t) * w
            obj = (wbest @ values).max()
        if obj < upper:
            upper, best = obj, wbest
        if upper - lower < tolerance:
            break
        active.update(np.argsort(costs)[:3])
        # Add only the worst separating plane for each iteration.
        if cap is None or h.max() > cap - 1.e-10:
            j = int(np.argmax(h))
            slopes.append(2 * error[:, j] @ d[j])
            rho.append(-float(cap is None))
            levels.append(float(h[j] + (cap or 0.)))
            dirs.append((j, d[j]))
    else:
        raise ArithmeticError(f"unclosed bounds {upper}, {lower}")
    assert cap is not None or abs(sum(x["price"] for x in witness) - 1.) < 1.e-8
    report = dict(iterations=iteration + 1, columns=len(active), lower=lower, upper=float(upper),
                  weights=[[policies[i], float(best[i])] for i in np.flatnonzero(best)],
                  dual=witness, worst_h=float(measure(best)[1].max()))
    if cap is not None:
        report.update(cap=cap, worst_loss_ce=math.log(upper) / ETA)
    return report, best


def run():
    result = {}
    for drop in [2, 5, 10, 15]:
        models = [Model(accuracy=np.array(a) / 100) for a in corners(drop)]
        for feedback in [False, True]:
            policies, vectors = universe(models, feedback)
            raw = np.stack(vectors)
            error = raw[:, :, 1:17] - models[0].target
            values = raw[:, :, 0]
            feasibility, anchor = solve_box(error, values, policies)
            key = f"{drop}/{'adaptive' if feedback else 'fixed'}"
            result[key] = dict(feasibility=feasibility)
            for cap in (.03, .05, .065):
                if feasibility["lower"] > cap:
                    continue
                entry, _ = solve_box(error, values, policies, cap, anchor)
                result[key][str(cap)] = entry
    # Bracket the drift radius where even minimum calibration breaches .03.
    for drop in (17.302, 17.303):
        models = [Model(accuracy=np.array(a) / 100) for a in corners(drop)]
        policies, vectors = universe(models, True)
        raw = np.stack(vectors)
        error = raw[:, :, 1:17] - models[0].target
        result[str(drop)], _ = solve_box(error, raw[:, :, 0], policies, tolerance=2.e-8)
    return result


if __name__ == "__main__":
    print(json.dumps(run(), separators=(",", ":"), allow_nan=False))
