"""Paired, deterministic boundary regression on source-only SHD normalizations."""

import random
import argparse
import json
from time import process_time as cpu, perf_counter as wall
from pathlib import Path
from hashlib import sha256
import torch
from torch.nn import functional as fun
from nominal_edit import pack, metrics
import restart_native as flow

METHODS = ("linear", "literal", "inverse", "forward", "bp", "momentum")


def bias(x):
    return torch.cat((x.double(), x.new_ones((*x.shape[:2], 1), dtype=torch.double)), 2)


def basis(x, local):
    # Householder QR in double, with a rank-revealing fallback for empty bands.
    y = bias(x)
    mat = y.transpose(0, 1).contiguous() if local else y.flatten(0, 1).unsqueeze(0)
    q, r = torch.linalg.qr(mat, mode="reduced")
    a, s, b = torch.linalg.svd(r, full_matrices=False)
    live = s > s[:, 0:1] * 1e-10
    left = (q @ a) * live[:, None, :]
    right = b.transpose(1, 2) * torch.where(live, s.reciprocal(), 0.0)[:, None, :]
    assert (mat @ right - left).abs().max() < 1e-7
    return (
        left,
        right,
        live.sum(-1).tolist(),
        float((s[:, 0] / s.gather(1, (live.sum(-1) - 1)[:, None])[:, 0]).max()),
    )


def apply(x, w):
    if len(w) == 1:
        return x @ w[0]
    return (x.transpose(0, 1) @ w).transpose(0, 1).contiguous()


def train(q, back, target, key):
    n, t, d = target.shape

    def down(r):
        v = r.transpose(0, 1) if len(q) > 1 else r.reshape(1, n * t, d)
        return q.transpose(1, 2) @ v

    def up(v):
        a = q @ v
        return a.transpose(0, 1).contiguous() if len(q) > 1 else a.view(n, t, d)

    start, begin = cpu(), wall()
    history = []
    steptimes = []
    if key in ("linear", "literal", "inverse"):
        if key == "inverse":
            # Only 20 possible sequences. Decode each once, then gather.
            codes = 2 * (torch.eye(20, dtype=torch.double) - 0.05)
            u = flow.logflow(codes[:, None].expand(-1, t, -1), "read")
            target0 = u[target[:, 0].argmax(-1)]
            v = down(target0)
        else:
            v = down(target)
    else:
        v = q.new_zeros((len(q), q.shape[-1], d))
        old = v
        for _ in range(12):
            if key == "forward":
                r = flow.logflow(up(v)) - target
                z = v - 0.573835 * down(r)
            else:
                p = (v + (0.48 * (v - old) if key == "momentum" else 0.0)).detach().requires_grad_()
                r = flow.logflow(up(p)) - target
                grad = torch.autograd.grad(r, p, grad_outputs=r.detach())[0]
                z = p.detach() - 0.23 * grad
            history.append(float(r.detach().square().sum()))
            old, v = v, z
            steptimes.append(cpu() - start)
    weights = back @ v
    elapsed, actual = cpu() - start, wall() - begin
    return weights, dict(cpu=elapsed, wall=actual, pre=history, times=steptimes)


def bench(x, y, e, z, h, local, i):
    start, begin = cpu(), wall()
    q, right, rank, condition = basis(x, local)
    target = (
        2 * (fun.one_hot(y, 20).double() - 0.05)[:, None, :].expand(-1, x.shape[1], -1).contiguous()
    )
    setup, total = cpu() - start, wall() - begin
    base = float(target.square().sum())
    order = list(METHODS)
    random.Random(1211 + i + 72 * int(local)).shuffle(order)
    rows = {}
    for key in order:
        w, res = train(q, right, target, key)

        def read(inp):
            u = apply(bias(inp), w)
            return u if key == "linear" else flow.logflow(u)

        pred = read(x)
        diff = pred - target
        b = diff.transpose(0, 1) if local else diff.reshape(1, -1, 20)
        residual = q.transpose(1, 2) @ b
        start = cpu()
        scores = read(e).sum(1)
        eval_time = cpu() - start
        assert torch.isfinite(w).all() and torch.isfinite(diff).all()
        rows[key] = dict(
            **res,
            **metrics(scores, z, h),
            query=eval_time,
            weights=sha256(w.contiguous().numpy().tobytes()).hexdigest(),
            norm=float(w.norm()),
            error=float(diff.square().sum()),
            projected=float(residual.square().sum()),
            train=int((pred.sum(1).argmax(1) == y).sum()),
        )
        print(
            local,
            key,
            rows[key]["right"],
            rows[key]["error"] / base,
            elapsed(res, setup),
            flush=True,
        )
    return dict(rank=rank, condition=condition, setup=setup, wall=total, base=base, rows=rows)


def elapsed(r, t):
    return round(t + r["cpu"], 4)


def main():
    torch.set_num_threads(1)
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("fold", type=int, choices=range(-1, 5))
    args = p.parse_args()
    idx = args.fold
    x, y, _, e, z, h = pack(args.root, "official" if idx < 0 else "fold", max(0, idx))
    start = cpu()
    flow.binary()
    flow.constants()
    compile_time = cpu() - start
    start = cpu()
    q, b, _, _ = basis(x[:256], True)
    a = (
        2
        * (fun.one_hot(y[:256], 20).double() - 0.05)[:, None, :]
        .expand(-1, x.shape[1], -1)
        .contiguous()
    )
    for k in METHODS:
        train(q, b, a, k)
    warm = cpu() - start
    doc = dict(
        index=idx,
        counts=torch.bincount(h, minlength=12).tolist(),
        compile=compile_time,
        warm=warm,
        train=len(x),
        test=len(e),
        shared=bench(x, y, e, z, h, False, idx),
        local=bench(x, y, e, z, h, True, idx),
    )
    (args.out / f"restart_trial_{idx}.json").write_text(json.dumps(doc, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
