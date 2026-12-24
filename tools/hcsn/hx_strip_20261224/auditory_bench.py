"""Interventions keep the stimulus, time positions, initialization and supervised objective fixed."""

import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import random
import sys
import time

import numpy as np
import torch
from torch import nn
from shd_bench import SEEDS, arrays, model, fit, write

TIMES = ("uniform", "quantiles", "relative")
CHANNELS = ("dual", "call", "put", "fresh", "point")
MATCHED = ("hcsn", "lif", "tanh", "attention", "write", "linear")


def inputs(root, name):
    x, y, _, e, z, h = arrays(root)
    if name == "uniform":
        return x, y, e, z, h
    info = json.loads(Path("auditory_clock.json").read_text())[name]
    with np.load(root / (name + ".npz"), allow_pickle=False) as f:
        a, b = f["arr_0"], f["arr_1"]
    if [sha256(q.tobytes()).hexdigest() for q in (a, b)] != info["digest"]:
        raise ValueError("changed clock features")
    a, b = (torch.from_numpy(q).float().log1p() for q in (a, b))
    sd, center = torch.std_mean(a, (0, 1), correction=0)
    scale = sd.clamp_min(1e-3)
    return (a - center) / scale, y, (b - center) / scale, z, h


class Fresh(nn.Module):
    """Each active population lives for one time step. Distance is exactly .2 at input."""

    def __init__(self, op):
        super().__init__()
        h = op.pairs[:, 95:98, 1]
        self.register_buffer("field", op.anchor + h @ h.new_tensor([0.125, 0.75, 0.125]))
        self.register_buffer("offset", op.offset.clone())
        self.register_buffer("mix", op.mix.clone())

    def forward(self, x):
        t = 256 * (0.1 + 0.07 * x.tanh())
        k = (t + 0.5).floor()
        u = t - k
        i = k.long()
        value = self.field[i] + 0.5 * (
            (0.5 - u).square() * (self.field[i - 1] - self.field[i])
            + (0.5 + u).square() * (self.field[i + 1] - self.field[i])
        )
        return self.mix @ (0.08775 * value.tanh() - self.offset)


def transport(m, mode):
    if mode == "point":
        return nn.Tanh()
    op = m.FastNet(70, True).transport.double()
    s, c, p = m.SmoothTable().bank[0].double()
    c0, p0 = m.SmoothTable().rest
    if mode == "call":
        op.pairs[..., 1] = 8 * c
        op.anchor = float(-8 * c0)
    elif mode == "put":
        op.pairs[..., 1] = 6 * (p - s)
        op.anchor = float(6 - 6 * p0)
    elif mode not in ("dual", "fresh"):
        raise ValueError("unknown channel")
    center, mix, _ = m.basis(mode)
    op.offset.copy_(center[None, :, None])
    op.mix.copy_(mix)
    return Fresh(op) if mode == "fresh" else op


def numerical(m, op, mode):
    from cohort import evolve, SmoothTable

    if mode == "point":
        return None
    gen = torch.Generator().manual_seed(940)
    x = torch.randn(13, 8, 7, dtype=torch.double, generator=gen, requires_grad=True)
    v = torch.randn(x.size(), dtype=x.dtype, generator=gen)
    z = evolve(SmoothTable(), x, mode)[0]
    target = op.mix @ (z - op.offset)
    actual = op(x)
    a, b = [torch.autograd.grad(q, x, v)[0] for q in (target, actual)]
    errors = [float((target - actual).detach().abs().max()), float((a - b).norm() / a.norm())]
    if max(errors) > 1e-8:
        raise ArithmeticError((mode, errors))
    return errors


class Stack(nn.Module):
    def __init__(self, source, op):
        super().__init__()
        self.blocks = source.blocks
        self.head = source.head
        self.flow = op

    def forward(self, x):
        for block in self.blocks:
            x = self.flow(block(x))
        return self.head(x.flatten(1))


def experiment(root, name, seeds, smoke):
    import chart_device as m

    torch.set_num_threads(1)
    tick = time.process_time
    x, y, e, z, h = inputs(root, name)
    t = tick()
    base = m.Learnable(70).float()
    ops = {k: transport(m, k) for k in CHANNELS}
    verify = {k: numerical(m, v, k) for k, v in ops.items()}
    for q in ops.values():
        q.float()
    if smoke:
        x, y = x[:300], y[:300]
        e, z, h = e[:125], z[:125], h[:125]
    for kind in ("hcsn", "attention"):
        fit(model(base, m, kind, 0), x[:32], y[:32], 0, 1)
    setup = tick() - t
    rows = []
    for seed in seeds:
        plan = list(CHANNELS)
        if name != "uniform":
            plan.extend(MATCHED)
        random.Random(seed + 19).shuffle(plan)
        for kind in plan:
            if kind in ops:
                net = Stack(model(base, m, "tanh", seed), deepcopy(ops[kind]))
            else:
                net = model(base, m, kind, seed)
            t = tick()
            if kind in ("write", "linear"):
                check = write(net, m, kind, x, y, seed)
                losses = []
            else:
                losses = fit(net, x, y, seed, 1 if smoke else 12)
                check = None
            train = tick() - t
            with torch.no_grad():
                net.eval()
                t = tick()
                score = torch.cat([net(v) for v in e.split(256)])
                pred = score.argmax(-1)
                cpu = tick() - t
                if not score.isfinite().all():
                    raise ValueError("nonfinite scores")
                same = pred == z
                speakers = torch.bincount(h[same], minlength=12).tolist()
                row = dict(
                    seed=seed,
                    method=kind,
                    n=sum(p.numel() for p in net.parameters()),
                    fit=train,
                    query=cpu,
                    losses=losses,
                    check=check,
                    speakers=speakers,
                    correct=int(same.sum()),
                    pred=sha256(pred.byte().numpy().tobytes()).hexdigest(),
                )
                print(
                    name, seed, kind, row["correct"], round(train, 3), file=sys.stderr, flush=True
                )
                rows.append(row)
    return dict(
        clock=name,
        smoke=smoke,
        threads=1,
        torch=str(torch.__version__),
        verify=verify,
        setup=setup,
        results=rows,
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("root", type=Path)
    ap.add_argument("clock", choices=TIMES)
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--seeds", nargs="+", type=int, choices=SEEDS, default=SEEDS)
    args = ap.parse_args()
    print(
        json.dumps(
            experiment(args.root, args.clock, args.seeds, args.smoke),
            allow_nan=False,
            separators=(",", ":"),
        )
    )
