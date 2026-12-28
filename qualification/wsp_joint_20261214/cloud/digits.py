"""Matched support comparison of analytic output editing and retraining.

Inputs are the bundled public sklearn digits only. No model or data leaves the process.
See README.md for the objectives, benchmark limitations and source references.
"""
import os
for k in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[k] = "1"

import gzip
import hashlib
import itertools
import json
from pathlib import Path
import time

import numpy as np
import sklearn
from sklearn.datasets import load_digits

NCLASS = 10
SEEDS = list(range(19100, 19110))
SPLIT = 19190
DOSES = (.125, .25, .5, .75, 1., 1.25, 1.5, 2.)
STEPS = (1, 2, 4, 8, 16, 32, 64, 128)
DATA_SHA = "87ff0c9e40dc7e2c0e34e7257799c2e3f3aec1a016363bb11cad869ec428a826"


def split():
    x, y = load_digits(return_X_y=True)
    digest = hashlib.sha256(x.astype("u1").tobytes() + y.astype("u1").tobytes())
    assert digest.hexdigest() == DATA_SHA
    rng = np.random.default_rng(SPLIT)
    ix = [rng.permutation(np.flatnonzero(y == i)) for i in range(NCLASS)]
    out = []
    for a, b in [(0, 40), (40, 64), (64, 76), (76, None)]:
        j = np.concatenate([k[a:b] for k in ix])
        out.append((x[j] / 16., y[j]))
    assert sum(len(i[1]) for i in out) == len(y)
    return out


def augment(x):
    return np.column_stack((x, np.ones(len(x))))


def forward(model, x):
    h = augment(np.maximum(0., augment(x) @ model[0]))
    return h, h @ model[1]


def scores(model, data):
    x, y = data
    _, z = forward(model, x)
    pred = z.argmax(1)
    nll = (np.logaddexp.reduce(z, 1) - z[np.arange(len(y)), y]).mean()
    return np.bincount(y, weights=pred == y, minlength=NCLASS).astype(int), float(nll)


def adam(model, data, lr, steps, depth):
    x, y = data
    p = [w.copy() for w in model]
    m, v = [np.zeros_like(w) for w in p], [np.zeros_like(w) for w in p]
    for t in range(1, steps[-1] + 1):
        h, z = forward(p, x)
        g = np.exp(z - z.max(1, keepdims=True))
        g /= g.sum(1, keepdims=True)
        g[np.arange(len(g)), y] -= 1.
        g /= len(y)
        d = [None, h.T @ g]
        if depth == 2:
            d[0] = augment(x).T @ ((g @ p[1][:-1].T) * (h[:, :-1] > 0))
        for i in range(2 - depth, 2):
            m[i] = .9 * m[i] + .1 * d[i]
            v[i] = .999 * v[i] + .001 * d[i]**2
            p[i] -= lr * (m[i] / (1 - .9**t)) / (np.sqrt(v[i] / (1 - .999**t)) + 1e-8)
        if t in steps:
            yield t, tuple(w.copy() for w in p)


def train(train_set, seed, shortage=False):
    x, y = train_set
    if shortage:
        keep = y != seed % NCLASS
        keep[np.flatnonzero(~keep)[:2]] = True
        x, y = x[keep], y[keep]
    rng = np.random.default_rng(seed)
    init = (rng.normal(size=(65, 48)) * np.sqrt(2. / 64),
            rng.normal(size=(49, NCLASS)) * np.sqrt(2. / 48))
    return next(adam(init, (x, y), .02, (100,), 2))[1]


def swap(model, pair):
    w, v = model
    r = v.copy()
    i, j = pair
    r[:, [i, j]] = v[:, [j, i]]
    return w, r


def analytic(model, repair, seed):
    """Return support-limited edit proposals. This function does not see truth about the fault."""
    x, y = repair
    w, v = model
    h, z = forward(model, x)
    pred = z.argmax(1)
    confusion = np.zeros((NCLASS, NCLASS), dtype=int)
    np.add.at(confusion, (y, pred), 1)
    target = int(np.argmin(confusion.diagonal()))
    pair = max(itertools.combinations(range(NCLASS), 2),
               key=lambda ij: confusion[ij] + confusion[ij[::-1]]
               - confusion[ij[0], ij[0]] - confusion[ij[1], ij[1]])
    yield "pair", [(1., swap(model, pair))]
    norm_pair = sorted(range(NCLASS), key=lambda k: np.linalg.norm(v[:, k]))[:2]
    yield "norm_pair", [(1., swap(model, norm_pair))]
    bias = np.zeros_like(v)
    bias[-1, target] = 8.
    yield "bias", [(a, (w, v + a * bias)) for a in DOSES]
    # Minimum binary true-vs-runner-up correction to margin 2, then
    # soft-preserve all examples already exceeding that margin.
    row = np.arange(len(y))
    other = z.copy()
    other[row, y] = -np.inf
    wrong = other.argmax(1)
    r = np.maximum(0., 2 + z[row, wrong] - z[row, y]) / 2
    residual = np.zeros_like(z)
    residual[row, y], residual[row, wrong] = r, -r
    for name, use_bias, protection in [("ridge", True, 1.), ("protected", True, 8.),
                                        ("no_bias", False, 1.)]:
        q = h if use_bias else h[:, :-1]
        weights = np.where(r > 0, 1., protection)
        g = q.T @ (weights[:, None] * q)
        b = q.T @ residual
        lhs = g + .05 * np.trace(g) / len(g) * np.eye(len(g))
        d = np.linalg.solve(lhs, b)
        assert np.linalg.norm(lhs @ d - b) <= 1e-8 * (1 + np.linalg.norm(b))
        if not use_bias:
            d = np.vstack((d, np.zeros(NCLASS)))
        yield name, [(a, (w, v + a*d)) for a in DOSES]
        if name == "ridge":
            noise = np.random.default_rng(10000 + seed).normal(size=d.shape)
            noise *= np.linalg.norm(d) / np.linalg.norm(noise)
            yield "random", [(a, (w, v + a*noise)) for a in DOSES]


def select(source, candidates, valid, protected=True):
    b, nll = scores(source, valid)
    best = ((int(b.sum()), -nll, 0), 0., source)
    for dose, model in candidates:
        s, ce = scores(model, valid)
        # Strict selection. Gain >=1 example, no class loses >1 of 24 and
        # aggregate cross entropy must not rise.
        if s.sum() > b.sum() and (not protected or ((s - b).min() >= -1 and ce <= nll)):
            key = (int(s.sum()), -ce, -dose)
            if key > best[0]:
                best = key, dose, model
    return best[1:]


def compare(source, repair, valid, test, seed):
    t = time.perf_counter()
    before = [a.tobytes() for a in source]
    methods = dict(analytic(source, repair, seed))
    methods["head_adam"] = list(adam(source, repair, .01, STEPS, 1))
    methods["full_adam"] = list(adam(source, repair, .01, STEPS, 2))
    # Sensitivity analysis after the first CPU pilot. Reallocate the same
    # eight validation queries across four learning rates. Compare to
    # unconstrained validation as well as strict selection.
    for key, depth in [("head", 1), ("full", 2)]:
        grid = []
        for i, lr in enumerate([.001, .003, .01, .03]):
            for step, model in adam(source, repair, lr, (32, 256), depth):
                grid.append((1000*i + step, model))
        methods[key + "_grid"] = grid
    choices = {k: select(source, c, valid) for k, c in methods.items()}
    choices.update({"ungated_" + k: select(source, c, valid, False) for k, c in methods.items()})
    elapsed = time.perf_counter() - t
    # Held-out evaluation begins only after all hyperparameters are chosen.
    b, nll = scores(source, test)
    rows = {}
    for name, (dose, p) in choices.items():
        f, loss = scores(p, test)
        delta = int(f.sum() - b.sum())
        worst = int((f - b).min())
        rows[name] = dict(dose=dose, delta=delta, worst=worst, nll=loss,
                          words=sum(int((a != q).sum()) for a, q in zip(source, p)),
                          passed=bool(delta > 0 and worst >= -2 and loss <= nll))
    assert all(a.tobytes() == old for a, old in zip(source, before))
    return dict(seed=seed, hits=int(b.sum()), nll=nll, metrics=rows, wall=elapsed)


def summary(results):
    report = {}
    for name, records in results.items():
        report[name] = r = {}
        r["base_accuracy_pct"] = sum(x["hits"] for x in records) / (4 * len(records))
        r["base_nll"] = np.mean([x["nll"] for x in records])
        for method in records[0]["metrics"]:
            xs = [x["metrics"][method] for x in records]
            r[method] = dict(selected=sum(int(x["dose"] > 0) for x in xs),
                             passed=sum(int(x["passed"]) for x in xs),
                             worse=sum(int(x["delta"] < 0) for x in xs),
                             mean_pp=float(np.mean([x["delta"] for x in xs]) / 4),
                             worst_class_pp=min(x["worst"] for x in xs) * 2.5,
                             mean_nll=float(np.mean([x["nll"] for x in xs])),
                             mean_changed=float(np.mean([x["words"] for x in xs])))
    return report


def run():
    test, valid, repair, train_set = split()
    results = {"intact": [], "pair_swapped": [], "scarcity": []}
    for seed in SEEDS:
        base = train(train_set, seed)
        i, j = seed % 10, (seed + 3) % 10
        swapped = swap(base, (i, j))
        assert swap(swapped, (i, j))[1].tobytes() == base[1].tobytes()
        for k, p in [("intact", base), ("pair_swapped", swapped),
                     ("scarcity", train(train_set, seed, True))]:
            results[k].append(compare(p, repair, valid, test, seed))
    out = dict(schema="digits-wsp-v2", data=DATA_SHA, split=SPLIT, numpy=np.__version__,
               sklearn=sklearn.__version__, records=results, summary=summary(results))
    Path("digits.json.gz").write_bytes(gzip.compress(json.dumps(out, allow_nan=False).encode(), mtime=0))
    print(json.dumps(out["summary"], indent=2))


if __name__ == "__main__":
    run()
