"""Exact regularized least squares for paired one-call policy advantages."""
from fractions import Fraction
from math import lcm
import numpy as np

from .simulator import check


def active(q, codes, dates):
    return (0, 1+codes.index(q.origin), 21+codes.index(q.dest),
            41+dates.index(q.date), 44+q.profile)


def exact(A, y):
    n, prev = len(A), 1
    matrix = [row+[target] for row, target in zip(A, y, strict=True)]
    for i in range(n):
        pivot = matrix[i][i]
        check(pivot > 0, "positive leading minor")
        for j in range(i+1, n):
            below = matrix[j][i]
            for k in range(i+1, n+1):
                matrix[j][k], rem = divmod(matrix[j][k]*pivot - matrix[i][k]*below, prev)
                check(rem == 0, "fraction-free elimination")
            matrix[j][i] = 0
        prev = pivot
    sol = [None]*n
    for i in reversed(range(n)):
        row = matrix[i]
        val = row[n] - sum(row[j]*sol[j] for j in range(i+1, n))
        sol[i] = Fraction(val, row[i])
    d = lcm(*(v.denominator for v in sol))
    b = [int(v*d) for v in sol]
    check(all(sum(v*w for v, w in zip(row, b, strict=True)) == val*d
              for row, val in zip(A, y, strict=True)), "exact normal equations")
    return {"numerators": b, "denominator": d}


def fit(active_rows, diff):
    n, k = len(diff), 47
    check(len(active_rows) == n > 0 and set(diff) <= {-1, 0, 1}, "paired signs")
    X = np.zeros((n, k), dtype=np.int64)
    for i, a in enumerate(active_rows):
        check(len(a) == len(set(a)) == 5 and a[0] == 0 and min(a) == 0 and max(a) < k,
              "features")
        X[i, a] = 1
    penalty = np.eye(k, dtype=np.int64)[1:]
    A = X.T@X + 4*(penalty.T@penalty)
    b = X.T@diff
    weights = exact(A.tolist(), b.tolist())
    aug = np.vstack((X, 2*penalty))
    lsm, _, rank, _ = np.linalg.lstsq(aug, diff+[0]*(k-1), rcond=None)
    d = weights["denominator"]
    err = max(abs(v/d - float(ref)) for v, ref in zip(weights["numerators"], lsm, strict=True))
    check(rank == k and err < 1e-10, "independent least squares")
    return weights


def score(active_row, weights):
    return sum(weights["numerators"][i] for i in active_row)


def learn(rows, codes, dates):
    features = [active(r["request"], codes, dates) for r in rows]
    labels = [r["cheap"][1]-r["cheap"][0] for r in rows]
    check(len(labels) % 18 == 0 and len(labels) > 18, "whole groups")
    return dict(trained=fit(features, labels),
                shifted=fit(features, labels[18:]+labels[:18]),
                intercept=int(sum(labels) > 0))


def choices(row, model, codes, dates):
    x = active(row["request"], codes, dates)
    return dict(direct=0, transfer=1, intercept=model["intercept"],
                trained=int(score(x, model["trained"]) > 0),
                shifted=int(score(x, model["shifted"]) > 0))


def metrics(rows, modes):
    out = {}
    for name in list(modes[0])+["coin", "union"]:
        def opt(r, mode, k, success=False):
            data = r[k]
            if name == "coin":
                return sum(data)/2
            if name == "union":
                return max(data) if success else sum(data)
            return data[mode[name]]

        cheap = [opt(r, mode, "cheap", True) for r, mode in zip(rows, modes, strict=True)]
        feasible = [opt(r, mode, "feasible", True) for r, mode in zip(rows, modes, strict=True)]
        scans = sum(opt(r, mode, "scans") for r, mode in zip(rows, modes, strict=True))
        found = sum(opt(r, mode, "raw") for r, mode in zip(rows, modes, strict=True))
        calls = (1+(name == "union"))*len(rows)
        wins = sum(cheap)
        out[name] = dict(calls=calls, scans=scans, raw_results=found, cheap=wins,
                         feasible=sum(feasible), net_tenths=10*wins-calls,
                         calls_per_success=calls/wins if wins else None,
                         scans_per_success=scans/wins if wins else None)
    return dict(requests=len(rows), no_service=sum(not any(r["feasible"]) for r in rows),
                ties=sum(all(r["cheap"]) for r in rows), methods=out)


def paired(rows, modes):
    seed = 1906401
    rng = np.random.default_rng(seed)
    n = len(rows)//18
    check(n*18 == len(rows), "balanced pair groups")
    boot = rng.integers(n, size=(20_000, n))
    selected = np.array([r["cheap"][m["trained"]] for r, m in zip(rows, modes, strict=True)])
    summary = {}
    for name in ("direct", "transfer", "intercept", "shifted", "coin"):
        comparator = np.array([sum(r["cheap"])/2 if name == "coin" else r["cheap"][m[name]]
                               for r, m in zip(rows, modes, strict=True)])
        diff = selected-comparator
        groups = diff.reshape(n, 18).mean(axis=1)
        low, high = np.quantile(groups[boot].mean(axis=1), [.025, .975])
        summary[name] = dict(mean=float(diff.mean()), low=float(low), high=float(high),
                             wins=int((diff > 0).sum()), losses=int((diff < 0).sum()),
                             ties=int((diff == 0).sum()),
                             groups_positive=int((groups > 0).sum()),
                             groups_negative=int((groups < 0).sum()))
    return dict(seed=seed, bootstrap=len(boot), against=summary,
                passed=all(s["mean"] > 0 and s["low"] > 0 for s in summary.values()))


def summarize(rows, model, codes, dates, test):
    modes = [choices(r, model, codes, dates) for r in rows]
    result = metrics(rows, modes)
    result["transfers"] = {k: sum(m[k] for m in modes) for k in modes[0]}
    result["zero_scores"] = {
        k: sum(score(active(r["request"], codes, dates), model[k]) == 0 for r in rows)
        for k in ("trained", "shifted")}
    if test:
        result["paired"] = paired(rows, modes)
        for key, fn in (("date", lambda q: q.date), ("profile", lambda q: q.profile),
                        ("reverse", lambda q: int(q.origin > q.dest))):
            by = result[key] = {}
            for v in sorted(set(fn(r["request"]) for r in rows)):
                ii = [i for i, r in enumerate(rows) if fn(r["request"]) == v]
                by[str(v)] = metrics([rows[i] for i in ii], [modes[i] for i in ii])
    return result
