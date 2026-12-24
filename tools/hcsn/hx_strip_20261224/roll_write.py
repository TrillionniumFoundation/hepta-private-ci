"""Observe two boundary streams, then solve only from the packet and calibration inputs."""

from copy import deepcopy
from dataclasses import dataclass
import argparse
import json
from pathlib import Path
import time

import numpy as np
import torch

from roll_cell import invert, run
from roll_har import SEEDS, Encoder, load, pool, output, info
from roll_native import native
from roll_teachers import restore

MODES = (
    "double",
    "single",
    "half",
    "fixed16",
    "fixed12",
    "fixed8",
    "gaps",
    "sub4",
    "start",
    "start16",
    "start12",
    "start8",
)
METHODS = ("plain", "weighted")


@dataclass
class Packet:
    first: np.ndarray
    second: np.ndarray
    keep: np.ndarray
    scores: np.ndarray
    mode: str


def observe(model, x, exact):
    if exact:
        model = deepcopy(model).double()
        x = x.double()
    step = run if exact else native
    p = step(model.embed(x))[0]
    q = step(model.out(p / model.scale))[0]
    out = model.head(pool(q / model.scale))
    return p.numpy().copy(), q.numpy().copy(), out.double().numpy().copy()


def sample(data, mode):
    a, b, y = data
    keep = np.ones(a.shape[1], dtype=bool)
    if mode == "gaps":
        for i in (24, 64, 96):
            keep[i : i + 8] = False
    if mode == "sub4":
        keep[1:] = np.arange(1, len(keep)) % 4 == 0
    if mode.startswith("start"):
        keep[1:] = False

    def quant(v):
        v = v[:, keep].astype(np.float64)
        if mode == "half":
            return v.astype(np.float16).astype(np.float64)
        if mode.startswith("fixed") or (mode.startswith("start") and mode != "start"):
            bits = int(mode[5:])
            unit = 0.34 / (2 ** (bits - 1) - 1)
            assert abs(v).max() <= 0.34
            return np.round(v / unit) * unit
        return v

    return Packet(quant(a), quant(b), keep, y.copy(), mode)


def filled(values, keep):
    if keep.all():
        return values
    idx = np.where(keep)[0]
    t = np.arange(len(keep))
    lo = idx[np.maximum(np.searchsorted(idx, t, side="right") - 1, 0)]
    hi = idx[np.minimum(np.searchsorted(idx, t), len(idx) - 1)]
    alpha = ((t - lo) / np.maximum(1, hi - lo))[None, :, None]
    return (
        values[:, np.searchsorted(idx, lo)] * (1 - alpha)
        + values[:, np.searchsorted(idx, hi)] * alpha
    )


def stable(keep):
    age = 10
    result = []
    for k in keep:
        age = age + 1 if k else 0
        result.append(age > 10)
    return np.asarray(result)


def matrix(x):
    z = np.asarray(x, dtype=np.float64).reshape(-1, x.shape[-1])
    return np.column_stack((z, np.ones(len(z))))


def write(layer, w):
    layer.weight.copy_(torch.tensor(w[:-1].T))
    layer.bias.copy_(torch.tensor(w[-1]))


def weights(layer):
    return np.vstack([layer.weight.detach().numpy().T, layer.bias.detach().numpy()])


def solve_hidden(features, drive, weighted):
    x = matrix(features)
    y = drive.reshape(-1, drive.shape[-1])
    if not weighted:
        w, _, rank, s = np.linalg.lstsq(x, y, rcond=None)
        assert rank == x.shape[1]
        return w, float(s[0] / s[-1])
    rows = []
    worst = 0.0
    for d in y.T:
        reliability = 1 - np.tanh(d) ** 2
        w, _, rank, s = np.linalg.lstsq(x * reliability[:, None], d * reliability, rcond=None)
        assert rank == x.shape[1]
        rows.append(w)
        worst = max(worst, float(s[0] / s[-1]))
    return np.stack(rows, 1), worst


def forward(net, x):
    kernel = run if x.dtype == torch.float64 else native
    p = kernel(net.embed(x))[0] / net.scale
    q = kernel(net.out(p))[0] / net.scale
    return pool(q).numpy()


def fit(x, packet, method):
    """No teacher, class labels, currents or fit diagnostics are arguments."""
    net = Encoder("roll")
    exact = packet.mode == "double"
    if exact:
        net = net.double()
        x = x.double()
    weighted = method == "weighted"
    keep = packet.keep
    anchor = weighted and stable(keep).sum() == 1
    p, q = (
        (packet.first[:, :1], packet.second[:, :1])
        if anchor
        else (filled(packet.first, keep), filled(packet.second, keep))
    )
    retained = stable(keep)[: p.shape[1]] if weighted else np.ones(p.shape[1], dtype=bool)

    def inverse(z):
        return invert(z, limit=np.tanh(15 if exact else 8), repair=True)

    d1, _, a = inverse(p)
    d2, _, b = inverse(q)
    w, c1 = solve_hidden(x.numpy()[:, : p.shape[1]][:, retained], d1[:, retained], weighted)
    write(net.embed, w)
    w, c2 = solve_hidden(p[:, retained] / net.scale, d2[:, retained], weighted)
    write(net.out, w)
    # Close the loop on the student's own features, including unobserved frames.
    f = forward(net, x)
    h = matrix(f)
    w, _, rank, s = np.linalg.lstsq(h, packet.scores, rcond=None)
    assert rank == h.shape[1]
    write(net.head, w)
    return (
        net,
        f,
        dict(used=int(retained.sum()), clipped=[a, b], condition=[c1, c2, float(s[0] / s[-1])]),
    )


def label_head(f, labels):
    x = matrix(f)
    y = np.eye(6)[labels.numpy()]
    std = x.std(0).clip(1e-4)
    std[-1] = 1.0
    reg = 0.001 * len(x) * std**2
    reg[-1] = 0
    return np.linalg.solve(x.T @ x + np.diag(reg), x.T @ y)


def assess(net, teacher, features, y, test, oracle):
    err = []
    for key in ("embed", "out", "head"):
        w = weights(getattr(teacher, key)).astype(float)
        delta = weights(getattr(net, key)).astype(float) - w
        err.append([float(abs(delta).max()), float(np.linalg.norm(delta) / np.linalg.norm(w))])
    net.float()
    f = output(net, test[0], features=True)

    def stats():
        record = info(net.head(f), test[1])
        record["flips"] = sum(v != u for v, u in zip(record["guesses"], oracle))
        return record

    scores = stats()
    write(net.head, label_head(features, y))
    return dict(parameter_error=err, scores=scores, labels=stats())


@torch.no_grad()
def trial(seed, modes):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    train, val, test, key = load()
    teacher = restore(seed)
    g = torch.Generator().manual_seed(seed + 999)
    idx = torch.randperm(len(train[0]), generator=g)[:512]
    x, y = train[0][idx], train[1][idx]
    ref = json.loads(Path(f"roll_har_{seed}.json").read_text())["arms"]["roll"]
    oracle = info(output(teacher, test[0]), test[1])["guesses"]
    assert oracle == ref["guesses"]
    observed = observe(teacher, x, False)
    records = {}
    for mode in modes:
        obs = sample(observe(teacher, x, True) if mode == "double" else observed, mode)
        for method in METHODS:
            name = mode + "_" + method
            start = time.process_time()
            net, f, meta = fit(x, obs, method)
            cpu = time.process_time() - start
            result = assess(net, teacher, f, y, test, oracle)
            records[name] = dict(cpu=cpu, frames=int(obs.keep.sum()), **meta, **result)
            print(
                seed,
                name,
                meta["used"],
                *[round(v[1], 7) for v in result["parameter_error"]],
                result["scores"]["flips"],
                result["labels"]["right"],
                round(cpu, 3),
                flush=True,
            )
    return dict(seed=seed, rows=len(y), source=key, observations=records)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("seed", type=int, choices=SEEDS)
    p.add_argument("dest", type=Path)
    p.add_argument("--modes", nargs="+", choices=MODES, default=MODES)
    opt = p.parse_args()
    result = trial(opt.seed, opt.modes)
    opt.dest.write_text(json.dumps(result, allow_nan=False) + "\n")
