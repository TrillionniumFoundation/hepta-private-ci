"""Deterministic CPU reference for sparse inter-Cell links and shadow decoding."""
from fractions import Fraction
import time

import numpy as np
from scipy import linalg

from corpus import CAP, design, supervised

LAM = 0.25
SEED = 175
ARMS = ("local", "rewired", "dense", "ridge", "nearest", "adam", "bp")
K = 8


def timed(clock, key, fn, *args):
    wall = time.perf_counter_ns()
    cpu = time.process_time_ns()
    answer = fn(*args)
    clock[key] = {"cpu_ns": time.process_time_ns() - cpu,
                  "wall_ns": time.perf_counter_ns() - wall}
    return answer


def spherical(x, k=K, seed=SEED):
    """Farthest-first initialisation. No domain tags or evaluation examples."""
    if not 1 <= k <= x.shape[0]:
        raise ValueError("cell count")
    first = int(np.random.default_rng(seed).integers(x.shape[0]))
    centers = [x[first].toarray().ravel()]
    for _ in range(1, k):
        near = (x @ np.array(centers).T).max(axis=1)
        centers.append(x[near.argmin()].toarray().ravel())
    centers = np.array(centers)
    old = None
    for _ in range(100):
        labels = (x @ centers.T).argmax(axis=1)
        if np.array_equal(old, labels):
            return labels, centers
        if len(set(labels)) != k:
            raise ValueError("empty cluster")
        centers = np.array([np.asarray(x[labels == j].sum(axis=0)).ravel()
                            for j in range(k)])
        centers /= np.linalg.norm(centers, axis=1, keepdims=True)
        old = labels
    raise ValueError("partition did not stabilize")


def ridge(x, y):
    """Solve the finite ridge problem in sample coordinates."""
    a = (x @ x.T).toarray()
    a.flat[::a.shape[0]+1] += LAM
    return x.T @ linalg.solve(a, y, assume_a="pos")


def objective(x, y, w):
    residual = x @ w - y
    return {"sse_penalized": float((residual**2).sum() + LAM*(w**2).sum()),
            "half_gradient_max": float(abs(x.T @ residual + LAM*w).max())}


class Adam:
    def __init__(self, params):
        self.params = params
        self.m = [np.zeros_like(x) for x in params]
        self.v = [np.zeros_like(x) for x in params]
        self.t = 0

    def update(self, gradients):
        self.t += 1
        for p, m, v, g in zip(self.params, self.m, self.v, gradients, strict=True):
            m *= 0.9
            m += 0.1*g
            v *= 0.999
            v += 0.001*(g*g)
            p -= 0.01*(m/(1-0.9**self.t))/(np.sqrt(v/(1-0.999**self.t))+1e-8)


def linear_adam(x, y):
    w = np.zeros((x.shape[1], y.shape[1]))
    opt = Adam([w])
    for _ in range(64):
        opt.update([(x.T @ (x @ w - y) + LAM*w)/x.shape[0]])
    return w


def gradients(x, y, net):
    w, b, v, c = net
    hidden = np.maximum(x @ w + b, 0)
    scores = hidden @ v + c
    scores -= scores.max(axis=1, keepdims=True)
    norm = np.exp(scores).sum(axis=1, keepdims=True)
    prob = np.exp(scores)/norm
    loss = float((np.log(norm).sum() - (y*scores).sum())/x.shape[0])
    d = (prob-y)/x.shape[0]
    h = (d @ v.T)*(hidden > 0)
    return loss, (x.T @ h, h.sum(axis=0), hidden.T @ d, d.sum(axis=0))


def backprop(x, y, seed=SEED):
    rng = np.random.default_rng(seed)
    net = (rng.normal(0, 0.1, (x.shape[1], 64)), np.zeros(64),
           rng.normal(0, 0.125, (64, y.shape[1])), np.zeros(y.shape[1]))
    opt = Adam(net)
    for _ in range(48):
        order = rng.permutation(x.shape[0])
        for j in range(0, len(order), 64):
            idx = order[j:j+64]
            opt.update(gradients(x[idx], y[idx], net)[1])
    return net


def fit(train, x, clock):
    vocab, rows, z, y = timed(clock, "examples", supervised, train, x)
    cells, centers = timed(clock, "cluster", spherical, x)

    def bank():
        weights = []
        for cell in range(K):
            mask = cells[rows] == cell
            weights.append(ridge(z[mask], y[mask]))
        return np.array(weights)

    local = timed(clock, "bank", bank)
    global_w = timed(clock, "ridge", ridge, z, y)
    adam = timed(clock, "adam", linear_adam, z, y)
    net = timed(clock, "bp", backprop, z, y)
    if not all(np.isfinite(a).all() for a in (local, global_w, adam, *net)):
        raise ValueError("nonfinite fit")
    stats = {"width": z.shape[1], "classes": len(vocab), "prefixes": len(rows),
             "by_cell": np.bincount(cells).tolist(), "ridge": objective(z, y, global_w),
             "adam": objective(z, y, adam), "bp_cross_entropy": gradients(z, y, net)[0]}
    return dict(vocab=vocab, centers=centers, bank=local, ridge=global_w, adam=adam,
                bp=net, dense=local.mean(axis=0), train=train, x=x, stats=stats)


def decode(x, vocab, logits):
    """Never consume a target. CAP generated names means the student did not stop."""
    out = [[] for _ in range(x.shape[0])]
    active = np.arange(len(out))
    last = np.zeros(len(out), dtype=int)
    steps = 0
    for p in range(CAP):
        if not len(active):
            break
        z = design(x[active], last[active], np.full(len(active), p), len(vocab))
        scores = logits(z, active)
        if scores.shape != (len(active), len(vocab)) or not np.isfinite(scores).all():
            raise ValueError("invalid readout")
        action = scores.argmax(axis=1)
        steps += len(active)
        for i, a in zip(active, action, strict=True):
            if a:
                out[i].append(vocab[a])
        last[active] = action
        active = active[action != 0]
    return [tuple(seq) for seq in out], steps


def linked(z, active, entry, links, bank):
    winners = entry[active]
    scores = np.zeros((len(active), bank.shape[-1]))
    for j in np.unique(winners):
        mask = winners == j
        batch = z[mask]
        row = batch @ bank[j]
        if links[j] != j:
            row = (row + batch @ bank[links[j]])/2
        scores[mask] = row
    return scores


def predict(model, x, arm, links=None):
    if arm == "nearest":
        neighbors = (x @ model["x"].T).toarray().argmax(axis=1)
        return [model["train"][i].calls for i in neighbors], 0
    if arm == "bp":
        w, b, v, c = model[arm]
        return decode(x, model["vocab"], lambda z, _: np.maximum(z @ w+b, 0) @ v+c)
    if arm in ("ridge", "adam", "dense"):
        return decode(x, model["vocab"], lambda z, _: z @ model[arm])
    if arm not in ("local", "graph", "rewired"):
        raise ValueError("arm")
    entry = (x @ model["centers"].T).argmax(axis=1)
    if arm == "local":
        links = list(range(K))
    if links is None or len(links) != K or any(not 0 <= i < K for i in links):
        raise ValueError("missing link map")
    return decode(x, model["vocab"], lambda z, active: linked(
        z, active, entry, links, model["bank"]))


def macro(turns, predictions):
    groups = {}
    for t, p in zip(turns, predictions, strict=True):
        if t.calls is None:
            raise ValueError("masked outcomes")
        groups.setdefault(t.group, []).append(int(len(p) < CAP and p == t.calls))
    return sum(Fraction(sum(v), len(v)) for v in groups.values())/len(groups)


def choose(model, x, turns):
    """Each term for an entry is weighted by the size of its WHOLE group."""
    base = predict(model, x, "local")[0]
    local = macro(turns, base)
    entry = (x @ model["centers"].T).argmax(axis=1)
    links = list(range(K))
    best = [local]*K
    for j in range(K):
        opts = predict(model, x, "graph", [j]*K)[0]
        for i in range(K):
            trial = [q if a == i else b for a, q, b in zip(entry, opts, base, strict=True)]
            score = macro(turns, trial)
            if score > best[i]:
                best[i] = score
                links[i] = j
    expected = local + sum(s-local for s in best)
    if macro(turns, predict(model, x, "graph", links)[0]) != expected:
        raise ValueError("non-additive link selection")
    return links


def rewire(links):
    rng = np.random.default_rng(SEED+1)
    return [int(rng.choice([v for v in range(K) if v != j])) if peer != j else j
            for j, peer in enumerate(links)]
