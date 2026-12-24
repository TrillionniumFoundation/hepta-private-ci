"""Layerwise Fisher and covariance directions, then closed-form ridge. No teacher."""

import argparse
import json
from pathlib import Path
from time import process_time as clock

import numpy as np
from scipy.linalg import eigh
import torch
from torch.nn.functional import one_hot

from roll_cell import MODES
from roll_native import native, binary, parameters
from roll_har import BATCH, RIDGE, Encoder, load, output, pool, info
from roll_log import log_pool
from roll_write import write

ARMS = (*MODES, "lif", "tanh", "ssm", "raw")


def regular(m):
    return m + 0.02 * max(1.0e-9, np.trace(m) / len(m)) * np.eye(len(m))


def filters(x, labels):
    """Each class has equal total weight in the generalized eigenproblems."""
    k = x.shape[-1]
    z = labels.numpy()
    centers = []
    within = []
    varying = []
    for cls in range(6):
        seq = x.numpy()[z == cls].astype(np.float64)
        means = seq.mean(1)
        center = means.mean(0)
        centers.append(center)
        a = means - center
        within.append(a.T @ a / len(a))
        b = (seq - means[:, None]).reshape(-1, k)
        varying.append(b.T @ b / len(b))
    avg = np.mean(centers, 0)
    means = np.stack(centers) - avg
    between = means.T @ means / len(means)
    pooled = np.mean(within, 0)
    metric = regular(pooled)
    vals, vec = eigh(between, metric)
    rows = list(vec.T[:-5:-1])
    residuals = []

    def check(mat, base, v, lam):
        residuals.append(
            float(np.linalg.norm(mat @ v - lam * (base @ v)) / (1 + np.linalg.norm(mat @ v)))
        )

    for j in range(1, 5):
        check(between, metric, vec[:, -j], vals[-j])
    for c in range(6):
        one = regular(varying[c])
        other = regular((np.sum(varying, 0) - varying[c]) / 5)
        values, basis = eigh(one, other)
        for j in (0, -1):
            check(one, other, basis[:, j], values[j])
            rows.append(basis[:, j])
    # A deterministic sign convention. Size currents in class-balanced population SD.
    w = np.stack(rows, axis=1)
    signs = np.sign(w[abs(w).argmax(0), np.arange(w.shape[1])])
    covariance = pooled + between + np.mean(varying, 0)
    sd = np.sqrt(np.sum(w * (covariance @ w), 0).clip(1e-12))
    w = w * (0.65 * signs / sd)
    return np.vstack((w, -avg @ w)), max(residuals)


def stage(net, x, layer):
    return torch.cat([native(layer(z), mode=net.arm)[0] / net.scale for z in x.split(BATCH)])


def arrange(net, x, y, count):
    mark = clock()
    w, r = filters(x, y)
    write(net.embed, w)
    first = stage(net, x, net.embed)
    middle = clock()
    if count == 2:
        w, s = filters(first, y)
    else:
        w = np.vstack((np.eye(16), np.zeros(16)))
        s = 0.0
    write(net.out, w)
    second = stage(net, first, net.out)
    return second, [r, s], [middle - mark, clock() - middle]


def readout(f, y, v, z):
    f = f.double()
    v = v.double()
    mu = f.mean(0)
    sd = f.std(0, correction=0).clamp_min(1e-4)
    x = (f - mu) / sd
    target = one_hot(y, 6).double()
    m = target.mean(0)
    xx = x.T @ x / len(x)
    xy = x.T @ (target - m) / len(x)
    eye = torch.eye(len(xx), dtype=xx.dtype)
    rows = []
    for penalty in RIDGE:
        coeff = torch.linalg.solve(xx + penalty * eye, xy)
        w = coeff / sd[:, None]
        bias = m - mu @ w
        right = int(((v @ w + bias).argmax(1) == z).sum())
        residual = float(((xx + penalty * eye) @ coeff - xy).abs().max())
        rows.append((right, penalty, w.float(), bias.float(), residual))
    chosen = max(rows, key=lambda e: e[0])
    return chosen, [r[0] for r in rows]


@torch.no_grad()
def one(arm, depth, metric, data):
    train, val, test = data
    reduce = log_pool if metric == "log" else pool
    start = clock()
    if arm == "raw":
        f = reduce(train[0])
        t = lambda z: reduce(z)
        err = []
        parts = []
    else:
        net = Encoder(arm)
        net.reduce = reduce
        h, err, parts = arrange(net, *train, depth)
        f = reduce(h)
        t = lambda z: output(net, z, features=True)
    v = t(val[0])
    (right, r, w, b, residual), selection = readout(f, train[1], v, val[1])
    if arm != "raw":
        net.head.weight.copy_(w.T)
        net.head.bias.copy_(b)
        right32 = int((net.head(v).argmax(1) == val[1]).sum())
    else:
        right32 = int(((v @ w + b).argmax(1) == val[1]).sum())
    cpu = clock() - start
    test_start = clock()
    if arm == "raw":
        logits = t(test[0]) @ w + b
        query = clock() - test_start
        params = {"weight": w.T.tolist(), "bias": b.tolist()}
    else:
        logits = output(net, test[0])
        query = clock() - test_start
        params = {k: v.tolist() for k, v in net.state_dict().items()}
    return dict(
        depth=depth,
        arm=arm,
        metric=metric,
        seconds=cpu,
        query=query,
        phases=parts,
        validation=right32,
        selected=right,
        ridge=r,
        selection=selection,
        residual=err + [residual],
        params=params,
        **info(logits, test[1]),
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("arm", choices=ARMS)
    opt = p.parse_args()
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    torch.manual_seed(97)
    train, val, test, key = load()
    binary()
    if opt.arm != "raw":
        parameters(opt.arm)
    runs = [(0, "log"), (0, "sd")] if opt.arm == "raw" else [(2, "log"), (1, "log"), (2, "sd")]
    for d, metric in runs:
        row = one(opt.arm, d, metric, (train, val, test))
        print(opt.arm, d, metric, row["validation"], row["right"], row["seconds"], flush=True)
        row["source"] = key
        Path(f"roll_spatial_{opt.arm}_{d}_{metric}.json").write_text(
            json.dumps(row, allow_nan=False) + "\n"
        )


if __name__ == "__main__":
    main()
