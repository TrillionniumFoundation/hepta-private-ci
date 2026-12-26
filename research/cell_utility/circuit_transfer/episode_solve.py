"""Matched normal-equation tolerance in streaming readout experiments."""
from collections import Counter
from pathlib import Path
import json
from time import perf_counter_ns
import sys

import numpy as np
from scipy import linalg

from teachers import NAMES, HERE, load, prepare, prefix, moments, require

TOL = 1e-7
STEPS = 256
LAM = 4.0
METHODS = ("factor", "inverse", "krylov")


def maximum(v):
    return float(np.max(np.abs(v)))


def factor(a, b):
    return linalg.solve(a, b, assume_a="pos", check_finite=False)


def rank(block, labels, p, w, sign=1):
    """P'=(A+sign X'X)^-1 and W'=P'(B+sign X'Y), given W=PB."""
    require(sign in (-1, 1), "sign")
    u = block @ p
    middle = sign * (u @ block.T)
    middle.flat[::len(block)+1] += 1.
    # Explicitly check definiteness through the positive-definite solve.
    step = sign * factor(middle, u).T
    updated = p - step @ u
    return 0.5*(updated + updated.T), w + step @ (labels-block@w)


def grad(x, y, w):
    """Backpropagation through one affine layer, half penalized SSE."""
    return x.T @ (x@w - y) + LAM*w


def cg(start, derivative, hessian, limit=STEPS):
    """Independent conjugate-gradient recurrences for all output columns."""
    w = start.copy()
    r = -derivative(w)
    d = r.copy()
    n2 = np.einsum("ij,ij->j", r, r)
    for k in range(limit+1):
        active = np.max(abs(r), axis=0) > TOL*0.98
        if not active.any() or k == limit:
            return w, k
        d[:, ~active] = 0
        ad = hessian(d)
        den = np.einsum("ij,ij->j", d, ad)
        require((den[active] > 0).all(), "curvature")
        size = np.divide(n2, den, where=active, out=np.zeros_like(n2))
        w += size*d
        r -= size*ad
        next2 = np.einsum("ij,ij->j", r, r)
        beta = np.divide(next2, n2, where=active, out=np.zeros_like(n2))
        d *= beta
        d += r
        n2 = next2


def solve_cg(a, b, w):
    return cg(w, lambda v: a@v - b, lambda v: a@v)


def solve_bp(x, y, w):
    return cg(w, lambda v: grad(x, y, v), lambda v: x.T@(x@v) + LAM*v)


def batches(folder, domain, name, study):
    _, episodes = load(folder, domain, name)
    blocks = []
    for ep in episodes:
        if prefix.task_root(domain, ep["task_id"]) not in study.blocks[0]:
            continue
        if ep["reward_info"]["reward"] == 1:
            rows = list(prefix.project(domain, name, ep))
            require(len(rows) and all(r.success for r in rows), "success coverage")
            blocks.append(tuple(v.astype(float) for v in moments.matrix(rows, study.actions)))
    return blocks


def initial(blocks):
    d = blocks[0][0].shape[1]
    return np.eye(d)*LAM, np.zeros((d, blocks[0][1].shape[1]))


def fit(blocks, method):
    require(method in METHODS, "unknown method")
    a, b = initial(blocks)
    w = b.copy()
    p = np.eye(len(a))/LAM if method == "inverse" else None
    history = []
    for x, y in blocks:
        a += x.T@x
        b += x.T@y
        if method == "factor":
            w = factor(a, b)
            steps = 1
        elif method == "inverse":
            p, w = rank(x, y, p, w)
            steps = 1
        else:
            w, steps = solve_cg(a, b, w)
        residual = maximum(a@w-b)
        require(np.isfinite(residual), "nonfinite")
        history.append((w, residual, steps))
    return history, p, a, b


def time_fit(blocks):
    records = {m: [] for m in METHODS}
    warm = {m: fit(blocks, m) for m in METHODS}
    for i in range(5):
        k = i % len(METHODS)
        for m in METHODS[k:]+METHODS[:k]:
            start = perf_counter_ns()
            result, _, _, _ = fit(blocks, m)
            records[m].append(perf_counter_ns()-start)
            require(all(np.array_equal(w, u) and r == t and s == n
                        for (w, r, s), (u, t, n) in zip(result, warm[m][0], strict=True)),
                    "non-repeatable")
    return warm, records


def eval_history(history, golden, calibration):
    x, _ = calibration
    errors = [row[1] for row in history]
    iters = [row[2] for row in history]
    mismatches = changed = 0
    deviation = 0
    for (w, _, _), (v, _, _) in zip(history, golden, strict=True):
        deviation = max(deviation, maximum(w-v))
        u, t = map(lambda z: np.rint(z*prefix.Q).astype(np.int64), (w, v))
        mismatches += np.count_nonzero(u != t)
        changed += np.count_nonzero((x@u).argmax(axis=1) != (x@t).argmax(axis=1))
    return dict(max_residual=max(errors), failed_steps=sum(v > TOL for v in errors),
                max_weight_difference=deviation, iterations=sum(iters), max_steps=max(iters),
                q24_differences=int(mismatches), decision_differences=int(changed))


def withdrawal(blocks, warm):
    _, p, _, _ = warm["inverse"]
    w = warm["inverse"][0][-1][0]
    k = len(blocks)//2
    x, y = blocks[k]
    p2, w2 = rank(x, y, p, w, -1)
    reference, _, a, b = fit(blocks[:k]+blocks[k+1:], "factor")
    return dict(position=k, rows=len(x), max_weight_difference=maximum(w2-reference[-1][0]),
                max_residual=maximum(a@w2-b), inverse_error=maximum(a@p2-np.eye(len(a))))


def checkpoint(blocks, golden):
    checks, cost = [], []
    for i in sorted({0, len(blocks)//2, len(blocks)-1}):
        x, y = [np.vstack(t) for t in zip(*blocks[:i+1], strict=True)]
        a, b = x.T@x + LAM*np.eye(x.shape[1]), x.T@y
        start = golden[i-1][0].copy() if i else np.zeros_like(b)
        mismatch = maximum(grad(x, y, start) - (a@start-b))
        methods = dict(bp=lambda: solve_bp(x, y, start), moments=lambda: solve_cg(a, b, start),
                       factor=lambda: (factor(a, b), 1))
        obs = {}
        for name, fn in methods.items():
            w, n = fn()
            obs[name] = dict(max_residual=maximum(a@w-b), steps=n,
                             max_weight_difference=maximum(w-golden[i][0]))
        checks.append(dict(index=i, rows=len(x), gradient_difference=mismatch, methods=obs))
        times = {k: [] for k in methods}
        names = list(methods)
        for j in range(5):
            offset = j % len(names)
            for name in names[offset:]+names[:offset]:
                t0 = perf_counter_ns()
                v, steps = methods[name]()
                elapsed = perf_counter_ns()-t0
                require(steps == obs[name]["steps"] and
                        maximum(a@v-b) == obs[name]["max_residual"], "repeat checkpoint")
                times[name].append(elapsed)
        cost.append(times)
    return checks, cost


def run(folder):
    info, timings = {}, {}
    locked = json.loads((HERE/"teacher_lock.json").read_bytes())
    for domain in prefix.DOMAINS:
        study = prepare(folder, domain)
        for name in NAMES:
            entry = domain+"/"+name
            blocks = batches(folder, domain, name, study)
            online = locked["domains"][domain]["online"][name]
            n = sum(len(x) for x, _ in blocks)
            require(n == online["written_positions"] and len(blocks) == online["learned"],
                    "frozen count")
            cal = moments.matrix(study.collect(name, 1), study.actions)
            warm, times = time_fit(blocks)
            golden = warm["factor"][0]
            checks, cost = checkpoint(blocks, golden)
            info[entry] = dict(rows=n, episodes=len(blocks), dim=list(golden[-1][0].shape),
                               scored_per_update=len(cal[0]), checkpoints=checks,
                               removal=withdrawal(blocks, warm), methods={
                                   m: eval_history(result[0], golden, cal)
                                   for m, result in warm.items()})
            timings[entry] = dict(update_ns=times, checkpoint_ns=cost)
            print(entry, len(blocks), [max(r[1] for r in warm[m][0]) for m in METHODS], flush=True)
    return dict(tolerance=TOL, step_limit=STEPS, streams=info), timings


if __name__ == "__main__":
    for file, data in zip(sys.argv[2:], run(sys.argv[1]), strict=True):
        with Path(file).open("x") as out:
            json.dump(data, out, sort_keys=True, allow_nan=False, indent=2)
            out.write("\n")
