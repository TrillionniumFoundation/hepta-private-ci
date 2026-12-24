"""Use the genuine HIA checked product in the post-ridge correction on SHD.

The host handles quantization, powers of two, input validation, class comparisons,
and fallback. Every pair of byte-plane weighted sums is executed in HIA.
"""

import argparse
import ctypes as ct
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import subprocess
import sys
import tempfile
from time import process_time
import numpy as np
import torch
from hia_moments import OBJECT
from score_adapter import weights, digest
from score_edit import edit, collect
from score_apply import fit_double
from speech_projection import geometry
from shd_bench import model, SEEDS
from progress_bench import features

HERE = Path(__file__).resolve().parent


def build(obj=None):
    with tempfile.TemporaryDirectory() as temp:
        if obj is None:
            obj = Path(temp) / "score.o"
            subprocess.run(
                [
                    sys.executable,
                    "-c",
                    "from hepta.cli import hia_main;raise SystemExit(hia_main())",
                    "build",
                    str(HERE / "moment_pair.hepta"),
                    "-o",
                    str(obj),
                ],
                check=True,
                stdout=subprocess.DEVNULL,
            )
        if sha256(obj.read_bytes()).hexdigest() != OBJECT:
            raise ValueError("wrong HIA build")
        so = Path(temp) / "score.so"
        subprocess.run(
            [
                "cc",
                "-std=c11",
                "-fPIC",
                "-shared",
                "-O3",
                "-Wall",
                "-Wextra",
                "-Werror",
                str(obj),
                str(HERE / "score_dot.c"),
                "-o",
                str(so),
            ],
            check=True,
        )
        mod = ct.CDLL(str(so))
        u2 = np.ctypeslib.ndpointer(dtype=np.uint16, ndim=2, flags="C_CONTIGUOUS,ALIGNED")
        i8 = np.ctypeslib.ndpointer(dtype=np.int64, ndim=2, flags="C_CONTIGUOUS,ALIGNED,WRITEABLE")
        mod.hx_apply.argtypes = [u2, u2, ct.c_size_t, i8, ct.c_int]
        mod.hx_apply.restype = ct.c_int
        return mod


def raw(lib, X, W, via_hia):
    if X.ndim != 2 or X.shape[1] != 20 or len(X) > 65535 or W.shape != (20, 20):
        raise ValueError("expected bounded 20-way inputs")
    result = np.empty((len(X), 20), np.int64)
    if lib.hx_apply(X, W, len(X), result, int(via_hia)):
        raise ArithmeticError("invalid accumulator")
    return result


def limits(lib):
    g = np.random.default_rng(1331)
    x = g.integers(0, 65536, (932, 20), dtype="u2")
    w = g.integers(0, 65536, (20, 20), dtype="u2")
    for u in (x, w):
        u[0] = 0
        u[1] = 65535
        u[2] = 32768
        u[3] = [0, 65535] * 10
    ref = (x.astype(np.int64) - 32768) @ (w.astype(np.int64) - 32768).T
    for mode in (0, 1):
        assert np.array_equal(raw(lib, x, w, mode), ref)
    return int(ref.size)


def quant(x, bits):
    if bits not in (8, 12, 16) or not np.isfinite(x).all():
        raise ValueError("invalid quantization input")
    # Use exactly representable power-of-two factors and centered unsigned storage.
    peak = np.maximum(np.max(abs(x), axis=1, keepdims=True), 2.0**-40)
    if peak.max() > 2.0**20:
        raise ValueError("input outside the evaluated range")
    scale = np.exp2(np.ceil(np.log2(peak / ((1 << (bits - 1)) - 1))))
    r = np.rint(x / scale)
    assert np.max(abs(r)) <= 32767
    return np.ascontiguousarray(r + 32768, dtype=np.uint16), scale


def trial(lib, x, adapter, bits, y):
    W = adapter[:, :20].astype(np.float64)
    b = adapter[:, 20].astype(np.float64)
    a = x.astype(np.float64)
    ref = a @ W.T + b
    Q, U = quant(a, bits)
    P, V = quant(W, bits)
    expected = (Q.astype(np.int64) - 32768) @ (P.astype(np.int64) - 32768).T
    costs = [[], []]
    for j in range(9):
        for flag in (j % 2, 1 - j % 2):
            start = process_time()
            z = raw(lib, Q, P, flag)
            costs[flag].append(process_time() - start)
            if not np.array_equal(z, expected):
                raise ArithmeticError("incorrect dot product")
    approx = expected * (U * V.T) + b
    represented = (Q.astype(np.float64) - 32768) * U
    # |x w - xhat what| <= ex ||w||_1 + ew ||xhat||_1 .
    # FP64 guard uses a conservative absolute sum for the stored FP32 adapter.
    mass = abs(represented).sum(1, keepdims=True)
    error = 0.5 * (U * abs(W).sum(1) + mass * V.T)
    guard = 128 * np.finfo(np.float64).eps * (abs(a) @ abs(W.T) + abs(b) + abs(approx) + error + 1)
    error += guard
    if not np.all(np.abs(approx - ref) <= error):
        raise ArithmeticError("invalid score bound")
    pred = approx.argmax(1)
    winner = (approx - error)[np.arange(len(x)), pred]
    other = approx + error
    other[np.arange(len(x)), pred] = -np.inf
    uncertain = winner <= other.max(1)
    target = ref.argmax(1)
    hybrid = pred.copy()
    hybrid[uncertain] = ref[uncertain].argmax(1)
    assert np.array_equal(target, hybrid)
    return dict(
        bits=bits,
        rows=len(x),
        calls=len(x) * 400,
        pred=digest(pred.astype("u1").tobytes()),
        target=digest(target.astype("u1").tobytes()),
        raw_correct=int((pred == y).sum()),
        correct=int((target == y).sum()),
        changed=int((target != pred).sum()),
        fallback=int(uncertain.sum()),
        max_error=float(abs(approx - ref).max()),
        max_bound=float(error.max()),
        cpu_C=median(costs[0]),
        cpu_HIA=median(costs[1]),
        integer_sha=digest(expected.tobytes()),
    )


@torch.no_grad()
def run(root, lib):
    import chart_device as m

    tested = limits(lib)
    base = m.Learnable(70).float()
    x, y, e, z, h = features(root, "bands")
    original = json.loads((HERE / "score_results.json").read_bytes())
    rows = []
    for seed, prior in zip(SEEDS, original, strict=True):
        assert prior["seed"] == seed
        net = model(base, m, "hcsn", seed)
        A, Y = geometry(net, m, x, y, seed, 0)
        a = A.flatten(1)
        E = torch.cat([net.encode(v) for v in e.split(256)])
        for r, name in ((0.005, "standard"), (0.0005, "changed")):
            W, b = fit_double(a, Y, r, False)
            H = torch.nn.functional.linear(torch.cat((a, E)), W.float(), b.float())
            stat = collect(H[: len(y)], y).float()
            op = edit(stat)
            adapter = torch.cat([op.transform.T, op.offset[:, None]], 1).float().numpy()
            if seed == 11 and name == "standard":
                assert np.array_equal(weights()[1], adapter)
            scores = H[len(y) :].numpy()
            runs = [trial(lib, scores, adapter, bits, z.numpy()) for bits in (8, 12, 16)]
            reference = prior[name]["predictions"]["f32"]["pred"]
            rows.append(dict(seed=seed, r=r, runs=runs, reference=reference))
            print(
                seed,
                r,
                [(v["changed"], v["fallback"], v["target"] == reference) for v in runs],
                file=sys.stderr,
                flush=True,
            )
    return dict(hia=OBJECT, stress=tested, rows=rows)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("--object", type=Path)
    args = p.parse_args()
    torch.set_num_threads(1)
    print(json.dumps(run(args.root, build(args.object)), allow_nan=False, separators=(",", ":")))
