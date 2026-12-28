"""The only donors are the 60 fixed survivor tasks from the public archives."""
from collections import defaultdict

import numpy as np

from prefix import read, root, split
from student.features import demonstrations
from student.retail import check

from ...blocks import SOURCES
from ...register import freeze
from ..schedules import EXPIRE, N

SEED = 24122801
SYNTHETIC = (60, 600, 6000)
LOW = (0, 1, 5, 6, 9, 10, 11, 12)


def survivors(repo):
    ref = freeze()
    archive = repo / "data/tau2/results/final"
    slots = defaultdict(list)
    keys = None
    for source in SOURCES:
        roster = split(read(archive, "retail", source)[0])[0]
        check(keys is None or keys == roster, "archive task drift")
        keys = roster
        rows = demonstrations(archive, source)
        check(root(rows) == ref["training"][source]["commitment"], "training drift")
        for key, stage, x, y in rows:
            slots[key].append((stage, x, y))
    check(len(keys) == N and set(slots) <= set(keys), "slot coverage")
    keys = sorted(keys, key=lambda k: root(["release-v1", k]))[EXPIRE:]
    return [slots[k] for k in keys]


def populations(donors):
    # Compress repeated draws to a weight per original row. Multiplicity is retained.
    offsets = np.cumsum([0] + list(map(len, donors)))
    weights = np.zeros(offsets[-1])
    for i, group in enumerate(donors):
        if group:
            weights[offsets[i]:offsets[i+1]] = 1 / (len(group) * len(donors))
    yield "archive", len(donors), weights

    rng = np.random.default_rng(SEED)
    totals = np.zeros_like(weights)
    for n in range(1, max(SYNTHETIC) + 1):
        i = int(rng.integers(len(donors)))
        m = len(donors[i])
        if m:
            picks = offsets[i] + rng.integers(m, size=m)
            np.add.at(totals, picks, 1 / m)
        if n in SYNTHETIC:
            yield "artificial", n, totals / n


def features(width):
    check(width in (64, 8), "feature profile")
    return (*range(64), 64) if width == 64 else (*LOW, 64)


def moments(donors, weights, width):
    records = [r for group in donors for r in group]
    check(len(records) == len(weights) and np.all(weights >= 0)
          and weights.sum() <= 1 + 1e-10, "unnormalized population")
    slots = np.asarray([s for s, _, _ in records])
    x = np.asarray([(*v, 1) for _, v, _ in records], dtype=float)[:, features(width)]
    x /= np.linalg.norm(x, axis=1, keepdims=True)
    y = np.eye(8)[[t for _, _, t in records]]
    g, b = [], []
    for stage in range(3):
        active = slots == stage
        xt = x[active].T * weights[active]
        g.append(xt @ x[active])
        b.append(xt @ y[active])
    return np.asarray(g), np.asarray(b)
