"""Stop vs. follow the remaining policy. Only visible prices may enter the features."""
from dataclasses import dataclass
from hashlib import sha256
from itertools import product

import numpy as np

from flex_data import INF, BITS, VISITED, all_states
from flex_routes import THRESHOLDS
from teachers import moments, prefix, require

CUTS = (50, 65, 80, 100, 125, 150, 175, 200, 225, 250, 275, 300,
        350, 400, 450, 500, 550, 600, 650, 700, 800, 900, 1000, 1200)
STEPS = 5


def summarize(observed, active, info):
    """No airport or response for an unqueried action."""
    av = (observed < INF) & active
    masked = np.where(av, observed, INF)
    price = masked.min(axis=1)
    feasible = price < INF
    x = np.zeros((len(info), 65), dtype=np.uint8)
    x[:, :5] = info[:, 40:45]
    x[:, 5:11] = active
    x[:, 11:17] = av
    x[:, 17:41] = (price[:, None] >= CUTS) & feasible[:, None]
    x[:, 41:47] = (masked == price[:, None]) & feasible[:, None]
    x[:, 47:53] = av.sum(axis=1)[:, None] >= np.arange(1, 7)
    x[:, 53:56] = active[:, ::2].sum(axis=1)[:, None] >= np.arange(1, 4)
    x[:, 56:59] = active[:, 1::2].sum(axis=1)[:, None] >= np.arange(1, 4)
    x[:, 59:61] = np.column_stack((av[:, ::2].any(axis=1), av[:, 1::2].any(axis=1)))
    x[:, 61:64] = active[:, ::2] & active[:, 1::2]
    x[:, 64] = 1
    return price, x


@dataclass
class PathData:
    features: np.ndarray
    best: np.ndarray
    win: np.ndarray
    masks: np.ndarray

    def subset(self, take):
        return PathData(*(v[take] for v in (self.features, self.best, self.win, self.masks)))


def path(x, prices, bank, policy, fixed=None):
    before, after, _ = policy
    z, minima = all_states(x, prices)
    n = np.arange(len(x))
    subset = np.zeros(len(x), dtype=np.int64)
    seen = []
    for step in range(6):
        if fixed is not None:
            a = np.full(len(x), fixed[step], dtype=np.int64)
        else:
            row = z[n, subset].astype(float)
            left = row@bank[before][:, :6]
            right = row@bank[after][:, :6]
            logits = np.where((minima[n, subset] < INF)[:, None], right, left)
            logits[VISITED[subset]] = -np.inf
            a = logits.argmax(axis=1)
        require(not VISITED[subset, a].any(), "order repeated a query")
        subset = subset | BITS[a]
        seen.append(subset)
    masks = np.column_stack(seen)
    require((masks[:, 5] == 63).all(), "incomplete order")
    feats = []
    best = minima[n[:, None], masks]
    for k in range(5):
        price, block = summarize(prices, VISITED[masks[:, k]], x)
        require(np.array_equal(price, best[:, k]), "observed prefix")
        feats.append(block)
    return PathData(np.stack(feats, axis=1), best[:, :5],
                    best[:, :5] == best[:, 5, None], masks)


def immediate(data):
    return (5-np.arange(5))[None, :] - 10*(~data.win)


def measure(data, offer):
    """Return per-question tenths, correct indicator, count and final query mask."""
    stop = offer & (data.best < INF)
    k = np.where(stop.any(axis=1), stop.argmax(axis=1), 5)
    idx = np.arange(len(k))
    good = np.column_stack((data.win, np.ones(len(k), dtype=bool)))[idx, k]
    return 10*good - k-1, good, k+1, data.masks[idx, k]


def predict(data, bank):
    scores = np.einsum("mkt,kt->mk", data.features.astype(np.int64), bank)
    return measure(data, scores > 0)


def estimates(z, y, active):
    if not active.any():
        return np.zeros(65, dtype=np.int64)
    x = z[active].astype(float)
    y = y[active].astype(float)/10
    w = moments.solve(x.T@x, x.T@y)
    require(np.isfinite(w).all() and abs(w).max() <= 8, "weight")
    return np.rint(w*prefix.Q).astype(np.int64)


def backward(data):
    """Use the realized continuation of later fitted heads on the same rows."""
    w = np.zeros((5, 65), dtype=np.int64)
    g = immediate(data)
    value = np.zeros(len(g), dtype=np.int64)
    for k in reversed(range(5)):
        legal = data.best[:, k] < INF
        z = data.features[:, k]
        w[k] = estimates(z, g[:, k]-value, legal)
        stop = legal & (z@w[k] > 0)
        value = np.where(stop, g[:, k], value)
    require(np.array_equal(value+4, predict(data, w)[0]), "Bellman replay")
    return w


def fold_id(a, b):
    tag = "stop-v1/"+"/".join(sorted((a, b)))
    return int.from_bytes(sha256(tag.encode()).digest()[:8], "big") % 5


def crossfit(data, ids):
    """Every suffix target is formed by a policy fitted without this route pair."""
    gain = immediate(data)
    y = np.zeros_like(gain)
    covered = np.zeros(len(ids), dtype=bool)
    for fold in range(5):
        out = ids == fold
        require(out.any() and (~out).any(), "fold support")
        model = backward(data.subset(~out))
        held = data.subset(out)
        cont = np.zeros(out.sum(), dtype=np.int64)
        for k in reversed(range(5)):
            y[out, k] = gain[out, k]-cont
            stop = (held.best[:, k] < INF) & (held.features[:, k]@model[k] > 0)
            cont = np.where(stop, gain[out, k], cont)
        covered |= out
    require(covered.all(), "missing fold")
    return np.stack([estimates(data.features[:, k], y[:, k], data.best[:, k] < INF)
                     for k in range(5)])


def bitset(values):
    return int.from_bytes(np.packbits(values, bitorder="little").tobytes(), "little")


def exhaustive(data):
    """Every feasible threshold vector. Bitsets evaluate all active routes at once."""
    n = len(data.win)
    options = [[bitset((cost < INF) & (cost <= bound)) for bound in THRESHOLDS]
               for cost in data.best.T]
    wrong = list(map(bitset, (~data.win).T))
    full = (1 << n)-1
    best = constant = None
    for values in product(range(len(THRESHOLDS)), repeat=5):
        pending, save, error = full, 0, 0
        for k, option in enumerate(values):
            now = pending & options[k][option]
            save += (5-k) * now.bit_count()
            error += (now & wrong[k]).bit_count()
            pending ^= now
        metric = (4*n + save - 10*error, save - 6*n)
        if best is None or metric > best[0]:
            best = (metric, values)
        if values.count(values[0]) == 5 and (constant is None or metric > constant[0]):
            constant = (metric, values)
    results = {}
    for key, (metric, vector) in (("step", best), ("constant", constant)):
        t = [THRESHOLDS[i] for i in vector]
        net, _, c, _ = measure(data, data.best <= t)
        require(metric == (int(net.sum()), -int(c.sum())), "threshold recurrence")
        results[key] = t
    return results
