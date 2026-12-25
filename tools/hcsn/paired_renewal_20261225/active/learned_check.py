"""Train the complete 24-parameter marker in HIA, then infer from native quote pairs."""

import ctypes
import json
import math
import tempfile
import time
from pathlib import Path
import sys
import numpy as np
import torch
from learned_src import learn, recall, MEMORY, TANH, FIT
from native_src import Q
from native_check import build, rshift, lookup, digest
from quote_src import BOUND, BASE, HARMONIC, CURVE, MODEL
from quote_integer import numrate
from fit_quotes import coefficients
from quotes import boundary, Q0, DQ, B0
from paired import RHO
from selective import sample, SIZES

U = 1 << 16


def pack_constants():
    from quote_src import R, SHIFT

    f = np.zeros(MEMORY, dtype="<i8")
    f[TANH:] = np.rint(Q * np.tanh(np.arange(-6 * 2048, 6 * 2048 + 1) / 2048)).astype(
        "<i8"
    )
    f[HARMONIC:CURVE] = np.rint(
        Q * RHO / (2 * np.pi) * np.sin(2 * np.pi * np.arange(16385) / 16384)
    ).astype("<i8")
    f[CURVE:SHIFT] = np.rint(R * coefficients()[1].numpy().ravel()).astype("<i8")
    b = boundary(Q0 + DQ * torch.linspace(-1, 1, 8193, dtype=torch.float64)).numpy()
    f[SHIFT:BOUND] = np.rint(R * np.log(b / B0)).astype("<i8")
    f[BOUND:BASE] = np.rint((1 << 40) * b).astype("<i8")
    assert MODEL == TANH and (np.diff(f[BOUND:BASE]) > 2048).all()
    return f


def arrays(a):
    for b in a:
        if not b.flags.c_contiguous or b.dtype != np.int64 or b.nbytes > 1 << 20:
            raise ValueError("foreign array")


def fit(program, training):
    x, d, y = training
    x = np.ascontiguousarray(np.rint(x * U), dtype="<i8")
    signals = np.ascontiguousarray(np.column_stack((d, y)), dtype="<i8")
    result = np.full(FIT, -999, dtype="<i8")
    arrays((x, signals, result))
    start = time.perf_counter_ns()
    status = program(
        x.ctypes.data,
        x.nbytes,
        signals.ctypes.data,
        signals.nbytes,
        result.ctypes.data,
        result.nbytes,
    )
    elapsed = time.perf_counter_ns() - start
    if status:
        raise ValueError(("fit", status))
    total = np.einsum("ntd,nt,n->d", x, d, y)
    norm = math.isqrt(int(total @ total))
    w = np.sign(total) * ((np.abs(total) * Q) // norm)
    if not np.array_equal(result, np.r_[w, total, norm]):
        raise ValueError(("weight words", result, np.r_[w, total, norm]))
    return result[:24], elapsed


def version(x):
    v = x.clip(0, Q)
    return rshift(rshift(v * v, 22) * (3 * Q - 2 * v), 22).clip(0, Q)


def oracle(X, M):
    d = X[:, :, 24]
    score = rshift(X[:, :, :24] @ M[:24], 16)
    cue = version(score + Q // 2)
    state = np.zeros((len(d), 2), dtype=np.int64)
    phase = np.zeros(len(d), dtype=np.int64)
    for j in range(d.shape[1]):
        sign = d[:, j]
        for _ in range(6):
            m = rshift(state.sum(1), 1)
            same = version(m * sign * 60)
            k = 6 * (Q - rshift(cue[:, j] * (Q - same), 22))
            g = rshift(k * m, 22)
            p = lookup(M[TANH:], (g + 6 * Q).clip(0, 12 * Q - 1), 11)
            v = numrate(sign * round(0.09 * Q), p, M)
            new = (phase + v) % Q
            ac = lookup(M[HARMONIC:CURVE], new, 8) - lookup(M[HARMONIC:CURVE], phase, 8)
            state = rshift(state, 1) + np.stack((v + ac, v - ac), 1) - Q // 2
            phase = new
    price = lookup(M[BOUND:BASE], (state + Q).clip(0, 2 * Q - 1), 10)
    return price, state.sum(1) > 0


def predict(program, test, M):
    x, d, label = test
    if np.max(np.abs(x)) > 2 or not (np.abs(d) == 1).all() or np.abs(M[:24]).max() > Q:
        raise ValueError("caller values")
    X = np.ascontiguousarray(
        np.concatenate([np.rint(x * U), d[:, :, None]], 2), dtype="<i8"
    )
    Y = np.zeros((len(d), 2), dtype=np.int64)
    pred = np.full(len(d), -1, dtype=np.int64)
    arrays((X[0], Y, M))
    xp, mp, yp = X.ctypes.data, M.ctypes.data, Y.ctypes.data
    sx = X.strides[0]
    start = time.perf_counter()
    for i in range(len(d)):
        pred[i] = program(xp + i * sx, sx, mp, M.nbytes, yp + i * 16, 16)
    elapsed = time.perf_counter() - start
    ref, decision = oracle(X, M)
    if not np.array_equal(Y, ref) or not np.array_equal(pred, decision):
        raise ValueError(
            (
                "recall",
                np.max(np.abs(Y - ref)),
                (pred != decision).sum(),
                pred[:10],
                decision[:10],
            )
        )
    return dict(
        correct=int((pred == (label > 0)).sum()),
        size=len(pred),
        native_s=elapsed,
        quotes=digest(Y.tobytes()),
        predictions=np.packbits(pred.astype(np.uint8)).tobytes().hex(),
    )


def guards(a, b, M):
    x = np.ones((12, 24), dtype=np.int64)
    y = np.ones(13, dtype=np.int64)
    out = np.zeros(FIT, dtype=np.int64)

    def status():
        return a(
            x.ctypes.data,
            x.nbytes,
            y.ctypes.data,
            y.nbytes,
            out.ctypes.data,
            out.nbytes,
        )

    assert status() == 0
    y[-1] = 0
    assert status() == 255
    y[-1] = 1
    x[0, 0] = 2 * U + 1
    assert status() == 255
    x[:] = 0
    assert status() == 255
    assert (
        a(
            x.ctypes.data,
            x.nbytes - 1,
            y.ctypes.data,
            y.nbytes,
            out.ctypes.data,
            out.nbytes,
        )
        == 255
    )
    assert (
        a(x.ctypes.data, x.nbytes, y.ctypes.data, y.nbytes, x.ctypes.data, out.nbytes)
        == 4 << 32
    )
    assert b(x.ctypes.data, 200, M.ctypes.data, M.nbytes, out.ctypes.data, 16) == 255
    assert b(x.ctypes.data, 199, M.ctypes.data, M.nbytes, out.ctypes.data, 16) == 255
    assert (
        b(ctypes.c_void_p(), 200, M.ctypes.data, M.nbytes, out.ctypes.data, 16)
        == 2 << 32
    )
    return 9


def run(assembler):
    torch.set_num_threads(1)
    template = pack_constants()
    rows = []
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        for name in ["learn", "recall"]:
            (tmp / name).mkdir()
        a, ma = build(assembler, tmp / "learn", "learn.hepta", learn, "learn")
        b, mb = build(assembler, tmp / "recall", "recall.hepta", recall, "recall")
        checked = guards(a, b, template)
        for seed in range(20):
            g = np.random.default_rng(3024 + seed)
            axis = g.normal(size=24)
            axis /= np.linalg.norm(axis)
            tr = sample(g, axis, 256, 12)
            test = sample(g, axis, 512, 12)
            long = sample(g, axis, 128, 64)
            for n in SIZES:
                w, ns = fit(a, tuple(y[:n] for y in tr))
                M = template.copy()
                M[:24] = w
                r = predict(b, test, M)
                record = dict(seed=seed, n=n, native_train_ns=ns, w=w.tolist(), short=r)
                if n == 256:
                    record.update(long=predict(b, long, M))
                rows.append(record)
            print(seed, r["correct"], rows[-1]["long"]["correct"], flush=True)
    return dict(
        build=[ma, mb],
        guards=checked,
        template=digest(template.tobytes()),
        records=rows,
    )


if __name__ == "__main__":
    Path("learned.json").write_text(
        json.dumps(run(sys.argv[1]), separators=(",", ":"), allow_nan=False) + "\n"
    )
