"""Evaluate every delayed affine selector and both stopping boundaries at every position."""

import argparse
import ctypes as ct
import json
from pathlib import Path
import subprocess
import tempfile
from time import process_time
import numpy as np
from scipy.special import softmax
import restart_compile as model
import restart_native as native
from restart_wire import constants

BASE = Path(__file__).resolve().parent


def library():
    with tempfile.TemporaryDirectory() as root:
        lib = Path(root) / "selectors.so"
        subprocess.run(
            [
                "c++",
                "-std=c++17",
                "-O3",
                "-ffp-contract=off",
                "-fno-math-errno",
                "-fPIC",
                "-shared",
                "-Wall",
                "-Wextra",
                "-Werror",
                str(BASE / "restart_select.cpp"),
                "-o",
                str(lib),
            ],
            check=True,
        )
        f = ct.CDLL(str(lib)).read_selectors

    def grid(typ, n, write=False):
        return np.ctypeslib.ndpointer(
            dtype=typ, ndim=n, flags="C_CONTIGUOUS,ALIGNED" + (",WRITEABLE" if write else "")
        )

    f.argtypes = [
        grid(np.float64, 3),
        grid(np.int32, 2),
        grid(np.float64, 2),
        grid(np.float64, 1),
        grid(np.float64, 1),
        grid(np.float64, 1),
        grid(np.float64, 2, True),
        grid(np.float64, 1, True),
    ] + [ct.c_int] * 3
    f.restype = ct.c_int
    return f


def matrix(net):
    bias, layers = net
    lags = []
    weights = []
    for h, layer in enumerate(layers, 1):
        codes = np.full((len(layer.key), 4), -1, np.int32)
        for j in range(h):
            codes[:, j] = layer.key // (65**j) % 65
        lags.append(codes)
        weights.append(layer.weight)
    return np.vstack(lags), np.vstack(weights), bias


def dense(f, net, x):
    if x.ndim != 3 or x.shape[-1] != 65 or not np.all(np.isfinite(x)):
        raise ValueError("input")
    x = np.ascontiguousarray(x, dtype=np.float64)
    n, t, _ = x.shape
    lag, weight, bias = matrix(net)
    p, *_ = constants()
    tab = json.loads((BASE / "restart_table.json").read_text())
    table = np.array(tab["table"], float).ravel() / tab["unit"]
    coef = np.array([*native.theory.constants(), p.base, p.slope], float)
    out = np.empty((n * t, 65))
    report = np.empty(6)
    start = process_time()
    ret = f(x, lag, weight, bias, coef, table, out, report, n, t, len(lag))
    elapsed = process_time() - start
    if ret:
        raise ValueError(f"selector failed {ret}")
    return out, dict(
        rows=n,
        steps=t,
        cells=len(lag),
        pairs=n * t * len(lag),
        time=elapsed,
        peak=float(report[0]),
        low=float(report[1]),
        high=float(report[2]),
        inactive=int(report[3]),
        sum=float(report[4]),
        interior=float(report[5]),
    )


def replay(f, net, x, y, noise=0.0):
    q = model.symbolic(net, x)
    obs = np.eye(65)[x]
    if noise:
        rng = np.random.default_rng(22091)
        obs += rng.uniform(-noise, noise, obs.shape)
    out, meta = dense(f, net, obs)
    p = softmax(out, axis=1)
    top = p.argmax(1)
    scores = -np.log2(p[np.arange(len(p)), y.ravel()])
    meta.update(
        noise=noise,
        maximum=float(abs(q - p).max()),
        log=float(abs(np.log(q / p)).max()),
        changes=int((top != q.argmax(1)).sum()),
        bits=float(scores.mean()),
        right=int((top == y.ravel()).sum()),
        pred=model.m.digest(top.astype(np.uint8).tobytes()),
    )
    if noise <= 0.05:
        assert meta["peak"] < 0.518 and meta["interior"] < 1e-12 and meta["log"] < 1e-10
    print(meta, flush=True)
    return meta


def run(root):
    _, parts = model.m.load(root, "tiny")
    raw = (Path(root) / "boundary8.hxb").read_bytes()
    cf = json.loads(Path("restart_compile.json").read_text())
    assert model.m.digest(raw) == cf["cases"][-1]["sha"]
    net = model.unpack(raw)
    f = library()
    results = []
    for t in (256, 1024):
        x, y = model.data.split(parts[2], t)
        results.append(replay(f, net, x, y))
        for noise in (0.05, 0.12, 0.25):
            results.append(replay(f, net, x[: 1024 // t], y[: 1024 // t], noise))
    return dict(sha=model.m.digest(raw), results=results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root")
    args = parser.parse_args()
    Path("restart_select.json").write_text(
        json.dumps(run(args.root), allow_nan=False, indent=2) + "\n"
    )
