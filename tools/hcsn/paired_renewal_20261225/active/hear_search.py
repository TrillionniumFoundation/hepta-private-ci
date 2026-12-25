"""SHD transformations, class-trajectory projections and locked validation search."""

from pathlib import Path
import hashlib
import json
import sys
from time import perf_counter as now

import numpy as np
import torch
import torch.nn.functional as F

from hearing import Hear, projection, all_features
from write import set_weights

TRANSFORMS = ["plain", "rate", "smooth", "half", "center"]
HEAD_GRID = [0.001, 0.01, 0.1, 1.0]


def load(path, with_test=False):
    f = "clock.json" if Path(path).name == "mass.npz" else "spikes.json"
    meta = json.loads((Path(__file__).resolve().parent.parent / f).read_text())

    def read(a, part):
        fields = []
        for k, ref in [("x", "count"), ("y", "labels"), ("speaker", "speaker")]:
            field = a[part + "_" + k]
            if (
                hashlib.sha256(field.tobytes()).hexdigest()
                != meta[part][ref + "_sha256"]
            ):
                raise ValueError((part, k))
            fields.append(torch.from_numpy(field))
        fields[0] = fields[0].float()
        return tuple(fields)

    with np.load(path, allow_pickle=False) as a:
        return read(a, "train"), read(a, "test") if with_test else None


def change(v, kind):
    if kind not in TRANSFORMS:
        raise ValueError(kind)
    if kind == "plain":
        return v.sqrt()
    a = v / v.mean((1, 2), keepdim=True).clamp_min(1.0e-6)
    if kind == "smooth":
        y = F.pad(a, (1, 1), mode="replicate")
        a = (y[:, :, :-2] + 2 * y[:, :, 1:-1] + y[:, :, 2:]) * 0.25
    a = a.sqrt()
    if kind in ("half", "center"):
        a = a - (0.5 if kind == "half" else 1.0) * a.mean(1, keepdim=True)
    return a


def inputs(raw, kind):
    (x, y, s), test = raw
    fit = s != 11
    a = change(x, kind)
    mu = a[fit].mean((0, 1))
    sd = a[fit].std((0, 1), correction=0).clamp_min(1.0e-4)
    a = (a - mu) / sd
    result = [(a[fit], y[fit]), (a[~fit], y[~fit])]
    if test:
        t, label, who = test
        t = (change(t, kind) - mu) / sd
        order = torch.rand(
            len(t), 16, generator=torch.Generator().manual_seed(905)
        ).argsort(1)
        result.extend([(t, label), who, t[torch.arange(len(t))[:, None], order]])
    return result


def basis(x, y, method, gain):
    if method == "time":
        reference = Hear("pair", 0)
        projection(reference, x, y)
        return torch.cat([reference.proj.weight.T, reference.proj.bias[None]]) * (
            gain / 0.45
        )
    if method != "space":
        raise ValueError(method)
    # Use float64 here so near-null eigenvectors do not move between float32 calls.
    mu = x.mean((0, 1))
    r = (x - mu).flatten(0, 1)
    scatter = (r.T @ r / len(r)).double() + torch.eye(70, dtype=torch.float64) * 0.04
    Y = F.one_hot(y, 20).to(x)
    m = ((Y / Y.sum(0)).T @ x.flatten(1)).reshape(20, 16, 70).double()
    a = (m - m.mean(0)).reshape(-1, 70)
    l = torch.linalg.cholesky(scatter)
    b = torch.linalg.solve_triangular(l, a.T, upper=False)
    ev, V = torch.linalg.eigh(b @ b.T)
    w = torch.linalg.solve_triangular(l.T, V[:, -60:], upper=True)
    if (w.T @ scatter @ w - torch.eye(60)).abs().max() > 1.0e-10 or float(ev[-60]) < 0:
        raise ArithmeticError("basis")
    w = w * torch.sign(w[w.abs().argmax(0), torch.arange(60)])
    w = w.float()
    w = w * (gain / (r @ w).std(0, correction=0).clamp_min(1e-5))
    return torch.cat([w, (-mu @ w)[None]])


def readout(model, train, val, t0, features=None):
    x, y = train
    z = all_features(model.encode, x) if features is None else features
    zv = all_features(model.encode, val[0])
    mean = z.mean(0)
    sd = z.std(0, correction=0).clamp_min(0.01)
    Z = (z - mean) / sd
    label = F.one_hot(y, 20).to(x)
    avg = label.mean(0)
    g = Z.T @ Z / len(x)
    h = Z.T @ (label - avg) / len(x)
    best = -1
    history = []
    for lam in HEAD_GRID:
        w = torch.cholesky_solve(h, torch.linalg.cholesky(g + lam * torch.eye(len(g))))
        w = w / sd[:, None]
        p = torch.cat([w, (avg - mean @ w)[None]])
        set_weights(model.head, p)
        n = int((model.head(zv).argmax(1) == val[1]).sum())
        if n > best:
            best, keep, reg = n, p, lam
        history.append([n, now() - t0])
    set_weights(model.head, keep)
    return dict(history=history, hit=best, ridge=reg, seconds=now() - t0)


@torch.inference_mode()
def screen(path):
    torch.set_num_threads(1)
    raw = load(path)
    rows = []
    prep = {}
    for kind in TRANSFORMS:
        t = now()
        tr, val = inputs(raw, kind)
        prep[kind] = now() - t
        for gain in [0.2, 0.45]:
            for proj in ["time", "space"]:
                m = Hear("pair", 113)
                start = now()
                set_weights(m.proj, basis(*tr, proj, gain))
                a = readout(m, tr, val, start)
                rows.append(dict(transform=kind, gain=gain, projection=proj, **a))
                print(
                    kind,
                    gain,
                    proj,
                    a["hit"],
                    a["ridge"],
                    round(a["seconds"], 2),
                    flush=True,
                )
    return dict(
        prep=prep,
        rows=rows,
        nval=len(val[1]),
        choice=max(range(len(rows)), key=lambda i: rows[i]["hit"]),
    )


if __name__ == "__main__":
    Path("hear_search.json").write_text(
        json.dumps(screen(sys.argv[1]), indent=2, allow_nan=False) + "\n"
    )
