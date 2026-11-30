"""Paired frozen-encoder and readout-edit study on the scikit-learn digits.

Run: OPENBLAS_NUM_THREADS=1 python boundary_digits.py --output results.json
The offline corpus ships with scikit-learn. No external data or accelerator needed.
"""
import argparse
import hashlib
import json
import math
import os
import platform
import time
from pathlib import Path

import numpy as np
import scipy
import sklearn
from scipy.linalg import cho_factor, cho_solve
from scipy.optimize import minimize
from scipy.special import ndtr
from sklearn.datasets import load_digits
from sklearn.model_selection import train_test_split
from threadpoolctl import threadpool_limits


WIDTH = 12
SEEDS = [117, 233, 359, 467, 571, 683, 797, 887, 983, 1091]
ARCHES = ["moving_boundary", "fixed_boundary", "boundary_only", "margin_only",
          "tanh", "lif", "causal_attention"]
R, DIV, VOL, HORIZON = 0.08, 0.05, 0.45, 1.0
DRIFT = R - DIV - 0.5 * VOL**2
NU = (-DRIFT - math.sqrt(DRIFT**2 + 2 * VOL**2 * R)) / VOL**2
EDIT_RIDGE, RETAIN = 0.05, 1.0
PARENT_RIDGE = 0.10


def sequence(images, shift=False):
    """Two disjoint parity views of the same image, received row by row."""
    if shift:
        images = np.pad(images[:, :, :-1], ((0, 0), (0, 0), (1, 0)))
    rows = [np.concatenate((images[:, t, (t % 2)::2],
                            images[:, t, (1 - t % 2)::2]), axis=1)
            for t in range(images.shape[1])]
    return (np.stack(rows, axis=1) / 8.0) - 1.0


def channels(margin):
    """Perpetual exogenous-cost equity/value and a finite-horizon touch probability."""
    x = np.maximum(margin, 0)
    normalized_equity = (np.expm1(x) - np.expm1(NU * x) / NU) * np.exp(-x)
    sd = VOL * math.sqrt(HORIZON)
    prob = (ndtr((-x - DRIFT * HORIZON) / sd)
            + np.exp(-2 * DRIFT * x / VOL**2) * ndtr((-x + DRIFT * HORIZON) / sd))
    return normalized_equity, np.where(margin > 0, prob, 1.0)


def parameters(rng, input_dim, width):
    return [rng.normal(size=(input_dim, width)) / math.sqrt(input_dim)
            for _ in range(4)]


def features(samples, weights, arch):
    for layer, (w1, w2, w3, w4) in enumerate(weights):
        u1, u2 = samples @ w1, samples @ w2
        if arch == "causal_attention":
            # Two equally wide value channels, one masked dot-product attention head.
            logits = (u1 @ u2.transpose(0, 2, 1)) / math.sqrt(u1.shape[-1])
            logits = np.where(np.tril(np.ones(logits.shape[1:], dtype=bool)), logits, -np.inf)
            alpha = np.exp(logits - logits.max(axis=-1, keepdims=True))
            alpha /= alpha.sum(axis=-1, keepdims=True)
            samples = np.tanh(alpha @ (samples @ np.concatenate([w3, w4], axis=1)))
            continue
        h, p = np.zeros_like(u1[:, 0]), np.zeros_like(u2[:, 0])
        mem1, mem2 = h.copy(), p.copy()
        stream = []
        for t in range(u1.shape[1]):
            if arch == "lif":
                mem1 = 0.7 * mem1 * (1 - h) + u1[:, t]
                mem2 = 0.7 * mem2 * (1 - p) + u2[:, t]
                h, p = (mem1 > 0.25).astype(float), (mem2 > 0.25).astype(float)
                pair = h, p
            elif arch == "tanh":
                h = np.tanh(u1[:, t] + 0.35 * h)
                p = np.tanh(u2[:, t] + 0.35 * p)
                pair = h, p
            else:
                log_v = 0.25 + 0.75 * u1[:, t] + 0.35 * h
                log_b = (np.zeros_like(log_v) if arch == "fixed_boundary"
                         else 0.4 * u2[:, t] + 0.35 * (p - 0.5))
                m = log_v - log_b
                h, p = channels(m)
                if layer == len(weights) - 1:
                    pair = h, p
                elif arch == "boundary_only":
                    pair = log_b, np.zeros_like(m)
                elif arch == "margin_only":
                    pair = np.zeros_like(log_b), m
                else:
                    pair = log_b, m
            stream.append(np.concatenate(pair, axis=-1))
        samples = np.stack(stream, axis=1)
    return samples.reshape(len(samples), -1)


def split(labels, seed):
    remaining = np.arange(len(labels))
    groups = {}
    for i, (name, count) in enumerate([("old_fit", 700), ("old_test", 270),
                                       ("edit", 150), ("shift_test", 340),
                                       ("old_val", 150), ("shift_val", 150)]):
        groups[name], remaining = train_test_split(
            remaining, train_size=count, stratify=labels[remaining], random_state=seed + i)
    return groups


def ridge(x, y, penalty):
    gram = x.T @ x / len(x) + penalty * np.eye(x.shape[1])
    return cho_solve(cho_factor(gram), x.T @ y / len(x))


def accuracy(scores, labels):
    return float(np.mean(scores.argmax(axis=1) == labels))


def compare_edits(x, residual, anchor, rng, valid=None, test=None):
    """Three solvers of exactly the same anchored quadratic in delta-W."""
    def gram_and_rhs():
        gram = x.T @ x / len(x) + RETAIN * anchor.T @ anchor / len(anchor)
        gram += EDIT_RIDGE * np.eye(gram.shape[0])
        return gram, x.T @ residual / len(x)

    def solve_exact():
        gram, rhs = gram_and_rhs()
        return cho_solve(cho_factor(gram), rhs), 1

    trajectory = {}
    def solve_gradient(cached):
        start = time.perf_counter()
        # Jacobi scaling uses both edit and retention rows, timed within each solver.
        # Fit a scaled variable D = sqrt(diag(G)) * delta, so low-variance
        # parent coordinates do not wreck optimization after a distribution shift.
        scale = np.sqrt(np.mean(x*x, axis=0) + RETAIN * np.mean(anchor*anchor, axis=0) + EDIT_RIDGE)
        sx, sa = x / scale, anchor / scale
        penalty = (EDIT_RIDGE / scale**2)[:,None]
        if cached:
            gram, rhs = gram_and_rhs()
            gram = gram / scale[:,None] / scale[None,:]
            rhs = rhs / scale[:,None]

        def loss_grad(flat):
            d = flat.reshape(x.shape[1], residual.shape[1])
            if cached:
                gd = gram @ d
                return 0.5 * np.sum(d * (gd - 2 * rhs)), (gd - rhs).ravel()
            err = sx @ d - residual
            drift = sa @ d
            value = (np.sum(err**2) / len(x) + RETAIN * np.sum(drift**2) / len(anchor)
                     + np.sum(penalty * d**2)) / 2
            grad = sx.T @ err / len(x) + RETAIN * sa.T @ drift / len(anchor) + penalty * d
            return value, grad.ravel()

        trace = []
        iteration = 0
        def checkpoint(flat):
            nonlocal iteration
            iteration += 1
            if iteration in (1, 2, 4, 8, 16, 32, 64, 128, 256, 512, 1024):
                delta = flat.reshape(x.shape[1], residual.shape[1]) / scale[:,None]
                trace.append((iteration, time.perf_counter() - start, delta.copy()))
        sol = minimize(loss_grad, np.zeros((x.shape[1] * residual.shape[1],)),
                       jac=True, method="L-BFGS-B", callback=checkpoint,
                       options={"maxiter": 5000, "ftol": 1e-15, "gtol": 1e-9, "maxcor": 10})
        trajectory["lbfgs_gram" if cached else "lbfgs_batch"] = trace
        return sol.x.reshape(x.shape[1], residual.shape[1]) / scale[:,None], int(sol.nit)

    solvers = {"cholesky": solve_exact, "lbfgs_batch": lambda: solve_gradient(False),
               "lbfgs_gram": lambda: solve_gradient(True)}
    records, solutions = {}, {}
    # Interleave solver order by seed, timing the construction of any cached Gram matrix.
    for name in rng.permutation(list(solvers)):
        start = time.perf_counter()
        delta, iterations = solvers[name]()
        records[name] = {"elapsed_s": time.perf_counter() - start, "iterations": iterations}
        solutions[name] = delta
    def objective(delta):
        return (np.mean(np.sum((x @ delta - residual)**2, axis=1))
                + RETAIN * np.mean(np.sum((anchor @ delta)**2, axis=1))
                + EDIT_RIDGE * np.sum(delta**2)) / 2
    best = objective(solutions["cholesky"])
    for name, delta in solutions.items():
        records[name]["relative_objective_gap"] = float((objective(delta) - best) / best)
        records[name]["relative_to_cholesky"] = float(np.linalg.norm(delta - solutions["cholesky"])
                                                     / max(np.linalg.norm(solutions["cholesky"]), 1e-12))
    # The two validation slices are disjoint from training, anchors, and both tests.
    # The target is computed from Cholesky. The diagnostic charges optimizer time to
    # a checkpoint and all validation evaluations up to that checkpoint.
    if valid is not None:
        def eval_pair(panels, delta):
            return [accuracy(base + design @ delta, labels) for design, base, labels in panels]
        target = np.array(eval_pair(valid, solutions["cholesky"]))
        for name, trace in trajectory.items():
            iteration, elapsed, chosen = records[name]["iterations"], records[name]["elapsed_s"], solutions[name]
            validation_s = 0.0
            for i, t, candidate in trace:
                start = time.perf_counter()
                passed = np.all(np.asarray(eval_pair(valid, candidate)) >= target - 0.01 - 1e-12)
                validation_s += time.perf_counter() - start
                if passed:
                    iteration, elapsed, chosen = i, t, candidate
                    break
            records[name]["validation_matched"] = {"iteration": iteration, "optimizer_s": elapsed,
                "validation_s": validation_s, "test_old_shift_acc": eval_pair(test, chosen),
                "validation_old_shift_acc": eval_pair(valid, chosen),
                "target_validation_old_shift_acc": target.tolist()}
    return records, solutions


def experiment(images, y, seed):
    groups = split(y, seed)
    rng = np.random.default_rng(seed)
    weights = [parameters(rng, 8, WIDTH), parameters(rng, 2 * WIDTH, WIDTH)]
    gfit, gold, ge, gnew = [groups[k] for k in ("old_fit", "old_test", "edit", "shift_test")]
    anchor_positions = rng.choice(len(gfit), size=150, replace=False)
    gvold, gvnew = groups["old_val"], groups["shift_val"]
    all_ids = np.concatenate([gfit, gold, ge, gnew, gvold, gvnew])
    sequences = np.concatenate([sequence(images[np.r_[gfit, gold]]),
                                sequence(images[np.r_[ge, gnew]], shift=True),
                                sequence(images[gvold]), sequence(images[gvnew], shift=True)])
    yy = np.eye(10)[y[all_ids]]
    f, o, e, n, vo, vn = np.split(np.arange(len(all_ids)),
        np.cumsum([len(gfit), len(gold), len(ge), len(gnew), len(gvold)]))
    records = {}
    for arch in rng.permutation(ARCHES):
        start = time.perf_counter()
        raw = features(sequences, weights, arch)
        mean, sd = raw[f].mean(axis=0), raw[f].std(axis=0)
        z = (raw - mean) / np.where(sd > 1e-5, sd, 1)
        z = np.column_stack((z, np.ones(len(raw))))
        elapsed = time.perf_counter() - start
        parent = ridge(z[f], yy[f], PARENT_RIDGE)
        a = z[f[anchor_positions]]
        baseline = z @ parent
        res = {"feature_s": elapsed, "parent_old_acc": accuracy(baseline[o], y[gold]),
               "parent_shift_acc": accuracy(baseline[n], y[gnew])}
        if arch == "moving_boundary":
            valid = [(z[vo], baseline[vo], y[gvold]), (z[vn], baseline[vn], y[gvnew])]
            test = [(z[o], baseline[o], y[gold]), (z[n], baseline[n], y[gnew])]
            solutions, deltas = compare_edits(z[e], yy[e] - baseline[e], a, rng, valid, test)
            for name, delta in deltas.items():
                pred = z @ (parent + delta)
                solutions[name].update({"old_acc": accuracy(pred[o], y[gold]),
                                        "shift_acc": accuracy(pred[n], y[gnew])})
            res["edits"] = solutions
        else:
            delta = ridge(np.vstack((z[e], a)), np.vstack((yy[e] - baseline[e],
                          np.zeros_like(yy[e]))), EDIT_RIDGE / 2)
            pred = z @ (parent + delta)
            res.update({"edited_old_acc": accuracy(pred[o], y[gold]),
                        "edited_shift_acc": accuracy(pred[n], y[gnew])})
        records[arch] = res
    return {"seed": seed, "arch": records}


def summarize(rows):
    from scipy.stats import t
    def desc(values):
        a = np.asarray(values)
        half = t.ppf(0.975, len(a) - 1) * a.std(ddof=1) / np.sqrt(len(a)) if len(a) > 1 else None
        return {"mean": float(a.mean()), "median": float(np.median(a)),
                "halfwidth95_across_splits": None if half is None else float(half)}
    out = {}
    for arch in ARCHES:
        data = [r["arch"][arch] for r in rows]
        out[arch] = {name: desc([r[name] for r in data])
                     for name in ("parent_old_acc", "parent_shift_acc", "feature_s")}
        for group in ("old_acc","shift_acc"):
            metric = [r["edits"]["cholesky"][group] if arch == "moving_boundary"
                      else r["edited_" + group] for r in data]
            out[arch]["edited_" + group] = desc(metric)
            base = [r["arch"]["moving_boundary"]["edits"]["cholesky"][group] for r in rows]
            out[arch]["moving_minus_arch_" + group] = desc(np.subtract(base, metric))
    edits = [r["arch"]["moving_boundary"]["edits"] for r in rows]
    out["solvers"] = {s: {k: desc([r[s][k] for r in edits])
                           for k in ("elapsed_s", "iterations", "relative_to_cholesky", "relative_objective_gap")}
                      for s in edits[0]}
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path("results.json"))
    parser.add_argument("--seeds", type=int, default=len(SEEDS), choices=range(1, len(SEEDS) + 1))
    args = parser.parse_args()
    digits = load_digits()
    with threadpool_limits(limits=1):
        # Warm up BLAS, SciPy solvers and CDF outside all reported measurements.
        warm = np.random.default_rng(928)
        compare_edits(warm.normal(size=(25, 12)), warm.normal(size=(25, 10)),
                      warm.normal(size=(25, 12)), warm)
        start = time.perf_counter()
        rows = [experiment(digits.images, digits.target, seed) for seed in SEEDS[:args.seeds]]
        elapsed = time.perf_counter() - start
    doc = {"runtime": {"python": platform.python_version(), "numpy": np.__version__,
                       "scipy": scipy.__version__, "sklearn": sklearn.__version__,
                       "platform": platform.platform(), "blas_threads": 1, "elapsed_s": elapsed},
           "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
           "digits_content_sha256": hashlib.sha256(digits.data.tobytes() + digits.target.tobytes()).hexdigest(),
           "raw": rows, "summary": summarize(rows)}
    args.output.write_text(json.dumps(doc, indent=2) + "\n")
    print(args.output, elapsed)

if __name__ == "__main__":
    main()
