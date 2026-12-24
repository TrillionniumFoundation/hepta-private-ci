"""Measure an eight-frame fused feature map and its HIA ledger on the fixed kernel."""

import ctypes
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

import torch

from balance import Innovations
from holdout import arrays, DEFAULT, features, geometry, kernel, solve
from matched_cost import clock, elapsed
from cohort_fit import digest
from stock import OBJECT

HERE = Path(__file__).resolve().parent


def build(directory):
    obj, so = [Path(directory) / n for n in ("stock.o", "fused.so")]
    cli = [sys.executable, "-c", "from hepta.cli import hia_main; raise SystemExit(hia_main())"]
    subprocess.run(
        cli + ["build", str(HERE / "stock.hepta"), "-o", str(obj)],
        stdout=subprocess.DEVNULL,
        check=True,
    )
    if sha256(obj.read_bytes()).hexdigest() != OBJECT:
        raise RuntimeError("unexpected object")
    subprocess.run(
        [
            "cc",
            "-std=c11",
            "-Wall",
            "-Wextra",
            "-Werror",
            "-O3",
            "-ffp-contract=off",
            "-fPIC",
            "-shared",
            str(HERE / "fused.c"),
            str(obj),
            "-lm",
            "-o",
            str(so),
        ],
        check=True,
    )
    lib = ctypes.CDLL(str(so))
    op = lib.fused
    op.restype = ctypes.c_int
    op.argtypes = (
        [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_size_t]
        + [ctypes.c_void_p] * 4
        + [ctypes.c_int, ctypes.c_void_p]
    )
    return op


def forward(op, net, x, kind):
    if kind == "torch":
        return features(net, "white_dual", x)
    if kind not in ("hia", "c"):
        raise ValueError(kind)
    if x.ndim != 3 or x.shape[1] != 8:
        raise ValueError("fixed horizon only")
    n, _, d = x.shape
    x = x.contiguous()
    field = net.transport.fields
    params = [t.contiguous() for t in (field.bank, field.rest, net.offset, net.mix)]
    if [p.numel() for p in params] != [3 * 769 * 193, 2, 8, 64]:
        raise ValueError("unexpected field")
    if any(
        p.device.type != "cpu" or p.dtype != torch.double or p.requires_grad for p in [x] + params
    ):
        raise ValueError("CPU FP64 inference only")
    y = torch.empty(n, 8, d * 2, dtype=x.dtype)
    code = op(x.data_ptr(), n, d, *[p.data_ptr() for p in params], int(kind == "hia"), y.data_ptr())
    if code:
        raise ArithmeticError(code)
    return y.flatten(1)


def measure(op, r, kind):
    i, j, l = DEFAULT
    t = clock()
    net = Innovations("dual", 8)
    c = []
    for x, _, _ in r["views"].values():
        a = forward(op, net, x, kind)
        mu = a.mean(0)
        scale = (a - mu).square().sum(1).mean().sqrt()
        c.append(((a - mu) / scale, mu, scale))
    train = kernel([geometry(v, v) for v, _, _ in c], i, j)
    weights = solve(train, r["y"], l)
    fit = elapsed(t)
    t = clock()
    query = [
        geometry((forward(op, net, x, kind) - m) / s, v)
        for (_, _, x), (v, m, s) in zip(r["views"].values(), c)
    ]
    score = kernel(query, i, j) @ weights
    p = score.argmax(1)
    query = elapsed(t)
    return score, dict(engine=kind, pred=digest(p), fit=fit, query=query)


@torch.no_grad()
def run(op):
    r = arrays()
    torch.manual_seed(37)
    net = Innovations("dual", 8)
    x = torch.randn(96, 8, 136, dtype=torch.double)
    x[:2] = torch.tensor([-200.0, 200.0])[:, None, None]
    ref = forward(op, net, x, "torch")
    errors = {k: float((forward(op, net, x, k) - ref).abs().max()) for k in ["hia", "c"]}
    if errors["c"] > 1e-9 or errors["hia"] > 1e-4:
        raise ArithmeticError(errors)
    known = next(
        json.loads(line)
        for line in (HERE / "holdout.jsonl").read_text().splitlines()
        if json.loads(line).get("mode") == "white_dual"
    )["fixed"]
    engines = ["torch", "c", "hia"]
    anchor, _ = measure(op, r, "torch")
    for mode in engines[1:]:
        measure(op, r, mode)
    records = []
    for i in range(6):
        for mode in engines[i % 3 :] + engines[: i % 3]:
            scores, row = measure(op, r, mode)
            gap = float((scores - anchor).abs().max())
            changed = int((scores.argmax(1) != anchor.argmax(1)).sum())
            if gap > 1e-4 or not scores.isfinite().all():
                raise ArithmeticError((mode, gap))
            if mode == "torch" and row["pred"] != known["pred"]:
                raise ValueError("holdout mismatch")
            row.update(changed=changed, max_score=gap)
            records.append(row)
        print("round", i + 1, file=sys.stderr, flush=True)
    return dict(object=OBJECT, feature_values=ref.numel(), feature_max=errors, records=records)


if __name__ == "__main__":
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    with tempfile.TemporaryDirectory() as tmp:
        op = build(tmp)
        print(json.dumps(run(op), allow_nan=False, indent=2))
