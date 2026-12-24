"""Paired feature generation, with actor-disjoint tests and independent six-way evaluation."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import random
from time import process_time as tick

import torch
from torch import nn
import chart_device as m
from retrieval import inputs
from fusion import data
from holdout import arrays
from program_flow import _head, _axes
from quality import SEEDS

TASKS = ("A", "V", "ATI", "VTI")
METHODS = ("hcsn", "lif", "tanh", "attention", "write")
EXTRA = ("wide12", "wide16", "write_tanh", "frozen", "frozen_tanh")
CONTROLS = ("mean", "frame", "past")


def examples():
    if (
        sha256(Path(m.__file__).read_bytes()).hexdigest()
        != "b83dbe1265c2ad41a7f5ec05fe4458e45e331c0f48f2c366c55f2c52a4a48115"
    ):
        raise ValueError("regenerate chart_device.py")
    (A, V), g, u, ref = inputs()
    a, *_ = data()
    r = arrays()
    assert ref == r["inputs"]
    x = dict(A=A, V=V)
    for k, p, q in [("T", 109, 136), ("I", 36, 77)]:
        x[k] = torch.cat([a[k], r["new"][r["complete"], :, p:q]], 0).unflatten(0, (-1, 6))
    assert (x["T"] == x["T"][:, :1]).all()
    return {k: v.flatten(0, 1) for k, v in x.items()}, g, u, ref


def dimensions(d, out, minimum=4):
    target = (d + 1) * 24 + 25 * 24 + 96 + 25 * out

    def weights(w, f):
        return (d + 1) * w + 8 * w + 4 * w * w + 4 * w + (2 * w + 1) * f + w + 4 * w + (w + 1) * out

    choices = [
        (abs(weights(w, f) - target), abs(w - 16), w, f, weights(w, f))
        for w in range(minimum, 17 if minimum == 16 else 65, 4)
        for f in range(w, target // (2 * w + 1) + 2)
    ]
    return min(choices)[2:]


class Attention(nn.Module):
    def __init__(self, d, out, minimum=4):
        super().__init__()
        w, f, n = dimensions(d, out, minimum)
        self.input = nn.Linear(d, w)
        self.pos = nn.Parameter(0.1 * torch.randn(1, 8, w))
        self.block = nn.TransformerEncoderLayer(
            w, 4, f, dropout=0.0, activation="gelu", batch_first=True
        )
        self.head = nn.Linear(w, out)
        self.register_buffer("mask", torch.triu(torch.ones(8, 8, dtype=torch.bool), 1))
        assert sum(p.numel() for p in self.parameters()) == n

    def forward(self, x):
        return self.head(self.block(self.input(x) + self.pos, src_mask=self.mask))


class Cell(nn.Module):
    def __init__(self, d, out, mode):
        super().__init__()
        self.mode = mode
        self.base = m.Learnable(d) if mode in ("hcsn", "write") else m.Encoder(d, mode=mode)
        self.base.head = nn.Linear(24, out)
        self.float()

    def forward(self, x):
        if self.mode in ("hcsn", "write"):
            x = self.base.encode(x).unflatten(1, (8, 24))
        else:
            for f in self.base.blocks:
                x = self.base.layer(f(x))
        return self.base.head(x)


@torch.no_grad()
def write(net, x, y, seed, frozen=False):
    gen = torch.Generator().manual_seed(seed)
    target = y.double().flatten(1)
    target = target - target.mean(0)
    c = m.coefficients(net.contract_logit) if hasattr(net, "contract_logit") else None
    energy = []
    for i, layer in enumerate(net.blocks):
        if not frozen:
            sd, mu = torch.std_mean(x.double(), (0, 1), correction=0)
            sd = sd.clamp_min(0.001)
            W, meta = _axes(
                (x.double() - mu) / sd, target, 24, 0.005, gen, importance=0.75, whitening=0.0
            )
            energy.append(meta.retained)
            W = W * (0.2 / sd[:, None])
            layer.weight.copy_(W.T)
            layer.bias.copy_(-mu @ W)

        def apply(a):
            if c is None:
                return net.layer(layer(a))
            return net.mix @ (m.Adaptive.apply(layer(a), net.curve, net.anchor, c[i]) - net.offset)

        x = torch.cat([apply(a) for a in x.split(256)])
    residual, err = _head(net.head, x.reshape(-1, 1, 24), y.double().flatten(0, 1), 0.005)
    assert residual < 1e-9 and err < 1e-3
    return dict(retained=energy, residual=residual, error=err)


class Linear(nn.Module):
    @torch.no_grad()
    def __init__(self, x, y, mode):
        super().__init__()
        self.mode = mode
        self.layers = nn.ModuleList()
        if mode == "mean":
            self.level = nn.Parameter(y.double().mean(0), requires_grad=False)
        elif mode == "frame":
            self.append(x.flatten(0, 1), y.flatten(0, 1))
        elif mode == "past":
            for i in range(8):
                self.append(x[:, : i + 1].flatten(1), y[:, i])
        else:
            raise ValueError(mode)

    def append(self, x, y):
        self.layers.append(nn.Linear(x.size(1), y.size(1), dtype=torch.double))
        residual, err = _head(self.layers[-1], x.double()[:, None], y.double(), 0.005)
        assert max(residual, err) < 1e-8

    def forward(self, x):
        if self.mode == "mean":
            return self.level.expand(len(x), -1, -1)
        if self.mode == "frame":
            return self.layers[0](x.double())
        return torch.stack(
            [layer(x[:, : i + 1].double().flatten(1)) for i, layer in enumerate(self.layers)], 1
        )


def fit(mode, x, y, seed):
    torch.manual_seed(seed)
    if mode in CONTROLS:
        return Linear(x, y, mode), {}
    d, out = x.size(-1), y.size(-1)
    widths = {"attention": 4, "wide12": 12, "wide16": 16}
    cell = {"write_tanh": "tanh", "frozen_tanh": "tanh", "frozen": "hcsn"}.get(mode, mode)
    net = Attention(d, out, widths[mode]) if mode in widths else Cell(d, out, cell)
    if mode.startswith(("write", "frozen")):
        return net.eval(), write(net.base, x, y, seed, frozen=mode.startswith("frozen"))
    optimizer = torch.optim.AdamW(net.parameters(), lr=0.004, weight_decay=0.01)
    gen = torch.Generator().manual_seed(seed + 333)
    losses = []
    for _ in range(18):
        total = 0.0
        for idx in torch.randperm(len(x), generator=gen).split(128):
            optimizer.zero_grad(set_to_none=True)
            loss = (net(x[idx]) - y[idx]).square().mean()
            loss.backward()
            optimizer.step()
            total += float(loss.detach()) * len(idx) / len(x)
        losses.append(total)
    return net.eval(), dict(losses=losses)


def scores(pred, truth):
    diff = pred - truth
    mse = diff.square().mean((1, 2))
    first = diff.diff(dim=1).square().mean((1, 2))
    dist = (
        (pred.unflatten(0, (-1, 6))[:, :, None] - truth.unflatten(0, (-1, 6))[:, None])
        .square()
        .mean((3, 4))
    )
    own = dist.diagonal(dim1=1, dim2=2)
    assert (own.flatten() - mse).abs().max() < 1e-11
    matched = (own == dist.min(2).values).double() / (dist == own[:, :, None]).sum(2)
    wrong = (dist.sum(2) - own) / 5
    return (
        torch.stack([mse, first, matched.flatten(), wrong.flatten()], 1)
        .unflatten(0, (-1, 6))
        .mean(1)
    )


@torch.no_grad()
def assess(net, x, y, g, u):
    a = x[:8]
    ref = net(a)
    delta = []
    for t in range(1, 8):
        alt = a.clone()
        alt[:, t:] += 1.0
        delta.append(float((net(alt)[:, :t] - ref[:, :t]).abs().max()))
    if max(delta) > 1e-5:
        raise ArithmeticError(("noncausal", delta))
    z = g > 0
    ids = z.repeat_interleave(6)
    pred = torch.cat([net(b) for b in x[ids].split(192)]).double()
    assert torch.isfinite(pred).all()
    values = scores(pred, y[ids].double())
    splits = []
    for k in range(1, 4):
        rows = [values[(g[z] == k) & (u[z] == a)].mean(0) for a in u[g == k].unique()]
        splits.append(torch.stack(rows).tolist())
    return dict(prefix=max(delta), scores=splits)


def warmup(x, y):
    start = tick()
    f = Cell(x.size(-1), y.size(-1), "hcsn")
    f(x[:4]).sum().backward()
    torch.optim.AdamW(f.parameters()).step()
    Attention(x.size(-1), y.size(-1))(x[:4]).sum().backward()
    return tick() - start


def run(task, out, extra=False):
    torch.set_num_threads(1)
    torch.backends.mha.set_fastpath_enabled(False)
    a, g, u, ref = examples()
    x = torch.cat([a[k] for k in task], -1)
    y = a["V" if task[0] == "A" else "A"]
    idx = (g == 0).repeat_interleave(6)
    tx, ty = x[idx], y[idx]
    assert len(tx) == 1008 and x.shape[:2] == y.shape[:2] == (2058, 8)
    warm = warmup(tx, ty)
    rows = []
    cases = [(k, 11) for k in CONTROLS] + [(k, seed) for seed in SEEDS for k in METHODS]
    if extra:
        cases = [(k, seed) for seed in SEEDS for k in EXTRA]
    random.Random(3610).shuffle(cases)
    for k, seed in cases:
        t = tick()
        net, meta = fit(k, tx, ty, seed)
        elapsed = tick() - t
        row = dict(
            method=k,
            seed=seed,
            seconds=elapsed,
            count=sum(p.numel() for p in net.parameters()),
            **meta,
            **assess(net, x, y, g, u),
        )
        rows.append(row)
        print(task, k, seed, round(elapsed, 3), row["count"], row["prefix"], flush=True)
    prefix = "wider" if extra else "views"
    with (out / f"{prefix}_{task}.json").open("x") as f:
        print(
            json.dumps(
                dict(task=task, refs=ref, warm=warm, torch=str(torch.__version__), rows=rows),
                separators=(",", ":"),
                allow_nan=False,
            ),
            file=f,
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("task", choices=TASKS)
    p.add_argument("dest", type=Path)
    p.add_argument("--extra", action="store_true")
    args = p.parse_args()
    run(args.task, args.dest, args.extra)
