"""Sequential edits of the archived HCSN readout. No network access or writes."""
import csv
import hashlib
import io
import json
import platform
import sys
import time
import zipfile
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_info, threadpool_limits

ARCHIVE = Path("tools/hcsn/reflected_comparison_20261221/RAW_RESULTS.zip")
SHA = "68004d36837b091dd4c0f6cf22163d8ba66438f7d8488cb4d6b1048f90b0725f"
SEEDS = (11, 29, 47, 71, 101, 127, 149, 173, 197, 223)
TOL = 1e-5
LIMIT = 2000
REPEATS = 5
GAIN = .005
RACE = ("direct", "agd_cold", "agd_warm", "cauchy_warm")
ARMS = ("onehot", "margin", "margin_latest", "margin_cg", "margin_agd",
        "margin_adam", "ce_bound", "ce_guard", "ce_agd")


def load_archive(raw):
    if hashlib.sha256(raw).hexdigest() != SHA:
        raise ValueError("HCSN archive identity mismatch")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        prior = np.frombuffer(z.read("initial/INITIAL.f64le"), "<f8")[76:].reshape(9, 10)

        def read(split, expected):
            rows = list(csv.DictReader(io.StringIO(
                z.read(f"initial/INITIAL_{split.upper()}.csv").decode())))
            ids = [int(r["sample"]) for r in rows]
            labels = np.array([int(r["label"]) for r in rows])
            fixture = z.read(f"inputs/{split}_inputs.bin")
            count = int.from_bytes(fixture[8:12], "big")
            if ids != expected or not np.array_equal(
                labels, np.frombuffer(fixture[-count:], np.uint8)[ids]
            ):
                raise ValueError("row or label mismatch")
            x = np.array([[float(r[f"f{k}"]) for k in range(8)] + [1.] for r in rows])
            old = np.array([[float(r[f"l{k}"]) for k in range(10)] for r in rows])
            np.testing.assert_allclose(x @ prior, old, atol=1e-12, rtol=0)
            return x, labels

        return prior, read("fit", [(37*i+17) % 1000 for i in range(256)]), read(
            "development", list(range(1495)))


def softmax(logits):
    p = np.exp(logits - np.max(logits, axis=1, keepdims=True))
    return p / p.sum(axis=1, keepdims=True)


def margin_residual(logits, labels):
    """Euclidean projection onto all true-label unit-margin halfspaces, per row."""
    ids = np.arange(len(labels))
    shifted = logits.copy()
    y = shifted[ids, labels] - 1
    shifted[ids, labels] = -np.inf
    rivals = np.sort(shifted, axis=1)[:, -1:0:-1]
    prefix = np.cumsum(np.column_stack((y, rivals)), axis=1)
    level = (prefix / np.arange(1, logits.shape[1] + 1)).max(axis=1)
    projected = np.minimum(logits, level[:, None])
    projected[ids, labels] = level + 1
    return projected - logits


def shard(x, labels, prior, arm):
    """Each client uses one common prior. Contributions exclude the shared penalty."""
    logits = x @ prior
    if arm in ("ce_bound", "ce_guard"):
        return .5 * x.T @ x, x.T @ (np.eye(prior.shape[1])[labels] - softmax(logits))
    if arm == "onehot":
        residual = np.eye(prior.shape[1])[labels] - logits
    else:
        residual = margin_residual(logits, labels)
    return x.T @ x, x.T @ residual


def gap_bound(g):
    return .5 * np.sum(g * g)


def optimize(arm, d, a, b, x, labels, prior):
    """Warm-start all iterative arms. Return candidate, update count and error bound."""
    if arm in ("margin", "margin_latest", "onehot", "ce_bound"):
        d = np.linalg.solve(a, b)
        return d, 1, gap_bound(a @ d - b)
    if arm == "ce_agd":
        target = np.eye(prior.shape[1])[labels]

        def gradient(w):
            return x.T @ (softmax(x @ (prior + w)) - target) + w

        a = .5 * x.T @ x + np.eye(x.shape[1])
    else:
        # Exact affine VJP for the cumulative squared error, with replay
        # compressed into the same sufficient statistics as the direct edit.
        def gradient(w):
            return a @ w - b

    if arm.endswith("_agd"):
        lip = np.linalg.eigvalsh(a)[-1]
        beta = (np.sqrt(lip) - 1) / (np.sqrt(lip) + 1)
        previous = d
    elif arm == "margin_adam":
        m = v = 0.
    elif arm != "margin_cg":
        raise ValueError(arm)
    for t in range(LIMIT + 1):
        g = gradient(d)
        bound = gap_bound(g)
        if bound <= TOL or t == LIMIT:
            return d, t, bound
        if arm.endswith("_agd"):
            new = d - g / lip
            d, previous = new + beta * (new - previous), new
        elif arm == "margin_adam":
            m = .9*m + .1*g
            v = .999*v + .001*g*g
            d = d - .03*(m/(1 - .9**(t+1))) / (np.sqrt(v/(1 - .999**(t+1))) + 1e-8)
        else:
            norm = np.sum(g*g)
            p = -g if t == 0 else -g + (norm / prev_norm)*p
            d = d + (norm / np.sum(p * (a @ p))) * p
            prev_norm = norm


def guarded(a, components):
    """Pick a common descent direction, then certify each local quadratic."""
    grams, rhs = (np.stack(part) for part in zip(*components))
    grams = grams + np.eye(len(a)) / len(grams)
    b = rhs.reshape(len(rhs), -1)
    # Unit vectors in the metric induced by the pooled inverse curvature.
    solves = np.linalg.solve(a, rhs.transpose(1, 0, 2).reshape(len(a), -1))
    u = solves.reshape(len(a), len(rhs), -1).transpose(1, 0, 2).reshape(len(rhs), -1)
    scale = np.sqrt(np.maximum(0., (b*u).sum(axis=1)))
    if np.any(scale < 1e-14):
        return np.zeros_like(rhs[0])
    kernel = (b @ u.T) / np.outer(scale, scale)
    weights = np.ones(len(b)) / len(b)
    for _ in range(32):
        inner = kernel @ weights
        i = inner.argmin()
        norm2 = weights @ inner
        gap = norm2 - inner[i]
        if gap <= 1e-12:
            break
        step = min(1., gap / (norm2 + kernel[i, i] - 2*inner[i]))
        weights *= 1-step
        weights[i] += step
    d = ((weights/scale) @ u).reshape(rhs[0].shape)
    gain = b @ d.ravel()
    cost = ((grams @ d) * d).sum(axis=(1, 2))
    if np.any(gain <= 0) or np.any(cost <= 0):
        return np.zeros_like(d)
    alpha = min(gain.sum()/cost.sum(), .999*min(2*gain/cost))
    return alpha*d


def ce_sum(x, y, prior, d):
    logits = x @ (prior + d)
    logits -= logits.max(axis=1, keepdims=True)
    return float(np.log(np.exp(logits).sum(axis=1)).sum()
                 - logits[np.arange(len(y)), y].sum() + .5*np.sum(d*d))


def race(name, prior, batches):
    """Same real CE target for all arms. Include target checks in the cost."""
    a, b = np.eye(prior.shape[0]), np.zeros_like(prior)
    d = np.zeros_like(prior)
    updates, gains = [], []
    for t, (rows, labels) in enumerate(batches):
        x, y = (np.concatenate(xs) for xs in zip(*batches[:t+1]))
        zero = np.zeros_like(prior)
        initial = ce_sum(x, y, prior, zero)
        target = initial - GAIN * len(x)
        if name == "direct":
            gram, rhs = shard(rows, labels, prior, "ce_bound")
            a += gram
            b += rhs
            d = np.linalg.solve(a, b)
            cost = ce_sum(x, y, prior, d)
            updates.append(1 if cost <= target else None)
        else:
            if name == "agd_cold":
                d = zero
            cost = initial if t == 0 or name == "agd_cold" else ce_sum(x, y, prior, d)
            steps = 0
            if cost > target:
                previous = d
                onehot = np.eye(prior.shape[1])[y]
                if name != "cauchy_warm":
                    lip = 1 + .5 * np.linalg.eigvalsh(x.T @ x)[-1]
                    beta = (np.sqrt(lip) - 1) / (np.sqrt(lip) + 1)
                while steps < LIMIT and cost > target:
                    grad = x.T @ (softmax(x @ (prior + d)) - onehot) + d
                    if name == "cauchy_warm":
                        size = np.sum(grad*grad)
                        if size == 0:
                            break
                        alpha = size/(size + .5*np.sum((x @ grad)**2))
                        d = d - alpha*grad
                    else:
                        new = d - grad/lip
                        d, previous = new + beta*(new-previous), new
                    steps += 1
                    cost = ce_sum(x, y, prior, d)
            updates.append(steps if cost <= target else None)
        gains.append((initial-cost)/len(x))
    return {"steps": updates, "achieved_gain": gains, "wall_us": []}


def stream(arm, prior, batches):
    a, b = np.eye(prior.shape[0]), np.zeros_like(prior)
    d = np.zeros_like(prior)
    trace, components = [], []
    for t, (x, labels) in enumerate(batches):
        if arm == "ce_agd":
            x, labels = (np.concatenate(xs) for xs in zip(*batches[:t+1]))
        else:
            gram, rhs = shard(x, labels, prior, arm)
            if arm == "margin_latest":
                a, b = np.eye(prior.shape[0]) + gram, rhs
            else:
                a += gram
                b += rhs
        if arm == "ce_guard":
            components.append((gram, rhs))
            d = guarded(a, components)
            # The guard is a feasibility check, not an unconstrained optimizer.
            bound, steps = gap_bound(a @ d - b), 1
        else:
            d, steps, bound = optimize(arm, d, a, b, x, labels, prior)
        if not np.isfinite(bound) or not np.isfinite(d).all():
            raise ArithmeticError("non-finite readout")
        trace.append((d, steps, float(bound)))
    return trace


def evaluate(trace, prior, batches, development, pairs):
    dx, dy = development
    hits = []
    counts = []
    objectives = []
    dev_ce, regressions = [], []
    for t, (d, _, _) in enumerate(trace):
        x, y = (np.concatenate(xs) for xs in zip(*batches[:t+1]))
        regressions.append(int(sum(
            ce_sum(bx, by, prior, d) - .5*(t/(t+1))*np.sum(d*d)
            > ce_sum(bx, by, prior, np.zeros_like(d)) + 1e-10
            for bx, by in batches[:t+1]
        )))
        logits = x @ (prior + d)
        objectives.append(float(-np.log(softmax(logits)[np.arange(len(y)), y]).sum()
                                + .5 * np.sum(d*d)))
        out = dx @ (prior + d)
        correct = out.argmax(axis=1) == dy
        counts.append(int(correct.sum()))
        hits.append([float(correct[np.isin(dy, pair)].mean()) for pair in pairs])
        dev_ce.append(float(-np.log(softmax(out)[np.arange(len(dy)), dy]).mean()))
    initial = (dx @ prior).argmax(axis=1) == dy
    forgetting = [max(row[j] for row in hits[j:]) - hits[-1][j] for j in range(4)]
    return {
        "steps": [r[1] for r in trace], "gap_bounds": [r[2] for r in trace],
        "fit_regularized_ce": objectives, "dev_ce": dev_ce, "dev_correct": counts,
        "pair_acc": hits, "fit_shard_regressions": regressions,
        "forgetting": float(np.mean(forgetting)),
        "gained": int(np.sum(correct & ~initial)), "lost": int(np.sum(initial & ~correct)),
        "nonzero_edits": sum(int(np.any(r[0])) for r in trace),
        "all_converged": all(r[2] <= TOL for r in trace),
    }


def benchmark(raw):
    prior, (x, labels), dev = load_archive(raw)
    trials = []
    for seed in SEEDS:
        pairs = np.random.default_rng(seed).permutation(10).reshape(5, 2)
        masks = [np.isin(labels, pair) for pair in pairs]
        batches = [(x[m], labels[m]) for m in masks]
        results = {}
        for arm in ARMS:
            trace = stream(arm, prior, batches)
            scores = evaluate(trace, prior, batches, dev, pairs)
            scores["wall_us"] = []
            results[arm] = scores
        races = {name: race(name, prior, batches) for name in RACE}
        rng = np.random.default_rng(5000 + seed)
        for _ in range(REPEATS):
            for arm in rng.permutation(ARMS + RACE).tolist():
                start = time.perf_counter_ns()
                if arm in RACE:
                    race(arm, prior, batches)
                    elapsed = time.perf_counter_ns() - start
                    races[arm]["wall_us"].append(elapsed / 1000)
                else:
                    stream(arm, prior, batches)
                    elapsed = time.perf_counter_ns() - start
                    results[arm]["wall_us"].append(elapsed / 1000)
        trials.append({
            "seed": seed, "pairs": pairs.tolist(), "ce_race": races,
            "rank_first": int(np.linalg.matrix_rank(batches[0][0])), "arms": results,
        })
    summary = {}
    for arm in ARMS:
        rows = [tr["arms"][arm] for tr in trials]
        times = np.array([np.median(row["wall_us"]) for row in rows])
        valid = [tr["arms"][arm]["all_converged"] and tr["arms"]["margin"]["all_converged"]
                 for tr in trials]
        ratios = times / np.array([np.median(tr["arms"]["margin"]["wall_us"]) for tr in trials])
        summary[arm] = {
            "converged_streams": sum(row["all_converged"] for row in rows)
                if arm != "ce_guard" else None,
            "fit_shard_regressions": sum(sum(row["fit_shard_regressions"]) for row in rows),
            "median_wall_us": float(np.median(times)),
            "paired_ratio_to_margin": float(np.median(ratios[valid]))
                if arm.startswith("margin_") and arm != "margin_latest" and any(valid) else None,
            "mean_forgetting": float(np.mean([row["forgetting"] for row in rows])),
            "mean_final_dev_correct": float(np.mean([row["dev_correct"][-1] for row in rows])),
            "mean_final_dev_ce": float(np.mean([row["dev_ce"][-1] for row in rows])),
            "mean_final_fit_regularized_ce": float(np.mean([row["fit_regularized_ce"][-1] for row in rows])),
            "min_intermediate_dev_correct": min(min(row["dev_correct"][:-1]) for row in rows),
        }
    race_summary = {}
    for arm in RACE:
        rows = [tr["ce_race"][arm] for tr in trials]
        valid = [None not in row["steps"] and None not in tr["ce_race"]["direct"]["steps"]
                 for row, tr in zip(rows, trials)]
        wall = np.array([np.median(row["wall_us"]) for row in rows])
        ratios = wall / np.array([np.median(tr["ce_race"]["direct"]["wall_us"]) for tr in trials])
        race_summary[arm] = {
            "passed_streams": sum(None not in row["steps"] for row in rows),
            "paired_streams": sum(valid),
            "median_wall_us": float(np.median(wall)),
            "ratio_to_direct_paired": float(np.median(ratios[valid])) if any(valid) else None,
        }
    return {
        "ce_gain_per_row": GAIN, "ce_race_summary": race_summary,
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "archive_sha256": SHA, "numpy": np.__version__, "python": platform.python_version(),
        "cpu_arch": platform.machine(), "blas": [
            {k: p[k] for k in ("internal_api", "version", "num_threads")} for p in threadpool_info()
        ],
        "gap_tolerance": TOL, "limit": LIMIT, "repeats": REPEATS,
        "prior_dev_ce": ce_sum(*dev, prior, np.zeros_like(prior)) / len(dev[0]),
        "prior_dev_correct": int(np.sum((dev[0] @ prior).argmax(axis=1) == dev[1])),
        "summary": summary, "trials": trials,
    }


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        data = sys.stdin.buffer.read() if sys.argv[1:] == ["-"] else ARCHIVE.read_bytes()
        result = benchmark(data)
        print(json.dumps(result, allow_nan=False, separators=(",", ":")))
