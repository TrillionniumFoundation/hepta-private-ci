"""All-at-once price decomposition. Only initial fitted costs enter allocate_pool."""
from fractions import Fraction
import json
from pathlib import Path
import sys

import numpy as np
from scipy.optimize import linprog, milp, LinearConstraint, Bounds

from scale import load, fit, start, costs, MASK, stats


def integer_gap(cost, price, chosen):
    """Exact gap for the stored binary64 coefficients, without rounding sums."""
    # Any quota-feasible solution pays the same total price. Summing nonnegative
    # deviations from the minimum adjusted price is its primal-dual gap.
    n = len(cost)
    if (chosen.min() < 1 or chosen.max() > 14
            or not (MASK[chosen].sum(0) == n//2).all()):
        raise ArithmeticError("infeasible quota")
    odds = [sum(Fraction.from_float(float(p)) for p in price[MASK[m]])
            for m in range(1, 15)]
    gap = Fraction(0)
    for row, mask in zip(cost, chosen, strict=True):
        augmented = [Fraction.from_float(float(c))+v
                     for c, v in zip(row[1:-1], odds, strict=True)]
        gap += augmented[int(mask)-1]-min(augmented)
    if gap > Fraction(n, 10**10):
        raise ArithmeticError("insufficient precision")
    return str(gap/n)


def allocate_pool(cost):
    n = len(cost)
    if (not n or n % 2 or cost.shape != (n, 16) or not np.isfinite(cost).all()
            or (cost[:, 1:-1] <= 0).any()):
        raise ValueError("invalid pool")
    masks = MASK[1:-1].astype(np.int32)
    target = np.full(4, n//2)
    other = cost[:, 1:-1]
    upper = np.inf
    best = -np.inf
    price = np.zeros(4)
    cuts, rhs = [], []
    for step in range(300):
        reduced = other + (masks@price)[None]
        ix = reduced.argmin(1)
        drift = masks[ix].sum(0)-target
        val = other[np.arange(n), ix].sum()
        dual = val + price@drift
        if dual > best:
            best = dual
            keep = price.copy()
        if upper-best < 1e-8:
            break
        cuts.append(np.r_[-drift, 1.])
        rhs.append(val)
        fit = linprog([0., 0., 0., 0., -1.], A_ub=cuts, b_ub=rhs,
                      bounds=[(-50., 50.)]*4 + [(None, None)], method="highs")
        if not fit.success:
            raise ArithmeticError(fit.message)
        price = fit.x[:4]
        upper = -fit.fun
    # Choose one minimizing mask per row; resolve shared ties by integer counts.
    reduced = other + (masks@keep)[None]
    residual = reduced-reduced.min(1, keepdims=True)
    choice = reduced.argmin(1)
    for slack in (1e-8, 1e-6, 1e-5, 1e-4):
        allowed = residual <= slack
        groups = {}
        for i in np.flatnonzero(allowed.sum(1)>1):
            key = tuple(np.flatnonzero(allowed[i]).tolist())
            groups.setdefault(key, []).append(i)
        if groups:
            # Within a group masks have the same admission set. Bound actual
            # cost after individual assignment against the global dual.
            baseline = choice.copy()
            for rows in groups.values():
                baseline[rows] = -1
            need = target - masks[baseline[baseline>=0]].sum(0)
            g = len(groups)
            a = np.zeros((4+g, sum(map(len, groups))))
            b = np.r_[need, [len(v) for v in groups.values()]]
            j = 0
            for t, options in enumerate(groups):
                k = j+len(options)
                a[:4, j:k] = masks[list(options)].T
                a[4+t, j:k] = 1
                j = k
            sol = milp(np.zeros(j), integrality=1, bounds=Bounds(0, n),
                       constraints=LinearConstraint(a, b, b))
            if not sol.success:
                continue
            counts = np.rint(sol.x).astype(int)
            if np.any(counts < 0) or not np.array_equal(a@counts, b):
                raise ArithmeticError("invalid integer counts")
            j = 0
            for options, rows in groups.items():
                k = j+len(options)
                baseline[rows] = np.repeat(options, counts[j:k])
                j = k
            choice = baseline
        if np.array_equal(masks[choice].sum(0), target):
            break
    else:
        raise ArithmeticError("no feasible pool")
    if (choice < 0).any():
        raise ArithmeticError("unassigned job")
    primal = other[np.arange(n), choice].sum()
    lower = reduced.min(1).sum() - keep@target
    if not -1e-7 < primal-lower < 1e-5:
        raise ArithmeticError("pool dual gap")
    return (choice+1).astype("u1"), dict(
        exact_gap_per_job=integer_gap(cost, keep, choice+1),
        prices=keep.tolist(), cuts=len(cuts), ambiguous_jobs=sum(map(len, groups.values())),
        groups=len(groups), slack=slack, dual_total=float(lower), primal_total=float(primal),
        fitted_ce=float(np.log(primal/n)/3), gap_per_job=float((primal-lower)/n))


def run(folder):
    samples = load(folder)
    model = fit(*samples[0])
    out = {}
    for split, (x, y) in zip(("normal", "stress"), samples[1:]):
        draft = np.ascontiguousarray(x[:, 0])
        mask, it = allocate_pool(costs(*start(model, draft)[:2]))
        pred = draft.copy()
        for k in range(4):
            pick = MASK[mask, k]
            pred[pick, k] = x[pick, 1, k]
        it["observed"] = stats(mask, pred.argmax(-1) != y)
        out[split] = it
    return out


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1])), indent=2, allow_nan=False))
