"""Matched auditory spike runs with held-out-speaker accounting."""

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
import torch.nn.functional as F
from program_flow import _axes, _head

SEEDS = (11, 37, 83, 127, 211)
METHODS = ("hcsn", "fixed", "shuffled", "lif", "tanh", "attention", "write", "readout", "linear")


def arrays(root):
    meta = json.loads(Path("shd_counts.json").read_bytes())
    with np.load(root / "bins.npz", allow_pickle=False) as f:
        data = [f[f"arr_{i}"] for i in range(6)]
    hashes = [sha256(a.tobytes()).hexdigest() for a in data]
    if hashes != meta["train"]["digest"] + meta["test"]["digest"]:
        raise ValueError("unexpected split or binned events")
    X, Y, S, E, Z, H = map(torch.from_numpy, data)
    a = X.float().log1p()
    sd, center = torch.std_mean(a, (0, 1), correction=0)
    scale = sd.clamp_min(1e-3)
    return (a - center) / scale, Y, S, (E.float().log1p() - center) / scale, Z, H


def shuffle_time(x, gen):
    order = torch.rand(len(x), 8, generator=gen).argsort(1)
    return x[torch.arange(len(x))[:, None], order]


class Attention(nn.Module):
    def __init__(self):
        super().__init__()
        self.embed = nn.Linear(70, 16)
        self.pos = nn.Parameter(torch.randn(1, 8, 16) * 0.1)
        self.layer = nn.TransformerEncoderLayer(
            16, 4, 36, dropout=0.0, activation="gelu", batch_first=True
        )
        self.head = nn.Linear(128, 20)

    def forward(self, x):
        return self.head(self.layer(self.embed(x) + self.pos).flatten(1))


def model(base, m, method, seed):
    if method == "attention":
        torch.manual_seed(seed)
        return Attention()
    if method == "linear":
        return nn.Sequential(nn.Flatten(), nn.Linear(560, 20))
    if method in ("lif", "tanh"):
        net = m.Encoder(70, mode=method)
    else:
        net = deepcopy(base)
        net.contract_logit.requires_grad_(method in ("hcsn", "shuffled"))
    torch.manual_seed(seed)
    for layer in net.blocks:
        nn.init.normal_(layer.weight, std=0.65 / layer.in_features**0.5)
        nn.init.zeros_(layer.bias)
    net.head = nn.Linear(192, 20)
    return net


@torch.no_grad()
def write(net, m, method, X, Y, seed):
    label = F.one_hot(Y, 20).double()
    if method == "linear":
        return _head(net[1], X, label, 0.005)
    target = label - label.mean(0)
    gen = torch.Generator().manual_seed(seed)
    c = m.coefficients(net.contract_logit)
    for i, layer in enumerate(net.blocks):
        if method == "write":
            sd, center = torch.std_mean(X.double(), (0, 1), correction=0)
            sd = sd.clamp_min(1.0e-3)
            W, _ = _axes(
                (X.double() - center) / sd, target, 24, 0.005, gen, importance=0.75, whitening=0.0
            )
            W = W * (0.2 / sd[:, None])
            layer.weight.copy_(W.T)
            layer.bias.copy_(-center @ W)

        def encode(x):
            b = m.Adaptive.apply(layer(x), net.curve, net.anchor, c[i])
            return net.mix @ (b - net.offset)

        X = torch.cat([encode(b) for b in X.split(256)])
    return _head(net.head, X, label, 0.005)


def fit(net, x, y, seed, epochs=12):
    net.train()
    opt = torch.optim.AdamW(net.parameters(), lr=0.004, weight_decay=0.01)
    gen = torch.Generator().manual_seed(seed + 333)
    losses = []
    for _ in range(epochs):
        total = 0.0
        for j in torch.randperm(len(x), generator=gen).split(256):
            opt.zero_grad(set_to_none=True)
            loss = F.cross_entropy(net(x[j]), y[j])
            loss.backward()
            opt.step()
            total += float(loss.detach()) * len(j)
        losses.append(total / len(x))
    return losses


def experiment(root, seeds, smoke=False):
    import chart_device as m

    torch.set_num_threads(1)
    tick = time.process_time
    start = tick()
    X, Y, S, E, Z, H = arrays(root)
    gen = torch.Generator().manual_seed(176)
    XS, ES = shuffle_time(X, gen), shuffle_time(E, gen)
    load = tick() - start
    start = tick()
    base = m.Learnable(70).float()
    if smoke:
        X, Y, XS = X[:300], Y[:300], XS[:300]
        E, Z, H, ES = E[:125], Z[:125], H[:125], ES[:125]
    for method in ["hcsn", "lif", "tanh", "attention"]:
        warm = model(base, m, method, 0)
        fit(warm, X[:32], Y[:32], 0, 1)
    setup = tick() - start
    rows = []
    for seed in seeds:
        plan = list(METHODS)
        random.Random(seed).shuffle(plan)
        for method in plan:
            a, e = (XS, ES) if method == "shuffled" else (X, E)
            net = model(base, m, method, seed)
            t = tick()
            wall = time.perf_counter()
            if method in ("linear", "readout", "write"):
                check = write(net, m, method, a, Y, seed)
                trace = []
            else:
                trace = fit(net, a, Y, seed, 1 if smoke else 12)
                check = None
            cost = tick() - t
            elapsed = time.perf_counter() - wall
            net.eval()
            with torch.no_grad():
                t = tick()
                out = torch.cat([net(b) for b in e.split(256)])
                h = out.argmax(-1)
                query = tick() - t
                if not out.isfinite().all():
                    raise ArithmeticError("nonfinite output")
                same = h == Z
                per = torch.bincount(H[same], minlength=12).tolist()
                count = int(same.sum())
                row = dict(
                    seed=seed,
                    method=method,
                    n=sum(p.numel() for p in net.parameters()),
                    fit=cost,
                    wall=elapsed,
                    query=query,
                    correct=count,
                    speakers=per,
                    pred=sha256(h.byte().numpy().tobytes()).hexdigest(),
                    losses=trace,
                    check=check,
                )
                rows.append(row)
                print(seed, method, count, per[4:6], round(cost, 4), flush=True, file=sys.stderr)
    return dict(
        mode="smoke" if smoke else "SHD",
        threads=1,
        torch=str(torch.__version__),
        chart=sha256(Path(m.__file__).read_bytes()).hexdigest(),
        load=load,
        setup=setup,
        results=rows,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--seeds", type=int, nargs="+", choices=SEEDS, default=SEEDS)
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    print(
        json.dumps(
            experiment(args.root, args.seeds, args.smoke), allow_nan=False, separators=(",", ":")
        )
    )
