"""Learn a causal progress clock on training recordings without speaker IDs or class labels."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import time

import numpy as np
from auditory_clock import collect

MODES = ("total", "bands", "end")


def counts(rows):
    result = np.empty((len(rows), 140, 70), dtype=np.uint16)
    for j, (t, u) in enumerate(rows):
        idx = (t.astype(float) * 100).astype(np.int64).clip(0, 139)
        frame = np.bincount(idx * 70 + u.astype(np.int64) // 10, minlength=140 * 70)
        if frame.max() > 65535 or frame.sum() != len(t):
            raise ArithmeticError("unrepresentable count")
        result[j] = frame.reshape(140, 70)
    return result


def target(X):
    mass = X.sum(-1, dtype=np.int64)
    total = mass.sum(1, keepdims=True)
    if (total <= 0).any():
        raise ValueError("empty recording")
    return (mass.cumsum(1) - 0.5 * mass) / total, mass


def online_features(X, bands):
    """Yield one feature matrix for each simultaneous ten millisecond packet in a batch."""
    running = np.zeros((len(X), 7), dtype=np.float64)
    recent = np.zeros_like(running)
    ring = np.zeros((5, *running.shape))
    for j in range(X.shape[1]):
        cur = X[:, j].reshape(len(X), 7, 10).sum(-1, dtype=np.float64)
        running += cur
        recent += cur - ring[j % 5]
        ring[j % 5] = cur
        fields = (running, recent, cur)
        scalar = np.stack([v.sum(1) for v in fields], axis=1)
        yield np.log1p(np.concatenate((scalar, *fields), axis=1) if bands else scalar)


def fit_clock(X, bands, ridge=0.005):
    labels, _ = target(X)
    rows = []
    for j, u in enumerate(online_features(X, bands)):
        center = u.mean(0)
        scale = u.std(0).clip(min=0.001)
        V = (u - center) / scale
        y = labels[:, j]
        G = V.T @ V / len(u)
        G.flat[:: len(G) + 1] += ridge
        coef = np.linalg.solve(G, V.T @ (y - y.mean()) / len(u)) / scale
        rows.append(np.append(coef, y.mean() - center @ coef))
    return np.stack(rows)


def advance(X, weights):
    if (
        weights.ndim != 2
        or weights.shape[1] not in (4, 25)
        or len(weights) < X.shape[1]
        or not np.isfinite(weights).all()
    ):
        raise ValueError("invalid clock")
    progress = np.zeros(len(X))
    for j, v in enumerate(online_features(X, weights.shape[1] == 25)):
        u = v @ weights[j, :-1] + weights[j, -1]
        progress = np.maximum(progress, u.clip(0, 1))
        yield progress, np.minimum((8 * progress).astype(np.int64), 7)


def convert(X, weights):
    """An online step never reads the total event count. Only diagnostics retain the traces."""
    if weights is None:
        P = target(X)[0]
        path = zip(P.T, np.minimum((8 * P.T).astype(np.int64), 7), strict=True)
    else:
        path = advance(X, weights)
    B = np.zeros((len(X), 8, 70), dtype=np.uint32)
    seen = []
    indices = np.arange(len(X))
    for j, (p, ids) in enumerate(path):
        B[indices, ids] += X[:, j]
        seen.append(p)
    if B.max() > 65535 or not np.array_equal(B.sum(1), X.sum(1)):
        raise ArithmeticError("event count mismatch")
    return B.astype(np.uint16), np.stack(seen, axis=1)


def stats(X, trajectory):
    ref, mass = target(X)
    a, b = [np.minimum((8 * q).astype(int), 7) for q in (ref, trajectory)]
    return dict(
        mae=float((mass * np.abs(ref - trajectory)).sum() / mass.sum()),
        agree=int(mass[a == b].sum()),
        events=int(mass.sum()),
    )


def verify_prefix(X, weights):
    example = X[:21]
    p = convert(example, weights)[1]
    if not np.all(np.diff(p, axis=1) >= 0):
        raise ArithmeticError("clock decreased")
    for j in (1, 6, 15, 25, 41, 60, 90, 130):
        different = example.copy()
        different[:, j:] = different[::-1, j:]
        q = convert(different, weights)[1]
        if not np.array_equal(p[:, :j], q[:, :j]):
            raise ArithmeticError("lookahead")


def build(root):
    tick = time.process_time
    start = tick()
    data = [counts(collect(root, name)) for name in ("train", "test")]
    meta = {"setup": tick() - start}
    with np.load(root / "bins.npz", allow_pickle=False) as f:
        for a, k in zip(data, (0, 3), strict=True):
            if not np.array_equal(a.sum(1), f[f"arr_{k}"].sum(1)):
                raise ArithmeticError("bad ten millisecond grouping")
    for mode in MODES:
        entry = {}
        if mode == "end":
            weights = None
            entry.update(fit=0.0, parameters=0)
        else:
            t = tick()
            weights = fit_clock(data[0], mode == "bands")
            entry.update(
                fit=tick() - t, parameters=weights.size, hash=sha256(weights.tobytes()).hexdigest()
            )
            verify_prefix(data[1], weights)
            np.save(root / (mode + "_weights.npy"), weights, allow_pickle=False)
        outputs = []
        for label, a in zip(("train", "test"), data, strict=True):
            t = tick()
            x, p = convert(a, weights)
            cost = tick() - t
            entry[label] = dict(cpu=cost, digest=sha256(x.tobytes()).hexdigest(), **stats(a, p))
            outputs.append(x)
        np.savez(root / (mode + ".npz"), *outputs)
        meta[mode] = entry
    return meta


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    print(json.dumps(build(p.parse_args().root), allow_nan=False, separators=(",", ":")))
