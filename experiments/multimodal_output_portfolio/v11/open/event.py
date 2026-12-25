"""Two numerical observations, random leaky threshold features, learned linear readout."""
import os
for key in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[key] = "1"

import json
import numpy as np

from corpus import ROOT, inputs, facts

SEEDS = [27, 53, 79, 101, 137]
GRID = [1e-9, 1e-6, 1e-3]
WIDTH = 256


def sample(n, seed):
    gen = np.random.default_rng(seed)
    x, y = gen.uniform(1, 2, n), gen.uniform(-.95, .95, n)
    return np.stack([x, x * (1 + y)], axis=1), y


def transform(raw):
    low = np.exp2(np.floor(np.log2(raw[:, :1])))
    return raw / low


def features(raw, mode, seed):
    data = transform(raw)
    if mode == "linear":
        return np.column_stack((np.ones(len(data)), data))
    r = np.random.default_rng(seed)
    theta = .2 + np.logaddexp(0, r.normal(0, .5, WIDTH))
    h = a = 0
    features = [np.ones(len(data))]
    for k in range(3):
        signal = data[:, k:k + 1] if k < 2 else 0.
        v = .7 * h + signal * r.normal(size=WIDTH) + r.normal(size=WIDTH)
        bound = theta + .15 * a
        if mode == "event":
            e = np.sign(v) * np.maximum(abs(v) - bound, 0.)
        elif mode == "smooth":
            e = v - bound * np.tanh(v / bound)
        else:
            raise ValueError(mode)
        h = v - .75 * e
        a = .8 * a + abs(e)
        features.append(h)
    return np.column_stack(features)


def rounded(p):
    return np.sign(p).astype(int) * np.floor(abs(p) * 100 + .5).astype(int)


def fit(mode, seed, training, dev, test):
    x, y = training
    v, target = dev
    z = features(x, mode, seed)
    zdev = features(v, mode, seed)
    g, rhs = z.T @ z, z.T @ y
    penalty = np.eye(g.shape[0])
    penalty[0, 0] = 0.
    tried = []
    for alpha in GRID:
        w = np.linalg.solve(g + alpha * penalty, rhs)
        result = zdev @ w
        hits = int(np.sum(rounded(result) == rounded(target)))
        mse = float(np.mean((result - target) ** 2))
        tried.append((hits, -mse, alpha, w))
    hits, minus, alpha, w = max(tried, key=lambda d: d[:2])
    prob = features(test, mode, seed) @ w
    return prob, dict(alpha=alpha, dev_exact=hits, dev_rmse=(-minus) ** .5,
                      coefficients=len(w), pred=prob.tolist())


def numeric(r):
    d, pct = facts(r)
    return pct if d == "rose" else -pct


def order(pred):
    avg = rounded(pred.mean(axis=0))
    votes = (rounded(pred) != avg).sum(0)
    spread = pred.var(axis=0)
    assert len(avg) % 6 == 0
    return [i for j in range(0, len(avg), 6) for i in
            sorted(range(j, j + 6), key=lambda i: (-votes[i], -spread[i], i))[:3]]


def experiment():
    train, dev = sample(16384, 10151), sample(4096, 3043)
    test = np.array([r["values"] for r in inputs()], float)
    target = np.array(list(map(numeric, inputs())))
    result = {}
    for mode in ("linear", "event", "smooth"):
        preds, records = [], []
        for seed in SEEDS[:1 if mode == "linear" else 5]:
            p, rec = fit(mode, seed, train, dev, test)
            preds.append(p)
            records.append(dict(seed=seed, exact=int(np.sum(rounded(p) == target)), **rec))
        mid = rounded(np.mean(preds, 0))
        result[mode] = dict(individual=records, predicted=mid.tolist(),
                            exact=int(np.sum(mid == target)), review=order(np.stack(preds)))
    return result


def narration(row, amount):
    y, z = row["years"]
    place = row["place"]
    if place in {"United States", "United Kingdom", "Netherlands", "Philippines", "Bahamas", "Dominican Republic"}:
        place = "the " + place
    measure = row["measure"]
    delta = ("rose" if amount > 0 else "fell") + f" by {abs(amount)}%"
    return [
        f"Between {y} and {z}, {measure} in {place} {delta}.",
        f"In {place}, the estimated {measure} {delta} from {y} to {z}.",
        f"The {measure} of {place} {delta} between {y} and {z}.",
        f"From {y} to {z}, {measure} in {place} {delta}.",
        f"In {place}, {measure} {delta} between {y} and {z}.",
    ][row["id"] % 5]


def captions(part):
    if part == "event":
        amounts = json.loads((ROOT / "numerical.json").read_text())["event"]["predicted"]
    elif part == "exact":
        amounts = [numeric(r) for r in inputs()]
    else:
        raise ValueError(part)
    return [narration(r, n) for r, n in zip(inputs(), amounts, strict=True)]


if __name__ == "__main__":
    print(json.dumps(experiment(), separators=(",", ":"), allow_nan=False))
