"""Train with local sufficient statistics. The scorer is a separate entry point."""

from fractions import Fraction
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import sys

import numpy as np

from prefix import BASE, BINS, DOMAINS, EDGES, HERE, TEACHERS, WIDTH, load, require

ALL = tuple(range(len(EDGES)))
Q = 1 << 24


def columns(edges):
    require(tuple(sorted(set(edges))) == edges and set(edges) <= set(ALL), "bad edge order")
    return np.array([*range(BASE), *(BASE + e*BINS + j for e in edges for j in range(BINS))])


def stats(x, y, actions):
    require(x.ndim == 2 and x.shape[0] == len(y) and x.shape[1] == WIDTH, "shape")
    require(x.dtype == np.uint8 and np.all(x <= 1) and len(x) < 2**31, "binary batch")
    require(0 < actions <= 16 and np.all((y >= 0) & (y < actions)), "label")
    # Sums of binary products are exactly representable in binary64 at these sizes.
    a = x.astype(np.float64)
    return (a.T @ a).astype(np.int64), (a.T @ np.eye(actions)[y]).astype(np.int64)


def fit(pair, edges):
    gram, rhs = pair
    c = columns(edges)
    g = gram[np.ix_(c, c)] + 4.0 * np.eye(len(c))
    b = rhs[c]
    weights = np.linalg.solve(g, b)
    require(np.isfinite(weights).all() and np.max(np.abs(g @ weights - b)) < 1e-7, "solve")
    scaled = np.rint(weights * Q)
    require(np.max(np.abs(scaled)) <= 8*Q, "coefficient")
    return scaled.astype("<i8")


def predict(x, edges, weights):
    c = columns(edges)
    require(weights.shape[0] == len(c) and weights.dtype == np.dtype("<i8"), "profile")
    require(np.all((weights <= 8*Q) & (weights >= -8*Q)), "coefficient")
    # Bounded integer scores are exact even in a double BLAS product, including ties.
    scores = x[:, c].astype(float) @ weights.astype(float)
    require(np.max(np.abs(scores)) <= 8*Q, "output")
    return scores.argmax(axis=1)


def accuracy(panel, prediction):
    ids = panel.source * 10000 + panel.group
    hits = np.bincount(ids[prediction == panel.y], minlength=ids.max()+1)
    total = np.bincount(ids)
    # All source-task cells must be present, so this is also a two-level equal mean.
    groups = np.flatnonzero(total)
    require(len(groups) == len(set(panel.source))*len(set(panel.group)), "coverage")
    return sum(Fraction(int(hits[i]), int(total[i])) for i in groups)/len(groups)


def key(edges, source=None):
    if source is not None:
        return "single_" + TEACHERS[source]
    return "edge_" + "_".join(map(str, edges)) if edges else "shared"


def all_edges(k):
    return tuple(combinations(ALL, k))


def splits(panel, target):
    others = panel.source != target
    train = panel.subset(others & (panel.phase == "train") & panel.success)
    dev = panel.subset(others & (panel.phase == "dev"))
    require(not set(train.group) & set(dev.group), "overlap")
    require(set(train.source) == set(dev.source) == set(range(4)) - {target}, "source")
    return train, dev


def train_fold(panel, target):
    train, dev = splits(panel, target)
    parts = {}
    for s in sorted(set(train.source)):
        x = train.subset(train.source == s)
        parts[int(s)] = stats(x.x, x.y, x.actions)
    pooled = tuple(sum(p) for p in zip(*parts.values(), strict=True))
    require(all(np.array_equal(a, b) for a, b in
                zip(pooled, stats(train.x, train.y, train.actions), strict=True)), "merge")
    models, scores = {}, {}

    def add(edges, source=None):
        name = key(edges, source)
        if name not in models:
            w = fit(pooled if source is None else parts[source], edges)
            models[name] = w
            scores[name] = accuracy(dev, predict(dev.x, edges, w))
        return scores[name]

    add(())
    add(ALL)
    single = max(parts, key=lambda s: add((), s))
    selected, order = (), []
    for _ in range(2):
        candidates = [tuple(sorted((*selected, i))) for i in ALL if i not in selected]
        best = max(candidates, key=add)
        if add(best) <= add(selected):
            break
        order.append(next(iter(set(best) - set(selected))))
        selected = best
    for e in all_edges(len(selected)):
        add(e)
    for i in selected:
        add(tuple(e for e in selected if e != i))
    desc = {
        "train_rows": len(train.y), "dev_rows": len(dev.y),
        "train_groups": len(set(train.group)), "dev_groups": len(set(dev.group)),
        "best_single": key((), single), "selected": list(selected), "order": order,
        "dev_scores": {n: str(s) for n, s in scores.items()},
        "models": {n: sha256(w.tobytes()).hexdigest() for n, w in models.items()},
    }
    return desc, models


def code_hashes():
    return {p: sha256((HERE/p).read_bytes()).hexdigest()
            for p in ("prefix.py", "routes.py", "sources.json", "PROTOCOL.md")}


def train(folder, storage, output):
    state = {"code": code_hashes(), "edges": EDGES, "folds": {}}
    Path(storage).mkdir(exist_ok=False)
    for d in DOMAINS:
        panel = load(folder, d)
        for j, source in enumerate(TEACHERS):
            desc, models = train_fold(panel, j)
            name = d + "_" + source
            np.savez(Path(storage) / (name + ".npz"), **models)
            state["folds"][name] = desc
            print(name, desc["train_rows"], desc["order"], desc["best_single"], flush=True)
    with open(output, "x") as f:
        json.dump(state, f, sort_keys=True, separators=(",", ":"))
        f.write("\n")


if __name__ == "__main__":
    train(*sys.argv[1:])
