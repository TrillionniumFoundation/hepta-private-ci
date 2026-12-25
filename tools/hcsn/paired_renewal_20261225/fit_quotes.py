"""Bicubic instantaneous repricing for BP. Replay held-out logits in full precision."""

import copy
import json
import math
from pathlib import Path
import random
import sys
import time

import numpy as np
import torch
from torch import nn

from bench import SEEDS, build, fit, assess
from paired import RHO, CENTER, SCALE
from quotes import B0, BPRIME, Q0, DQ, boundary, fields, velocity, QuotedNetwork
from sensors import data
from summarize import intervals

NQ, NX = 12, 100
H = torch.tensor(
    [[1, 0, 0, 0], [0, 1, 0, 0], [-3, -2, 3, -1], [2, 1, -2, 1]], dtype=torch.float64
)


def diff(value, wrt):
    return torch.autograd.grad(value.sum(), wrt, create_graph=True)[0]


def coefficients():
    t = torch.linspace(-1.0, 1.0, NQ + 1, dtype=torch.float64, requires_grad=True)
    mark = (boundary(Q0 + DQ * t) - B0) / (DQ * BPRIME)
    grad = diff(mark, t) * (2 / NQ)
    quote = torch.stack([mark[:-1], grad[:-1], mark[1:], grad[1:]], 1) @ H.T
    grid = torch.linspace(0.0, 0.5, NX + 1, dtype=t.dtype)
    m, x = [
        a.detach().clone().requires_grad_()
        for a in torch.meshgrid(t, grid, indexing="ij")
    ]
    q = Q0 + DQ * m
    call, put, _ = fields(q, x, boundary(q))
    y = put - call
    ym = diff(y, m) * (2 / NQ)
    yx = diff(y, x) * (0.5 / NX)
    ymx = diff(ym, x) * (0.5 / NX)

    def xrow(f, derivative):
        return torch.stack(
            [f[:, :-1], derivative[:, :-1], f[:, 1:], derivative[:, 1:]], -1
        )

    v, d = xrow(y, yx), xrow(ym, ymx)
    jets = torch.stack([v[:-1], d[:-1], v[1:], d[1:]], 2)
    return quote.detach(), (H @ jets @ H.T).detach()


def coord(v, max_index):
    k = v.clamp(0.0, max_index)
    i = k.to(torch.long).clamp(max=max_index - 1)
    return i, k - i


def cubic(rows, u):
    a, b, c, d = rows.unbind(-1)
    return a + u * (b + u * (c + u * d))


class Model(nn.Module):
    def __init__(self, net, tables, feedback):
        super().__init__()
        self.body = net.body
        self.head = net.head
        self.feedback = feedback
        self.register_buffer("marks", tables[0].to(self.head.weight))
        self.register_buffer("curve", tables[1].to(self.head.weight))

    def quote(self, m):
        i, t = coord((m + 1) * (NQ / 2), NQ)
        return cubic(self.marks[i], t)

    def rate(self, u, m):
        i, t = coord((m + 1) * (NQ / 2), NQ)
        shift = torch.log1p((DQ * BPRIME / B0) * cubic(self.marks[i], t))
        j, f = coord((CENTER - SCALE * u - shift) * (2 * NX), NX)
        target = cubic(self.curve[i, j], f.unsqueeze(-1))
        return cubic(target, t).relu().square().clamp_max(1.0)

    def block(self, u):
        m = torch.zeros_like(u[:, 0])
        phase = torch.zeros_like(m)
        h = torch.zeros_like(m)
        frames = []
        for z in u.unbind(1):
            v = self.rate(z, m if self.feedback else torch.zeros_like(m))
            ac = (
                (RHO / math.pi)
                * torch.sin(math.pi * v)
                * torch.cos(2 * math.pi * (phase + 0.5 * v))
            )
            phase = phase + v
            m = 0.5 * m + v - 0.5
            h = 0.5 * h + ac
            frames.append(torch.cat((m + h, m - h), 1))
        return self.quote(torch.stack(frames, 1))

    def forward(self, x):
        for layer in self.body:
            x = self.block(layer(x))
        return self.head(x.mean(1))


def interpolation_test(tables):
    seed = torch.Generator().manual_seed(846)
    net = Model(build("hx_bp", 113, "cpu").double(), tables, True)
    u = (
        8 * torch.rand(32768, dtype=torch.float64, generator=seed) - 6
    ).requires_grad_()
    m = (2 * torch.rand(len(u), dtype=u.dtype, generator=seed) - 1).requires_grad_()
    v = velocity(u, Q0 + DQ * m)
    w = net.rate(u, m)
    err = dict(
        points=len(u),
        speed=float((v - w).detach().abs().max()),
        boundary=float(
            (boundary(Q0 + DQ * m) - (B0 + DQ * BPRIME * net.quote(m)))
            .detach()
            .abs()
            .max()
        ),
    )
    for k, t in [("u", u), ("m", m)]:
        err[k] = float((diff(v, t) - diff(w, t)).detach().abs().max())
    if max(err["m"], err["u"]) > 5e-5 or err["speed"] > 1e-7 or err["boundary"] > 1e-10:
        raise ValueError(err)
    return err


@torch.no_grad()
def exact(net, test):
    x, y = test
    fast = net(x)
    full = QuotedNetwork(copy.deepcopy(net).double(), net.feedback)
    outputs = torch.cat([full(t.double()) for t in x.split(512)])
    if not torch.isfinite(outputs).all():
        raise ValueError("nonfinite precise scores")
    return dict(
        changed=int((fast.argmax(1) != outputs.argmax(1)).sum()),
        correct=int((outputs.argmax(1) == y).sum()),
        max_logit_error=float((fast - outputs).abs().max()),
    )


def run(archive, out):
    torch.set_num_threads(1)
    train, valid, test, people = data("cpu", Path(archive).read_bytes())
    start = time.perf_counter()
    tabs = coefficients()
    meta = dict(
        seconds_table=time.perf_counter() - start,
        interpolation=interpolation_test(tabs),
        records=[],
    )
    print(meta, flush=True)
    for flag in (False, True):
        model = Model(build("hx_bp", 53, "cpu"), tabs, flag)
        fit(
            model, "quote_bp", [a[:256] for a in train], [a[:128] for a in valid], 53, 1
        )
    for seed in SEEDS:
        flags = [False, True]
        random.Random(seed).shuffle(flags)
        for feedback in flags:
            model = Model(build("hx_bp", seed, "cpu"), tabs, feedback)
            arm = "feedback_bp" if feedback else "output_bp"
            rec = fit(model, arm, train, valid, seed)
            rec.update(assess(model, test, people))
            rec["precise"] = exact(model, test)
            meta["records"].append(rec)
            print(
                arm,
                seed,
                rec["validation"],
                rec["test"],
                rec["seconds"],
                rec["precise"],
                flush=True,
            )
            Path(out).write_text(
                json.dumps(meta, allow_nan=False, separators=(",", ":")) + "\n"
            )
    old = json.loads(Path("har_cpu.json").read_text())["records"]
    records = meta["records"] + [r for r in old if r["arm"] == "hx_bp"]
    actor = {}
    for arm in ["hx_bp", "output_bp", "feedback_bp"]:
        rows = [r for r in records if r["arm"] == arm]
        actor[arm] = np.mean(
            [[n / m for _, (n, m) in sorted(r["subjects"].items())] for r in rows], 0
        )
    meta["feedback_minus"] = {
        a: intervals(actor["feedback_bp"], r) for a, r in actor.items()
    }
    Path(out).write_text(
        json.dumps(meta, allow_nan=False, separators=(",", ":")) + "\n"
    )


if __name__ == "__main__":
    run(*sys.argv[1:])
