"""Check HIA machine code against independent integer recurrence and FP32 trained net."""

import ctypes
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import time

import numpy as np
import torch

from check_pair import PIN
from native_src import Q, VW, HW, MODEL, HEAD, TOTAL, make
from paired import speed, RHO
from panel import restore
from sensors import data


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def build(assembler, tmp, filename="classify.hepta", generate=make, symbol="classify"):
    src = Path(assembler).resolve()
    if (
        subprocess.check_output(
            ["git", "-C", str(src), "rev-parse", "HEAD"], text=True
        ).strip()
        != PIN
    ):
        raise ValueError("assembler version")
    subprocess.run(
        [
            "git",
            "-C",
            str(src),
            "diff",
            "--quiet",
            "HEAD",
            "--",
            "hepta",
            "docs/HIA_CORE_LOWERING_ABI.json",
        ],
        check=True,
    )
    sys.path.insert(0, str(src))
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program_native import emit_program_machine

    raw = Path(filename).read_bytes()
    if raw != generate().encode():
        raise ValueError("generated program differs")
    prog = assemble_program(raw)
    obj = emit_program_machine(prog, foreign_buffer_exports=((symbol, 1 << 20),))
    if obj.sha256 != digest(obj.object_bytes) or obj.exports != (symbol,):
        raise ValueError("object identity")
    so = tmp / "native.so"
    path = tmp / "native.o"
    path.write_bytes(obj.object_bytes)
    subprocess.run(
        [
            "cc",
            "-shared",
            "-Wl,-z,defs,-z,noexecstack,-z,relro,-z,now,--build-id=none",
            str(path),
            "-o",
            str(so),
        ],
        check=True,
    )
    lib = ctypes.CDLL(str(so))
    f = getattr(lib, symbol)
    f.argtypes = [ctypes.c_void_p, ctypes.c_size_t] * 3
    f.restype = ctypes.c_uint64
    return f, dict(
        pin=PIN,
        source=digest(raw),
        object_sha256=obj.sha256,
        profile=obj.profile,
        code_bytes=len(obj.text_bytes),
        size=len(obj.object_bytes),
        core=obj.core_sha256,
        assembler_identity=obj.implementation_sha256,
        shared=digest(so.read_bytes()),
    )


def rshift(x, n):
    return (x + (1 << (n - 1))) >> n


def lookup(table, i, bits):
    loc = i >> bits
    fraction = i & ((1 << bits) - 1)
    return table[loc] + rshift(fraction * (table[loc + 1] - table[loc]), bits)


def quant(a):
    a = np.asarray(a, dtype=np.float64)
    if not np.isfinite(a).all() or np.max(np.abs(a)) > 64:
        raise ArithmeticError("outside checked contract")
    return np.ascontiguousarray(np.rint(a * Q), dtype="<i8")


def pack(net):
    u = torch.linspace(-3, 3, 6 * 8192 + 1, dtype=torch.float64)
    v = speed(u, net.table).numpy()
    h = RHO / (2 * math.pi) * np.sin(2 * math.pi * np.arange(16385) / 16384)
    p = np.concatenate([q.detach().numpy().ravel() for q in net.parameters()])
    if p.size != VW or np.max(np.abs(p)) > 12:
        raise ArithmeticError("weights")
    m = quant(np.r_[p, v, h])
    if len(m) != MODEL or not (np.diff(m[VW:HW]) >= 0).all():
        raise ArithmeticError("tables")
    return m


def reference(X, M):
    """Integer oracle. Rounding to closest with half cases toward positive infinity."""
    n = len(X)
    result = np.zeros((n, TOTAL), dtype=np.int64)
    layers = result[:, :HEAD].reshape(n, 2, 9, 72)
    for j, (a, b) in enumerate([(0, 288), (312, 1464)]):
        w = M[a:b].reshape(24, -1)
        u = rshift(X @ w.T + Q * M[b : b + 24], 22)
        v = lookup(M[VW:HW], np.clip(u + 3 * Q, 0, 6 * Q - 1), 9)
        phi = v.cumsum(axis=1) % Q
        trail = lookup(M[HW:], phi, 8)
        ac = np.diff(trail, axis=1, prepend=0)
        impulse = np.concatenate([v + ac, v - ac], -1) - Q // 2
        block = layers[:, j]
        block[:, 1:, 48:] = phi
        for t in range(8):
            block[:, t + 1, :48] = rshift(block[:, t, :48], 1) + impulse[:, t]
        X = block[:, 1:, :48]
        if np.abs(X).max() > Q + 64:
            raise ArithmeticError("output")
    result[:, HEAD:] = rshift(
        X.sum(axis=1) @ M[1488:1776].reshape(6, 48).T + 8 * Q * M[1776:1782], 25
    )
    return result


def invoke(f, X, M, total=TOTAL):
    assert (
        X.flags.c_contiguous and M.flags.c_contiguous and X.dtype == M.dtype == np.int64
    )
    Y = np.empty((len(X), total), dtype=X.dtype)
    pred = np.empty(len(X), dtype=np.int64)
    x, m, y = X.ctypes.data, M.ctypes.data, Y.ctypes.data
    sx, sy = X.strides[0], Y.strides[0]
    for i in range(len(X)):
        pred[i] = f(x + i * sx, sx, m, M.nbytes, y + i * sy, sy)
    return Y, pred


def guards(f, x, m, total=TOTAL):
    y = np.full((total,), 47, dtype=np.int64)
    args = [x.ctypes.data, x.nbytes, m.ctypes.data, m.nbytes, y.ctypes.data, y.nbytes]
    for j in [1, 3, 5]:
        wrong = args.copy()
        wrong[j] -= 8
        assert f(*wrong) == 255 and (y == 47).all()
    assert f(*args[:4], m.ctypes.data, y.nbytes) == 4 << 32
    assert f(None, x.nbytes, *args[2:]) == 2 << 32
    assert f(x.ctypes.data, (1 << 20) + 1, *args[2:]) == 1 << 32
    return 6


@torch.inference_mode()
def run(asm, archive):
    torch.set_num_threads(1)
    model = restore(Path("weights.json"))
    x, y = data("cpu", Path(archive).read_bytes())[2]
    xf = x
    X, M = quant(x.numpy()), pack(model)
    rows = reference(X, M)
    with tempfile.TemporaryDirectory() as temp:
        f, info = build(asm, Path(temp))
        tests = guards(f, X[0], M)
        trial, preds = invoke(f, X, M)
        if not np.array_equal(trial, rows):
            raise ValueError(("integer mismatch", np.argwhere(trial != rows)[:10]))
        if not np.array_equal(preds, trial[:, HEAD:].argmax(1)):
            raise ArithmeticError("decision mismatch")
        metrics = []
        for j, layer in enumerate(model.body):
            vel = speed(layer(x), model.table)
            x, _ = model.layer(layer, x)
            states = trial[:, :HEAD].reshape(len(X), 2, 9, 72)[:, j, 1:]
            err = np.abs(x.numpy() - states[:, :, :48] / Q)
            phase = vel.cumsum(1).numpy() - states[:, :, 48:] / Q
            phase = np.abs(phase - np.rint(phase))
            metrics.append(
                dict(
                    wires_max=err.max(),
                    wires_mean=err.mean(),
                    phase_circle_max=phase.max(),
                )
            )
        logits = model.head(x.mean(1)).numpy()
        delta = np.abs(logits - trial[:, HEAD:] / Q)
        sorted_logits = np.sort(logits, axis=-1)
        margin = sorted_logits[:, -1] - sorted_logits[:, -2]
        mismatch = np.flatnonzero(preds != logits.argmax(1))
        if len(mismatch) and (margin[mismatch] > 2 * delta.max()).any():
            raise ArithmeticError("argmax bound")
        durations = {"hia": [], "fp32_one": [], "fp32_batch": []}
        for _ in range(3):
            a = time.perf_counter()
            invoke(f, X, M)
            b = time.perf_counter()
            for xi in xf.split(1):
                model(xi).argmax(-1)
            c = time.perf_counter()
            model(xf).argmax(-1)
            d = time.perf_counter()
            for key, tm in zip(durations, [b - a, c - b, d - c], strict=True):
                durations[key].append(tm)
        return dict(
            build=info,
            bytes_model=M.nbytes,
            sha_model=digest(M.tobytes()),
            sha_checkpoint=digest(Path("weights.json").read_bytes()),
            sha_predictions=digest(preds.astype("u1").tobytes()),
            sha_execution=digest(trial.tobytes()),
            guards=tests,
            subjects=9,
            n=len(y),
            max_input=float(np.abs(X).max() / Q),
            integer_words_checked=trial.size,
            integer_mismatch=0,
            activation=metrics,
            logit_max=delta.max(),
            logit_mean=delta.mean(),
            min_margin=float(margin.min()),
            margin_above_twice_error=int((margin > 2 * delta.max()).sum()),
            mismatch=mismatch.tolist(),
            correct=int((preds == y.numpy()).sum()),
            float_correct=int((logits.argmax(1) == y.numpy()).sum()),
            seconds=durations,
        )


if __name__ == "__main__":
    result = run(*sys.argv[1:])
    Path("native.json").write_text(json.dumps(result, allow_nan=False, indent=2) + "\n")
    print(result)
