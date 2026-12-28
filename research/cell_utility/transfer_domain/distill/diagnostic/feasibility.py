"""Post-hoc tests on teacher scores. No true terminal action labels in the solver."""
from fractions import Fraction
from functools import reduce
import json
from math import gcd, lcm
from pathlib import Path
import sys

import numpy as np
from scipy.optimize import linprog

from moments import quantize, solve
from prefix import Q, root
from ...score import decide, readout
from ...visibility import check, visible_fit
from ..experiment import CUTOFF, Circuit, initial_batches, key_rows, soft, streams

PRIOR = Path(__file__).parents[1] / "results.json"


def rectangle(x, values):
    """Find the strongest observed affine violation at equal pairwise sums."""
    lohi = {}
    for i in range(len(x)):
        for j in range(i):
            s = (x[i]+x[j]).astype(np.uint8).tobytes()
            point = float(values[i]+values[j]), i, j
            lo, hi = lohi.get(s, (point, point))
            lohi[s] = min(lo, point), max(hi, point)
    candidates = [(hi[0]-lo[0], hi[1:], lo[1:]) for lo, hi in lohi.values() if lo[1:] != hi[1:]]
    if not candidates:
        return None
    _, (i, j), (k, m) = max(candidates)
    check(np.array_equal(x[i]+x[j], x[k]+x[m]), "pair identity")
    return [i, j, k, m]


def witness(x, s):
    # Convert only four probabilities back to exact dyadic fractions. We
    # certify representability of the observed numerical targets, not of exp().
    check((s > 0).all(), "zero soft component")
    idx = rectangle(x, s[:, 1])
    if idx is None:
        return None
    a, b, c, d = [Fraction(float(s[i, 1])) for i in idx]
    gap = abs(a+b-c-d)
    odds_idx = rectangle(x, np.log(s[:, 1]/s[:, 0]))
    ratios = [Fraction(float(s[i, 1])) / Fraction(float(s[i, 0])) for i in odds_idx]
    cross = ratios[0]*ratios[1]-ratios[2]*ratios[3]
    return dict(rows=idx, gap=str(gap), worst_case_lower_bound=float(gap/4),
                odds_rows=odds_idx, unequal_odds_products=bool(cross), odds_gap=float(abs(cross)))


def separator(x, y):
    """Return an independently checked integer separator or convex contradiction."""
    check(set(np.unique(y)).issubset({0, 1}), "teacher tie")
    n, d = x.shape
    signed = (2*y-1)[:, None] * x
    c = np.zeros(d+1)
    c[-1] = 1
    bounds = [(None, None)]*d + [(0, None)]
    constraints = np.vstack([np.c_[-signed, np.zeros(n)], np.c_[np.eye(d), -np.ones(d)],
                             np.c_[-np.eye(d), -np.ones(d)]])
    result = linprog(c, A_ub=constraints, b_ub=np.r_[-np.ones(n), np.zeros(2*d)], bounds=bounds)
    if result.success:
        w = result.x[:-1]
        # Reserve a rounding unit per coordinate so every binary input is safe,
        # even inputs not present in the fitted support.
        v = np.rint(w * ((8*Q-d) / np.abs(w).sum())).astype(np.int64)
        margins = signed @ v
        check(margins.min() > 0 and np.abs(v).sum() <= 8*Q, "unverified integer head")
        weights = [[np.zeros(d, dtype=np.int64).tolist(), v.tolist()]]
        return weights, dict(exact=True, margin=int(margins.min()), l1=int(np.abs(v).sum()),
                             digest=root(weights))
    check(result.status == 2, "inconclusive primal")
    # If a positive convex combination of signed rows is zero, no score can
    # give every row a strictly positive signed margin.
    dual = linprog(np.zeros(n), A_eq=np.vstack((signed.T, np.ones(n))), b_eq=np.r_[np.zeros(d), 1])
    check(dual.success, "no witness")
    indices = np.flatnonzero(dual.x > 1e-10)
    r = [Fraction(float(dual.x[k])).limit_denominator(1_000_000) for k in indices]
    den = lcm(*(f.denominator for f in r))
    a = [int(v*den) for v in r]
    common = reduce(gcd, a)
    a = [v//common for v in a]
    check(min(a) > 0 and all(sum(int(z)*w for z, w in zip(col, a, strict=True)) == 0
                             for col in signed[indices].T), "unverified dual")
    return None, dict(exact=False, rows=indices.tolist(), coefficients=a)


def audit(xh, xt, teacher, p, old, binary):
    x, inverse = np.unique(np.concatenate([xh, xt]), axis=0, return_inverse=True)
    ih, it = inverse[:len(xh)], inverse[len(xh):]
    scores = teacher.reference_scores(x)
    s = (soft(scores)*p[None, :, None]).sum(axis=1)
    y = decide(s)
    hist, tail = np.unique(ih), np.unique(it)
    occupied = np.isin(it, hist)
    student = [quantize(solve(xh.T @ xh, xh.T @ s[ih]))]
    check(root(student) == old["models"]["student"], "frozen student changed")
    report = dict(history_unique=len(hist), terminal_unique=len(tail), union_unique=len(x),
                  order=root(key_rows(x[tail])), terminal_witness=witness(x[tail], s[tail]))
    for k, idx in (("history", hist), ("terminal_oracle", tail), ("union_oracle", np.arange(len(x)))):
        head, result = separator(x[idx], y[idx])
        result["ordering"] = root(key_rows(x[idx]))
        if head is not None:
            scores = readout(binary, head, x)
            pred = decide(scores)
            check(np.array_equal(pred[idx], y[idx]), "native margin verification")
            result.update(terminal_disagreement_rows=int((pred[it] != y[it]).sum()),
                          history_disagreement_rows=int((pred[ih] != y[ih]).sum()))
        report[k] = result
    actual = decide(readout(binary, student, x))
    missed = actual[it] != y[it]
    report["frozen"] = dict(terminal_disagreement_rows=int(missed.sum()),
                            terminal_disagreement_unique=int((actual[tail] != y[tail]).sum()),
                            seen_rows=int(occupied.sum()), seen_disagreement=int((occupied & missed).sum()),
                            unseen_rows=int((~occupied).sum()),
                            unseen_disagreement=int((~occupied & missed).sum()),
                            history_disagreement_rows=int((actual[ih] != y[ih]).sum()))
    return report


def run(folder, source_path, binary):
    old = json.loads(PRIOR.read_bytes())
    fitted = visible_fit(folder, json.loads(Path(source_path).read_bytes()))
    check(root(fitted) == old["model"], "teacher changed")
    keys = fitted["keys"][:16]
    initial = [x for x, _ in initial_batches(folder, keys)]
    result = {}
    for agent, panel in old["streams"].items():
        all_x = [x for x, _ in streams(folder, agent, set(keys))]
        xh = np.concatenate(initial + all_x[:CUTOFF])
        xt = np.concatenate(all_x[CUTOFF:])
        teacher = Circuit(binary, fitted["models"]["16"])
        result[agent] = audit(xh, xt, teacher, np.asarray(panel["freeze"]["gate"]),
                              panel["freeze"], binary)
    return result


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:]), sort_keys=True, indent=2, allow_nan=False))
