"""Matched task and speaker strata, same-objective online head comparison."""

import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import platform
from time import perf_counter_ns

import numpy as np
from threadpoolctl import threadpool_info, threadpool_limits

import moments
import prefix

INPUTS = "c0049ef0c9e8fe642d6bb9201d1dec87acbecdc1a7eea4b90c934f0cdd4584da"
SEEDS = (11, 29, 47, 71, 101, 127, 149, 173, 197, 223)
ARMS = ("gpt", "claude", "mixed", "routed")
METHODS = ("direct", "cg", "agd")
CAP = 1500
TOL = 1e-5
REPEATS = 3


def sample(gpt, claude, seed):
    """Same support and role mix, without replacement within each arm."""
    pools = []
    for teacher, rows in zip(ARMS[:2], (gpt, claude), strict=True):
        tasks = defaultdict(lambda: ([], []))
        if len({row.sample for row in rows}) != len(rows):
            raise ValueError("duplicate source observation")
        for row in rows:
            if row.teacher != teacher or not row.success:
                raise ValueError("invalid training row")
            tasks[row.source][row.x[0]].append(row)
        pools.append(tasks)
    shared = sorted(pools[0].keys() & pools[1].keys())
    if not shared:
        raise ValueError("no matched training tasks")
    rng = np.random.default_rng(seed)
    rng.shuffle(shared)
    batches = {arm: [] for arm in ARMS[:3]}
    for key in shared:
        for arm in batches:
            batches[arm].append([])
        for role in (0, 1):
            for arm, tasks in zip(ARMS[:2], pools, strict=True):
                group = tasks[key][role]
                if len(group) < 4:
                    raise ValueError("insufficient observations for fixed quota")
                take = [group[i] for i in rng.choice(len(group), 4, replace=False)]
                batches[arm][-1].extend(take)
                batches["mixed"][-1].extend(take[:2])
    batches["routed"] = batches["mixed"]
    return batches


def design(batches, classes, routed):
    """Form row blocks before timing. Never use evaluation rows for updates."""
    def channels(batch):
        if routed:
            return [[s for s in batch if s.x[0] == j] for j in (0, 1)]
        return [batch]

    return [[tuple(m.astype(float) for m in moments.matrix(rows, classes))
             for rows in channels(batch)] for batch in batches]


def solve(a, b, w, method, budget):
    """Strong convexity 4 gives a post-quantization gap bound ||AW-B||² / 8."""
    if method == "direct":
        w = np.linalg.solve(a, b)
        steps = 1
    else:
        if method == "agd":
            lip = np.linalg.eigvalsh(a)[-1]
            beta = (np.sqrt(lip)-2)/(np.sqrt(lip)+2)
            previous = w
        elif method != "cg":
            raise ValueError(method)
        for steps in range(CAP+1):
            g = a @ w - b
            norm = np.sum(g*g)
            if norm / 8 <= budget / 2 or steps == CAP:
                break
            if method == "agd":
                new = w - g/lip
                w, previous = new + beta*(new - previous), new
            else:
                p = -g if steps == 0 else -g + (norm/prev_norm)*p
                w = w + (norm / np.sum(p * (a @ p)))*p
                prev_norm = norm
    if not np.isfinite(w).all() or np.abs(w).max() > 8:
        raise ArithmeticError("unrepresentable readout")
    q = np.rint(w*prefix.Q).astype(np.int64)
    residual = a @ (q/prefix.Q) - b
    return q, steps, float(np.sum(residual*residual) / 8)


def sequence(blocks, method):
    """Every task prefix publishes a Q24 candidate. Iterates resume from those words."""
    width = blocks[0][0][0].shape[1]
    shape = (width, blocks[0][0][1].shape[1])
    grams = [4.*np.eye(width) for _ in blocks[0]]
    rhs = [np.zeros(shape) for _ in blocks[0]]
    q = [np.zeros(shape, dtype=np.int64) for _ in blocks[0]]
    failures = []
    max_gap = 0.
    updates = 0
    for index, block in enumerate(blocks):
        gap = 0.
        for j, (x, y) in enumerate(block):
            grams[j] += x.T @ x
            rhs[j] += x.T @ y
            q[j], steps, bound = solve(grams[j], rhs[j], q[j]/prefix.Q, method, TOL/len(q))
            updates += steps
            gap += bound
        max_gap = max(max_gap, gap)
        if gap > TOL:
            failures.append(index)
    return q, dict(max_gap=max_gap, failed_prefixes=failures, updates=updates)


def fit(domain, gpt, claude, seed):
    batches = sample(gpt, claude, seed)
    rng = np.random.default_rng(seed + 22_000)
    fits = {}
    for arm in rng.permutation(ARMS).tolist():
        blocks = design(batches[arm], len(prefix.ACTIONS[domain]), arm == "routed")
        models, results = {}, {}
        for method in METHODS:
            models[method], results[method] = sequence(blocks, method)
            results[method]["wall_ms"] = []
        for _ in range(REPEATS):
            for method in rng.permutation(METHODS).tolist():
                start = perf_counter_ns()
                q, stats = sequence(blocks, method)
                elapsed = perf_counter_ns() - start
                if any(not np.array_equal(a, b) for a, b in zip(q, models[method], strict=True)):
                    raise ArithmeticError("unstable deterministic rerun")
                if stats["failed_prefixes"] != results[method]["failed_prefixes"]:
                    raise ArithmeticError("different pass set")
                results[method]["wall_ms"].append(elapsed / 1e6)
        fits[arm] = models, results
    return len(batches["mixed"]), fits


def predict(q, x):
    if len(q) == 1:
        logits = x @ q[0]
    else:
        logits = np.where(x[:, :1] == 0, x @ q[0], x @ q[1])
    ties = (logits == logits.max(axis=1, keepdims=True)).sum(axis=1) != 1
    return np.where(ties, -1, logits.argmax(axis=1))


def evaluate(domain, evaluation, fits):
    x, y = moments.matrix(evaluation, len(prefix.ACTIONS[domain]))
    target = y.argmax(axis=1)
    groups = defaultdict(list)
    for i, row in enumerate(evaluation):
        groups[row.source].append(i)
    trials = []
    for seed, (n, arms) in fits.items():
        metrics = {}
        for arm, (models, report) in arms.items():
            reference = predict(models["direct"], x)
            metrics[arm] = {}
            for method in METHODS:
                pred = predict(models[method], x)
                macro = np.mean([np.mean(pred[g] == target[g]) for g in groups.values()])
                metrics[arm][method] = dict(
                    **report[method], task_macro=float(macro), ties=int((pred == -1).sum()),
                    disagreements_with_direct=int((pred != reference).sum()))
        trials.append(dict(seed=seed, train_tasks=n, arms=metrics))
    return dict(eval_tasks=len(groups), eval_rows=len(x), trials=trials)


def dist(values):
    return dict(mean=float(np.mean(values)), minimum=float(min(values)), maximum=float(max(values)))


def summarize(trials):
    scores = {}
    timings = {}
    contrasts = {}
    for arm in ARMS:
        sub = [r["arms"][arm] for r in trials]
        scores[arm] = np.array([m["direct"]["task_macro"] for m in sub])
        timings[arm] = {}
        for method in METHODS:
            times = [np.median(m[method]["wall_ms"]) for m in sub]
            paired = [t/np.median(m["direct"]["wall_ms"]) for t, m in zip(times, sub, strict=True)
                      if not m[method]["failed_prefixes"] and not m["direct"]["failed_prefixes"]]
            timings[arm][method] = dict(
                median_ms=float(np.median(times)), paired_sequences=len(paired),
                median_ratio_to_direct=float(np.median(paired)) if paired else None,
                missed_prefixes=sum(len(m[method]["failed_prefixes"]) for m in sub),
                max_gap=max(m[method]["max_gap"] for m in sub),
                disagreement_steps=sum(m[method]["disagreements_with_direct"] for m in sub),
                ties=sum(m[method]["ties"] for m in sub))
    for left, right in (("mixed", "gpt"), ("mixed", "claude"), ("routed", "mixed"),
                        ("routed", "gpt"), ("routed", "claude")):
        delta = scores[left]-scores[right]
        contrasts[f"{left}_minus_{right}"] = dict(
            **dist(delta), wins=int((delta>0).sum()), losses=int((delta<0).sum()))
    return dict(scores={k: dist(v) for k, v in scores.items()},
                contrasts=contrasts, timings=timings)


def run(archive):
    if prefix.root(prefix.PINS) != INPUTS:
        raise ValueError("different source manifest")
    # Finish every fit in both domains before opening either evaluation file.
    saved = {}
    for domain in prefix.DOMAINS:
        tasks, gpt = prefix.rows(archive, domain, "gpt", True)
        other, claude = prefix.rows(archive, domain, "claude", True)
        if other != tasks:
            raise ValueError("training inventories differ")
        saved[domain] = tasks, {seed: fit(domain, gpt, claude, seed) for seed in SEEDS}
    domains = {}
    for domain, (tasks, fits) in saved.items():
        other, evaluation = prefix.rows(archive, domain, "o4", False)
        if tasks != other or set(prefix.split(tasks)[1]) != {s.source for s in evaluation}:
            raise ValueError("different evaluation inventory")
        report = evaluate(domain, evaluation, fits)
        report["summary"] = summarize(report["trials"])
        domains[domain] = report
    return dict(inputs=INPUTS, source=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                python=platform.python_version(), numpy=np.__version__, machine=platform.machine(),
                threads=[{k: b[k] for k in ("internal_api", "num_threads", "version")}
                         for b in threadpool_info()],
                tolerance=TOL, limit=CAP, repeats=REPEATS, rows_per_stratum=4,
                post_hoc=True, domains=domains)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    with threadpool_limits(limits=1):
        print(json.dumps(run(parser.parse_args().archive), separators=(",", ":"), allow_nan=False))
