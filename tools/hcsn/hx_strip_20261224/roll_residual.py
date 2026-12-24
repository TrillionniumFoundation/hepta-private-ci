"""Is weight-edit quality due to memory, or just robust pointwise compression?"""

from functools import lru_cache
import argparse
import numpy as np
import torch
from roll_cell import run
import roll_channel as ch
import roll_fisher as field
from roll_decision import save

NAMES = ("tanh0", "sat0", "roll0", "noqueue", "call", "put", "tanh", "reverse", "shuffled")
ARMS = [(a, g) for a in NAMES for g in ch.RATES]


def path(z, mode):
    if mode != "tanh":
        return run(z, mode=mode)[0]
    zero = torch.zeros_like(z[:, 0])
    out = []
    for x in z.unbind(1):
        zero = (0.35 * zero + 0.65 * x).tanh()
        out.append(zero)
    return torch.stack(out, 1)


@lru_cache(None)
def response(n, mode):
    # Only a fixed, scalar cell is differentiated at rest. No labels or data are used.
    x = torch.zeros(1, n, 1, dtype=torch.double)
    j = torch.autograd.functional.jacobian(lambda x: path(x, mode), x).reshape(n, n)
    assert not j.triu(1).any() and j.diag().abs().min() > 0.001
    return j


def transform(raw, name, gain):
    if name not in NAMES or not gain > 0:
        raise ValueError("invalid transform")
    n = raw.shape[2]
    x = torch.from_numpy(np.ascontiguousarray(raw)).flatten(0, 1) * gain
    if name == "tanh0":
        z = x.tanh()
    elif name == "sat0":
        z = x / torch.sqrt(1 + x * x)
    else:
        i = np.arange(n)
        if name == "reverse":
            i = i[::-1].copy()
        elif name == "shuffled":
            i = np.random.default_rng(26081).permutation(n)
        mode = name if name in ("noqueue", "call", "put", "tanh") else "roll"
        u = x[:, i]
        if name == "roll0":
            u = u.reshape(-1, 1, x.shape[2])
        y = (path(u, mode) - path(-u, mode)) / 2
        z = torch.linalg.solve_triangular(response(u.shape[1], mode), y, upper=False)
        z = z.reshape_as(x)[:, np.argsort(i)]
    return (z / gain).numpy().reshape(raw.shape)


def same_weights():
    rows = ch.read()
    raw, g, _, t = ch.material()
    result = {}
    for kind in field.METHODS:
        k = ch.select(rows, kind)["bipolar"]
        gain = int(k.rsplit("_", 1)[1]) / 16
        full = [ch.transform(x, "bipolar", gain) for x in raw]
        static = [transform(x, "roll0", gain) for x in raw]
        x, sd = field.prepare(*full)
        y = [(v - v.mean(1, keepdims=True)) / s for v, s in zip(static, sd)]
        rel = [float(np.sqrt(np.mean((u - v) ** 2))) for u, v in zip(x, y)]
        z = field.design(*x)
        h, c = field.stats(z[:168])
        w, r = field.select(z, g, t[0], kind, h, c)
        assert (
            r["option"] == rows[k][kind]["option"] and abs(r["val"] - rows[k][kind]["val"]) < 1e-9
        )
        idx = g > 1
        s = field.mm(z[168:][idx], w)
        old = np.load(ch.cache(k, kind), allow_pickle=False)
        assert abs(s - old).max() < 1e-8
        del z
        scores = {}
        for label, feat in (
            ("audio_only", (x[0], y[1])),
            ("motion_only", (y[0], x[1])),
            ("static", y),
        ):
            z = field.design(*(u[168:][idx] for u in feat))
            v = field.mm(z, w)
            scores[label] = dict(
                diff=float(np.sqrt(np.mean((s - v) ** 2))), **field.totals(v, t[0, idx])
            )
        result[kind] = dict(key=k, residual=rel, scores=scores)
        print(kind, k, rel, [(label, np.mean(q["fair"]) / 6) for label, q in scores.items()])
    save("residual_fixed", result)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("bucket", choices=[*map(str, range(ch.BUCKETS)), "fixed"])
    j = p.parse_args().bucket
    ch.setup()
    if j == "fixed":
        same_weights()
    else:
        ch.calc(int(j), ARMS, transform, "residual")
