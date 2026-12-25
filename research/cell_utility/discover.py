"""Greedy Cell splits and grouped pruning on the two teachers' training tasks."""

import json
import os

import numpy as np

from moments import matrix, quantize, solve
from prefix import ACTIONS, DOMAINS, root, rows, split

TEACHERS = ("gpt", "claude")
PRICES = (0.0, 0.005, 0.02)
PRIMARY = 0.005


def training(archive, domain):
    data = []
    first_tasks = None
    for teacher in TEACHERS:
        tasks, subset = rows(archive, domain, teacher, training=True)
        if first_tasks is not None and tasks != first_tasks:
            raise ValueError("teacher task universe mismatch")
        first_tasks = tasks
        allowed = set(split(tasks)[0])
        if any(s.source not in allowed or not s.success for s in subset):
            raise ValueError("training boundary")
        data.extend(subset)
    return data


def arrays(domain, steps):
    if not steps or len({s.sample for s in steps}) != len(steps):
        raise ValueError("missing or repeated rows")
    if any(not s.success or s.teacher not in TEACHERS for s in steps):
        raise ValueError("expected successful training teachers")
    x, y = matrix(steps, len(ACTIONS[domain]))
    if x.shape[1] != 65 or not np.isin(x, [0, 1]).all():
        raise ValueError("binary schema")
    return x.astype(float), y.astype(float), np.asarray([s.source for s in steps])


def folds(groups, count):
    _, codes = np.unique(groups, return_inverse=True)
    if len(set(codes)) < count:
        raise ValueError("not enough distinct tasks")
    for k in range(count):
        test = (codes % count) == k
        yield ~test, test


def fit_path(x, y, groups, features, cost):
    """Keep every prefix of the greedy split path, including its single-cell root."""
    def fit_leaf(gram, rhs):
        cost["solves"] += 1
        w = solve(gram, rhs)
        return w, float((rhs * w).sum())

    weights, gain = fit_leaf(x.T @ x, x.T @ y)
    leaves = [(np.arange(len(x)), weights, gain)]
    gates, path, cache = [], [], {}
    while True:
        path.append({"gates": gates.copy(), "weights": [quantize(w) for _, w, _ in leaves]})
        if len(leaves) == 4:
            break
        best, best_gain = None, 0.0
        for leaf, (idx, _, old) in enumerate(leaves):
            if leaf in cache:
                gain, proposal = cache[leaf]
                if gain > best_gain + 1e-10:
                    best, best_gain = proposal, gain
                continue
            local_gain, proposal = 0.0, None
            a, b = x[idx], y[idx]
            gram, rhs = a.T @ a, a.T @ b
            for j in features:
                one = a[:, j] == 1
                if min(one.sum(), (~one).sum()) < 12:
                    continue
                if min(len(np.unique(groups[idx[flag]])) for flag in (one, ~one)) < 4:
                    continue
                sub = a[one]
                gram1, rhs1 = sub.T @ sub, sub.T @ b[one]
                left = (idx[~one], *fit_leaf(gram - gram1, rhs - rhs1))
                right = (idx[one], *fit_leaf(gram1, rhs1))
                gain = left[2] + right[2] - old
                if gain > local_gain + 1e-10:
                    proposal, local_gain = (leaf, j, left, right), gain
            cache[leaf] = local_gain, proposal
            if local_gain > best_gain + 1e-10:
                best, best_gain = proposal, local_gain
        if best is None:
            break
        leaf, j, left, right = best
        # Unchanged leaves see the same targets and the objective is separable.
        del cache[leaf]
        leaves[leaf] = left
        leaves.append(right)
        gates.append([leaf, j])
    return path


def dispatch(gates, x):
    leaf = np.zeros(len(x), dtype=int)
    checks = 0
    for child, (parent, column) in enumerate(gates, start=1):
        eligible = np.flatnonzero(leaf == parent)
        leaf[eligible[x[eligible, column] == 1]] = child
        checks += len(eligible)
    return leaf, checks


def predict(model, x):
    """Return a unique action index or -1 for abstention. No execution authority."""
    x = np.asarray(x)
    scalar = x.ndim == 1
    x = np.atleast_2d(x)
    if x.ndim != 2 or x.shape[1] != 64 or not np.isin(x, [0, 1]).all():
        raise ValueError("expected 64 binary features")
    target, _ = dispatch(model["gates"], x)
    full = np.column_stack((x, np.ones(len(x)))).astype(np.int64)
    result = np.full(len(x), -1)
    for leaf, weight in enumerate(model["weights"]):
        ids = np.flatnonzero(target == leaf)
        values = full[ids] @ np.array(weight, dtype=np.int64).T
        unique = (values == values.max(axis=1, keepdims=True)).sum(axis=1) == 1
        result[ids[unique]] = values[unique].argmax(axis=1)
    return int(result[0]) if scalar else result


def measure(model, x, y, groups):
    predicted = predict(model, x[:, :64])
    _, codes = np.unique(groups, return_inverse=True)
    correct = predicted == y.argmax(axis=1)
    counts = np.bincount(codes)
    return np.bincount(codes, weights=correct) / counts, int((predicted < 0).sum())


def choose(means, fee):
    return int(np.argmax(means - fee * np.arange(len(means))))


def select(x, y, groups, features):
    cost = {"solves": 0}
    scores = []
    for train, valid in folds(groups, 3):
        path = fit_path(x[train], y[train], groups[train], features, cost)
        scores.append(np.array([measure(model, x[valid], y[valid], groups[valid])[0] for model in path]))
    path = fit_path(x, y, groups, features, cost)
    width = min(len(path), *(len(s) for s in scores))
    means = np.concatenate([s[:width] for s in scores], axis=1).mean(axis=1)
    return path[:width], means, cost


def freeze(domain, steps):
    """Fit using successful training Steps only. Caller owns the task split."""
    path, means, _ = select(*arrays(domain, steps), range(64))
    return path[choose(means, PRIMARY)]


def manual(x, y):
    weights = []
    for branch in (0, 1):
        ids = x[:, 0] == branch
        z = x[ids]
        weights.append(quantize(solve(z.T @ z, z.T @ y[ids])))
    return {"gates": [[0, 0]], "weights": weights}


def study(domain, steps):
    x, y, groups = arrays(domain, steps)
    reports, values = [], {}
    for train, valid in folds(groups, 4):
        a, b, g = x[train], y[train], groups[train]
        path, means, cost = select(a, b, g, range(64))
        reduced, reduced_means, reduced_cost = select(a, b, g, range(1, 64))
        cues, cue_means, cue_cost = select(a, b, g, range(40, 64))
        candidates = {"pooled": path[0], "speaker": manual(a, b),
                      "gate_only_user_cues": cues[choose(cue_means, PRIMARY)],
                      "gate_excludes_speaker": reduced[choose(reduced_means, PRIMARY)]}
        for fee in PRICES:
            candidates[str(fee)] = path[choose(means, fee)]
        fold = {"training_tasks": len(set(g)), "validation_tasks": len(set(groups[valid])),
                "fit_solves": cost["solves"], "excluded_solves": reduced_cost["solves"],
                "cue_solves": cue_cost["solves"],
                "inner_means": means.tolist(), "results": {}}
        for name, model in candidates.items():
            acc, ties = measure(model, x[valid], y[valid], groups[valid])
            _, tests = dispatch(model["gates"], x[valid])
            values.setdefault(name, []).extend(acc.tolist())
            fold["results"][name] = dict(gates=model["gates"], macro=float(acc.mean()),
                                         ties=ties, checks=tests, rows=int(valid.sum()))
        reports.append(fold)
    primary = np.array(values[str(PRIMARY)])
    metrics = {}
    for name, observations in values.items():
        delta = primary - observations
        metrics[name] = dict(macro=float(np.mean(observations)), primary_delta=float(delta.mean()),
                             wins=int(sum(delta > 0)), losses=int(sum(delta < 0)),
                             ties=int(sum(delta == 0)))
    final, means, cost = select(x, y, groups, range(64))
    chosen = final[choose(means, PRIMARY)]
    return dict(rows=len(x), tasks=len(set(groups)), outer=reports, metrics=metrics,
                frozen=dict(gates=chosen["gates"], model_digest=root(chosen), inner_means=means.tolist(),
                            head_bytes_i64=8 * 65 * y.shape[1] * len(chosen["weights"]), **cost))


if __name__ == "__main__":
    observed = {d: study(d, training(os.environ["TAU"], d)) for d in DOMAINS}
    print(json.dumps(observed, sort_keys=True, allow_nan=False, separators=(",", ":")))
