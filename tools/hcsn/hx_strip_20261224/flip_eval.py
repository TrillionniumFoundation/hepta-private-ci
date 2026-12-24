"""Use the signs of paired differences. The decoder never sees the unknown suffix."""

import itertools
import json
from pathlib import Path

import numpy as np
from scipy.linalg import hadamard

from carrier_eval import positions, load, H
from carrier_paths import WORDS, SIZE, BLOCK
from flip_paths import tail_for, SETTINGS

BALANCED = hadamard(16).astype(float)[:, 1:9]
FLIPS = np.vstack([np.ones(8), 1 - 2 * np.eye(8)])
LEVELS = ((0, False), (12, False), (16, False), (3, True), (4, True))


def decode(values, slope, a, mode):
    masks = {"eight": H, "balanced": BALANCED, "flip": FLIPS, "identical": np.ones((8, 8))}[mode]
    y = values[positions(masks)]
    assert y.shape == (256, len(masks))
    grid = []
    raw = 0
    for bits, center in LEVELS:
        if center and mode in ("eight", "identical"):
            continue
        x = y
        if bits:
            n = 2 ** (bits - 1) - 1
            radius = 0.135 if not center else 2 * a * np.sum(abs(slope))
            src = x if not center else x - x.mean(1, keepdims=True)
            x = np.rint(np.clip(src / radius, -1, 1) * n) * radius / n
        if mode == "flip":
            diff = x[:, 0:1] - x[:, 1:]
            decoded = diff * np.sign(slope)
        elif mode == "identical":
            decoded = x[:, 0:1] * np.sign(slope)
        else:
            decoded = (x @ masks) * np.sign(slope)
        if bits:
            # Resolve ties with integer sums rather than small floating residues.
            q = np.rint(x / radius * n).astype(np.int64)
            if mode == "flip":
                code = q[:, :1] - q[:, 1:]
            elif mode == "identical":
                code = q[:, :1]
            else:
                code = q @ masks.astype(int)
            decoded = code * np.sign(slope)
        margin = decoded * WORDS
        if not bits:
            raw = float(margin.min())
        ok = margin > 0
        grid.append(
            dict(
                bits=bits,
                center=center,
                unique=len(np.unique(x, axis=0)),
                words=int(ok.all(1).sum()),
                errors=int((~ok).sum()),
                ties=int((margin == 0).sum()),
            )
        )
    return dict(worst=raw, grid=grid)


def baselines(a, tails):
    t = np.arange(2048)
    for rho in (1, np.exp(-1 / SIZE), 0.99):
        if rho == 1:
            # Constant gain for every frame. Clamp the full input sum to .135 by design.
            gains = np.full(2048, 0.135 / SIZE)
            drift = np.tanh(tails).sum() * 0.135 / SIZE
            kind = "sum"
        else:
            gains = 0.135 * (1 - rho) * rho ** (SIZE - 1 - t)
            drift = 0.135 * (1 - rho) * (rho ** (2047 - t)) @ np.tanh(tails)
            kind = "slow" if rho > 0.99 else "fast"
        v = gains.reshape(8, BLOCK).sum(1)
        yield kind, np.tanh(WORDS * a) @ v + drift, v


def analyze(name, a, values, g, tails):
    r = dict(kind=name, a=a)
    for tag, y, slopes in [("hcsn", values, g), *baselines(a, tails)]:
        r[tag] = {
            mode: decode(y, slopes, a, mode) for mode in ("eight", "flip", "balanced", "identical")
        }
    return r


def evaluate():
    table, jac = load()
    g = np.array(jac["last"][-1])
    rows = []
    rng = np.random.default_rng(1517)
    rng.choice([-1, 1], 8)
    t = rng.normal(0, 0.35, 2048)
    t2 = 0.4 * np.sin(0.071 * np.arange(2048)) + 0.55 * np.random.default_rng(
        78432
    ).standard_normal(2048)
    flags = np.array(list(itertools.product([-1, 1], repeat=8)))
    ids = (WORDS > 0) @ (1 << np.arange(7, -1, -1))
    assert np.array_equal(flags[ids], WORDS)
    for name, T in (("messages", t), ("messages_new", t2)):
        values = json.loads(Path(name + ".json").read_bytes())["outputs"]
        rows.append(analyze(name, 0.025, np.array(values)[ids], g, T))
    for a in (0.2, 0.7):
        y = np.array([v["last"][-1] for v in table if v["amplitude"] == a])
        rows.append(analyze("quiet", a, y, g, np.zeros(2048)))
    for i, (name, a) in enumerate(SETTINGS):
        d = json.loads(Path(f"flip_{i}.json").read_bytes())
        assert d["kind"] == name and d["a"] == a and d["error"] < 1e-9
        rows.append(analyze(name, a, np.array(d["outputs"]), g, tail_for(name)))
    return rows


if __name__ == "__main__":
    print(json.dumps(evaluate(), allow_nan=False, separators=(",", ":")))
