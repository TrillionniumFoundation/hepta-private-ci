"""Compare encodings before exactly the same RBF readout, without test selection."""

import json
from pathlib import Path
import sys
import time

import numpy as np
import torch
import torch.nn.functional as F

from av import prepare
from extension import new_data
from paired import CURVE, decode, invert_speed, kernel, propagate, speed
from summarize import intervals

MODES = [
    "raw",
    "pooled",
    "lowpass",
    "speed",
    "flat",
    "contrast",
    "pair",
    "logistic",
    "pair_pooled",
]
PARTS = ["first", "first_new", "extra", "extra_new"]
TABLE = torch.tensor(CURVE["pieces"], dtype=torch.float64)


def calibrate():
    u = invert_speed(torch.tensor(0.5, dtype=torch.float64), TABLE).requires_grad_()
    (slope,) = torch.autograd.grad(speed(u, TABLE), u)
    return float(u.detach()), float(slope)


def transform(kind, x, center, slope):
    if kind == "raw":
        return x
    if kind == "pooled":
        return x.mean(1)
    if kind == "lowpass":
        return kernel(x.size(1), x) @ x
    v = (
        torch.sigmoid(slope * x)
        if kind == "logistic"
        else speed(center + 0.25 * x, TABLE)
    )
    if kind == "speed":
        return v
    if kind == "flat":
        return kernel(x.size(1), v) @ (2 * v - 1)
    wire, _ = propagate(v)
    if kind == "contrast":
        a, b = wire.chunk(2, -1)
        return (a - b) / 2
    if kind == "pair_pooled":
        return wire.mean(1)
    if kind in ("pair", "logistic"):
        return wire
    raise KeyError(kind)


def fit(training, tune):
    x, y = training
    xv, yv = tune
    mu = x.mean(0)
    scale = (x - mu).square().sum(1).mean().sqrt()
    basis = (x - mu) / scale

    def k(t):
        return (-0.5 * torch.cdist((t - mu) / scale, basis).square()).exp()

    train = k(x)
    valid = k(xv)
    labels = F.one_hot(y, 6).double()
    bias = labels.mean(0)
    history = {}
    best = -1
    for ridge in [0.001, 0.01, 0.1, 1.0]:
        factor = torch.linalg.cholesky(train + ridge * torch.eye(len(x), dtype=x.dtype))
        alpha = torch.cholesky_solve(labels - bias, factor)
        n = int(((valid @ alpha + bias).argmax(1) == yv).sum())
        history[str(ridge)] = n
        if n > best:
            best, penalty, weight = n, ridge, alpha
    return lambda t: (k(t) @ weight + bias).argmax(1).numpy(), penalty, history


def record(pred, truth, actor, den):
    h = [int(((truth == pred) & (actor == p)).sum()) for p in sorted(set(actor))]
    return dict(
        predictions="".join(map(str, pred)),
        hits=h,
        n=len(truth),
        score=sum(h) / (len(h) * den),
        observed=sum(h) / len(truth),
    )


def main(base, metadata, new, extra, out):
    torch.set_num_threads(1)
    (train, valid, one, two), a, g, _ = prepare(base, metadata)
    x, y, who, groups, _ = new_data(base, new, extra)
    test = [
        (s[0], s[1].numpy(), a[g == j], den)
        for j, s, den in [(2, one, 18), (3, two, 6)]
    ]
    for j, den in [(2, 36), (3, 12)]:
        test.append((x[groups == j], y[groups == j], who[groups == j], den))
    center, slope = calibrate()

    def features(name, t):
        return transform(name, t.double(), center, slope).flatten(1)

    observed = torch.cat([s[0] for s in test]).double()
    wire = transform("pair", observed, center, slope)
    v = decode(wire)
    direct = speed(center + 0.25 * observed, TABLE)
    forward = propagate(v)[0]
    inverse = float((direct - v).abs().max())
    replay = float((forward - wire).abs().max())
    if max(inverse, replay) > 1e-12:
        raise ValueError("round trip")
    rows = {}
    for kind in MODES:
        begin = time.perf_counter()
        z = features(kind, train[0])
        model, penalty, counts = fit(
            (z, train[1]), (features(kind, valid[0]), valid[1])
        )
        end = time.perf_counter()
        predictions = [model(features(kind, item[0])) for item in test]
        r = dict(
            fit=end - begin,
            predict=time.perf_counter() - end,
            penalty=penalty,
            validation=counts,
            width=z.size(1),
        )
        for part, p, (_, t, actors, n) in zip(PARTS, predictions, test):
            r[part] = record(p, t, actors, n)
        rows[kind] = r
        print(kind, *(round(r[p]["score"], 5) for p in PARTS), flush=True)
    earlier = json.loads(Path("extended.json").read_text())
    rp = rows["raw"]
    combined = np.empty(len(x), dtype=int)
    for j, key in [(2, "extra"), (3, "extra_new")]:
        combined[groups == j] = list(map(int, rp[key]["predictions"]))
    if {r["predictions"] for r in earlier["records"] if r["arm"] == "rbf"} != {
        "".join(map(str, combined))
    }:
        raise ValueError("reference prediction drift")
    for key, (_, _, _, den) in zip(PARTS, test):
        for r in rows.values():
            r[key]["pair_minus"] = intervals(
                np.asarray(rows["pair"][key]["hits"]) / den,
                np.asarray(r[key]["hits"]) / den,
            )
    info = dict(
        center=center,
        slope=slope,
        decoded=inverse,
        replay=replay,
        rbf_extra=526,
        rows=rows,
    )
    Path(out).write_text(
        json.dumps(info, allow_nan=False, separators=(",", ":")) + "\n"
    )


if __name__ == "__main__":
    main(*sys.argv[1:])
