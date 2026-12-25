"""Controlled mod-3 fault-repair protocol. NumPy only. Run python3 reproduce.py."""
import os
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
import csv
import hashlib
from itertools import combinations
from math import comb
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
N = 16
EYE = np.eye(3)
BITS = ((np.arange(1 << N)[:, None] >> np.arange(N)) & 1).astype(float)
LABELS = BITS.sum(axis=1).astype(int) % 3
SHAPES = ((32, 17), (16, 33), (3, 17))
assert sum(np.prod(s) for s in SHAPES) == 1123


def flat(weights):
    return np.concatenate([w.ravel() for w in weights])


def unflat(vector):
    assert vector.size == 1123
    return [v.reshape(s) for v, s in zip(np.split(vector, [544, 1072]), SHAPES)]


def grouped(split=0):
    """Exact full-data gradient on groups of exchangeable input bits."""
    k, j = np.indices((split + 1, 17 - split)).reshape(2, -1)
    left = np.repeat((k / max(split, 1))[:, None], split, axis=1)
    right = np.repeat((j / (16 - split))[:, None], 16 - split, axis=1)
    weights = np.array([comb(split, a) * comb(16 - split, b)
                        for a, b in zip(k, j)], dtype=float) / 65536
    return np.column_stack((left, right)), (k + j) % 3, weights


def init(seed):
    rng = np.random.default_rng(seed)
    s = np.array([1.] * 16 + [-1.] * 16) / 4
    offsets = np.tile(np.arange(16) + .5, 2) + rng.normal(0, .12, 32)
    return [np.column_stack((np.repeat(s[:, None], 16, axis=1), -s * offsets)),
            rng.normal(0, .25, (16, 33)), rng.normal(0, .4, (3, 17))]


def forward(weights, x):
    u, v, w = weights
    a = np.maximum(x @ u[:, :-1].T + u[:, -1], 0)
    b = np.maximum(a @ v[:, :-1].T + v[:, -1], 0)
    return a, b, b @ w[:, :-1].T + w[:, -1]


def grad(weights, x, y, p):
    _, v, w = weights
    a, b, z = forward(weights, x)
    prob = np.exp(z - z.max(axis=1, keepdims=True))
    prob /= prob.sum(axis=1, keepdims=True)
    dz = (prob - EYE[y]) * np.asarray(p).reshape(-1, 1)
    db = dz @ w[:, :-1] * (b > 0)
    da = db @ v[:, :-1] * (a > 0)
    return [np.column_stack((d.T @ h, d.sum(axis=0)))
            for d, h in ((da, x), (db, a), (dz, b))]


def adam(weights, x, y, p, mask=(1, 1, 1), steps=3000):
    weights = [w.copy() for w in weights]
    m, v = [0] * 3, [0] * 3
    for t in range(1, steps + 1):
        for j, g in enumerate(grad(weights, x, y, p)):
            m[j] = .9 * m[j] + .1 * g
            v[j] = .999 * v[j] + .001 * g ** 2
            weights[j] -= .01 * mask[j] * (m[j] / (1 - .9 ** t)) / (
                np.sqrt(v[j] / (1 - .999 ** t)) + 1e-8)
    return weights


def fit(weights, diag, dense=False, full=False):
    data = grouped() if full else diag
    if dense:
        return adam(weights, *data)
    scores = np.abs(flat(grad(weights, *data)))
    coordinates = np.argsort(-scores, kind="stable")[:40]
    mask = unflat(np.isin(np.arange(1123), coordinates))
    if full:
        # Stable tie breaking leaves at most one partially selected row.
        cuts = np.where(np.any(np.diff(mask[0][:, :-1], axis=1), axis=0))[0] + 1
        assert cuts.size <= 1
        data = grouped(int(cuts[0]) if cuts.size else 0)
    fitted = adam(weights, *data, mask=mask)
    if full:
        x, y, p = data
        exact = grad(fitted, BITS, LABELS, 1 / 65536)
        np.testing.assert_allclose(flat(grad(fitted, x, y, p)), flat(exact),
                                   atol=1e-8, rtol=1e-7)
    return fitted


def proposals(weights, planting=False):
    u, v, w = weights
    for i in range(16):
        a = w.copy()
        a[:, i] *= -1
        yield "out", (u, v, a)
    for i in range(32):
        a = u.copy()
        a[i] *= -1
        yield "in", (a, v, w)
    for i, j in combinations(range(32), 2):
        a = u.copy()
        a[[i, j]] = a[[j, i]]
        yield "swap", (a, v, w)
    if planting:
        for i in range(32):
            a = u.copy()
            a[i, -1] = -32
            yield "dead", (a, v, w)
    else:
        # A linear unit whose maximum preactivation on the hypercube is
        # negative is dead. Search only the most negative such bias.
        i = np.argmin(u[:, -1])
        if u[i, -1] + np.maximum(u[i, :-1], 0).sum() < 0:
            for value in np.linspace(-8, 8, 321):
                a = u.copy()
                a[i, -1] = value
                yield "dead", (a, v, w)


def measure(weights, diag):
    x, y, _ = diag
    z = forward(weights, x)[-1]
    ce = np.logaddexp.reduce(z, axis=1) - z[np.arange(len(y)), y]
    return int(np.sum(z.argmax(axis=1) != y)), float(ce.mean())


def plant(weights, diag):
    worst = {}
    for name, candidate in proposals(weights, planting=True):
        loss = measure(candidate, diag)
        if name not in worst or loss > worst[name][0]:
            worst[name] = loss, candidate
    faults = {k: v[1] for k, v in worst.items()}
    faults["double"] = (faults["swap"][0], weights[1], faults["out"][2])
    faults["intact"] = weights
    return faults


def edit(weights, diag, allowed=None, rounds=1):
    """Forward only. No original weights, changed indices or fault type."""
    best = weights
    score = measure(best, diag)
    count = 1
    for _ in range(rounds):
        if score[0] == 0:
            break
        source = best
        for op, candidate in proposals(source):
            if allowed and op not in allowed:
                continue
            if np.count_nonzero(flat(candidate) - flat(weights)) > 40:
                continue
            loss = measure(candidate, diag)
            count += 1
            if loss < score:
                best, score = candidate, loss
        if source is best:
            break
    return best, count


def random_control(weights, target, diag, count, seed):
    """Grant the selected support, norm and search budget to a null solver."""
    rng = np.random.default_rng(seed)
    original = flat(weights)
    delta = flat(target) - original
    active = np.flatnonzero(delta)
    best, score = weights, measure(weights, diag)
    if not active.size:
        return best, 1
    for _ in range(count - 1):
        d = rng.normal(size=active.size)
        a = original.copy()
        a[active] += d * np.linalg.norm(delta) / np.linalg.norm(d)
        candidate = unflat(a)
        loss = measure(candidate, diag)
        if loss < score:
            best, score = candidate, loss
    return best, count


def run():
    rows = []
    accepted = 0
    x, y, _ = grouped()
    for seed in range(101, 131):
        # Base training balances the 17 Hamming counts, covering the full cube.
        clean = adam(init(seed), x, y, 1 / 17)
        if not np.all(forward(clean, BITS)[-1].argmax(axis=1) == LABELS):
            print("base skipped (imperfect)", seed, flush=True)
            continue
        ids = np.random.default_rng(seed + 4000).choice(len(BITS), 64, replace=False)
        held = np.ones(len(BITS), bool)
        held[ids] = False
        diag = BITS[ids], LABELS[ids], 1 / 64
        digest = hashlib.sha256(flat(clean).astype("<f8").tobytes()).hexdigest()
        for i, (fault, broken) in enumerate(plant(clean, diag).items()):
            print(seed, fault, flush=True)
            support = flat(clean) != flat(broken)
            single = edit(broken, diag)
            methods = {
                "broken": (broken, 0),
                "one": single,
                "two": edit(broken, diag, rounds=2),
                "head_only": edit(broken, diag, allowed={"out"}),
                "no_bias_reset": edit(broken, diag, allowed={"out", "in", "swap"}),
                "rand_support": random_control(broken, single[0], diag, single[1],
                                               3000 * seed + i),
                "adam40_64": (fit(broken, diag), 3000),
                "adam40_full": (fit(broken, diag, full=True), 3000),
                "adam_dense_64": (fit(broken, diag, dense=True), 3000),
                "adam_dense_full": (fit(broken, diag, dense=True, full=True), 3000),
            }
            assert np.array_equal(support, flat(clean) != flat(broken))
            for method, (repaired, probes) in methods.items():
                delta = flat(repaired) - flat(broken)
                touched = delta != 0
                if "dense" not in method:
                    assert touched.sum() <= 40
                correct = forward(repaired, BITS)[-1].argmax(axis=1) == LABELS
                rows.append(dict(seed=seed, base_sha256=digest, fault=fault,
                                 method=method, diagnostic_ops=probes,
                                 planted=int(support.sum()), changed=int(touched.sum()),
                                 overlap=int((support & touched).sum()),
                                 exact_coordinates=int(np.array_equal(support, touched)),
                                 exact_restore=int(np.array_equal(flat(clean), flat(repaired))),
                                 edit_l2=float(np.linalg.norm(delta)),
                                 diagnostic_accuracy=correct[ids].mean(),
                                 unseen_accuracy=correct[held].mean(),
                                 full_accuracy=correct.mean(), passed=int(correct.mean() >= .99)))
        accepted += 1
        if accepted == 3:
            break
    assert len(rows) == 180
    with (ROOT / "results.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    for name in methods:
        r = [row for row in rows if row["method"] == name
             and row["fault"] not in ("intact", "double")]
        print(name, sum(row["passed"] for row in r),
              np.mean([row["unseen_accuracy"] for row in r]))


if __name__ == "__main__":
    run()
