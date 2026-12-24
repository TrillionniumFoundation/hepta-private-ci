"""Conditional audio-motion retrieval. See RETRIEVAL_PLAN.md, commit 0a08d929."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import random
import time

import torch
from torch import nn
from torch.nn.functional import cross_entropy, normalize

from fusion import data
from holdout import arrays
from model import Encoder
from quality import SEEDS
import smooth_device as device


def inputs():
    if (
        sha256(Path(device.__file__).read_bytes()).hexdigest()
        != "6f95845fef5349426b311a6e589fb74d883ce9741948d640c76f81426adfaa20"
    ):
        raise ValueError("regenerate smooth_device.py")
    a, first_labels, _, g, u, key = data()
    r = arrays()
    # Positions of A and V in the joint tensor, as constructed by fusion.join.
    assert key == r["inputs"][0] and [a[k].size(-1) for k in "AIVT"] == [36, 41, 32, 27]
    v = r["complete"]
    group = torch.cat((g, r["v"][v]))
    person = torch.cat((u, r["person"][v]))
    word = r["new"][v, :, 109:]
    script = torch.cat((a["T"], word), 0)
    labels = torch.cat((first_labels, r["z"][v]), 0)
    if not (labels.view(-1, 6) == torch.arange(6)).all():
        raise ValueError("order")
    group = group.view(-1, 6)
    person = person.view(-1, 6)
    for z in [person, group, script.unflatten(0, (-1, 6))]:
        assert (z[:, 1:] == z[:, :1]).all()
    g, u = group[:, 0], person[:, 0]
    assert g.bincount().tolist() == [168, 24, 114, 37]
    assert [len(u[g == i].unique()) for i in range(4)] == [56, 8, 27, 27]
    assert not torch.isin(u[g < 2], u[g >= 2]).any()
    assert not torch.isin(u[g == 0], u[g == 1]).any()
    assert torch.equal(u[g == 2].unique(), u[g == 3].unique())
    x = [
        torch.cat((a[k], r["new"][v, :, p:q]), 0).unflatten(0, (-1, 6))
        for k, p, q in (("A", 0, 36), ("V", 77, 109))
    ]
    return x, g, u, r["inputs"]


def perturb(x, g, mode, seed):
    rng = torch.Generator().manual_seed(seed + 119)
    if mode == "order":
        return [
            a.gather(2, torch.rand(a.shape[:3], generator=rng).argsort(2)[..., None].expand_as(a))
            for a in x
        ]
    if mode == "unpair":
        v = x[1].clone()
        i = torch.rand(int((g == 0).sum()), 6, generator=rng).argsort(1)
        v[g == 0] = v[g == 0].gather(1, i[:, :, None, None].expand_as(v[g == 0]))
        return [x[0], v]
    return x


def build(mode, d):
    if mode == "attention":
        return nn.Sequential(
            Position(d),
            nn.TransformerEncoderLayer(
                15, 3, dim_feedforward=32, batch_first=True, activation="gelu", dropout=0.0
            ),
            nn.Flatten(),
            nn.Linear(8 * 15, 16),
        )
    net = device.FastNet(d, True) if mode == "bp" else Encoder(d, mode="lif")
    net.head = nn.Linear(8 * 24, 16)
    return net.float()


class Position(nn.Module):
    def __init__(self, d):
        super().__init__()
        self.embed = nn.Linear(d, 15)
        self.pos = nn.Parameter(0.1 * torch.randn(1, 8, 15))

    def forward(self, x):
        return self.embed(x) + self.pos


def embed(fn, z):
    q = fn(z.flatten(0, 1))
    if not torch.isfinite(q).all():
        raise ArithmeticError("nonfinite embedding")
    return normalize(q, dim=-1).unflatten(0, z.shape[:2])


def contrastive(x, mode, seed):
    torch.manual_seed(seed)
    net = nn.ModuleList([build(mode, a.size(-1)) for a in x])
    opt = torch.optim.AdamW(net.parameters(), lr=0.004, weight_decay=0.01)
    gen = torch.Generator().manual_seed(seed + 333)
    losses = []
    for _ in range(18):
        loss_epoch = 0
        for ids in torch.randperm(len(x[0]), generator=gen).split(28):
            opt.zero_grad(set_to_none=True)
            a, b = [embed(fn, z[ids]) for fn, z in zip(net, x, strict=True)]
            s = (a @ b.transpose(1, 2)) / 0.1
            target = torch.arange(6).repeat(len(ids))
            loss = (
                cross_entropy(s.reshape(-1, 6), target)
                + cross_entropy(s.transpose(1, 2).reshape(-1, 6), target)
            ) / 2
            loss.backward()
            opt.step()
            loss_epoch += float(loss.detach()) * len(ids)
        losses.append(loss_epoch / len(x[0]))
    return net.eval(), dict(weights=sum(p.numel() for p in net.parameters()), loss=losses)


def canonical(x, k, grouped, eta=0.0, ridge=0.1):
    # x has dimensions (training group, clip, [time,] features).
    diff = [
        (a - a.mean(1, keepdim=True) if grouped else a - a.reshape(-1, a.size(-1)).mean(0)).reshape(
            -1, a.size(-1)
        )
        for a in x
    ]
    cov = []
    inv = []
    for a, z in zip(x, diff, strict=True):
        c = z.T @ z / len(z)
        if eta:
            assert grouped and eta > 0
            means = a.mean(1).reshape(-1, a.size(-1))
            means = means - means.mean(0)
            c.addmm_(means.T, means, alpha=eta / len(means))
        penalty = ridge * float(c.diag().mean())
        if not penalty > 0:
            raise ArithmeticError("constant features")
        c.diagonal().add_(penalty)
        cov.append(c)
        L = torch.linalg.cholesky(c)
        inv.append(torch.linalg.solve_triangular(L.T, torch.eye(len(c), dtype=c.dtype), upper=True))
    cross = diff[0].T @ diff[1] / len(diff[0])
    u, s, vh = torch.linalg.svd(inv[0].T @ cross @ inv[1], full_matrices=False)
    # Resolve the sign ambiguity on the first view before the nonlinear map.
    i = u[:, :k].abs().argmax(0)
    sign = u[i, torch.arange(k)].sign()
    w = [inv[0] @ (u[:, :k] * sign), inv[1] @ (vh[:k].T * sign)]
    err = [float((m.T @ c @ m - torch.eye(k)).abs().max()) for m, c in zip(w, cov, strict=True)]
    err.append(float((w[0].T @ cross @ w[1] - s[:k].diag()).abs().max()))
    if max(err) > 1e-9 or not 0 <= s[k - 1] <= s[0] <= 1 + 1e-10:
        raise ArithmeticError("canonical residual")
    return w, s[:k], dict(orthogonality=err, correlations=s[:k].tolist())


class Tower(nn.Module):
    def __init__(self, op):
        super().__init__()
        self.op = op
        self.layers = nn.ModuleList()

    def append(self, z, w, last):
        a = z.reshape(-1, z.size(-1))
        layer = nn.Linear(w.size(0), w.size(1), dtype=w.dtype)
        layer.weight.copy_(w.T)
        layer.bias.copy_(-a.mean(0) @ w)
        self.layers.append(layer)
        return layer(z) if last else self.activate(layer(z))

    def activate(self, z):
        return self.op(z.reshape(-1, 8, 24)).reshape_as(z)

    def forward(self, z):
        for layer in self.layers[:-1]:
            z = self.activate(layer(z))
        return self.layers[-1](z.flatten(1))


@torch.no_grad()
def write(x, mode):
    x = [a.double() for a in x]
    op = (
        None
        if mode.startswith("raw")
        else nn.Tanh() if mode == "tanh" else device.FastNet(8, True).transport.double()
    )
    net = nn.ModuleList([Tower(op), Tower(op)])
    residuals = []
    if op is not None:
        for _ in range(2):
            w, _, meta = canonical(x, 24, True)
            x = [f.append(z, 0.65 * m, False) for f, z, m in zip(net, x, w, strict=True)]
            residuals.append(meta)
    x = [a.flatten(2) for a in x]
    w, s, meta = canonical(x, 16, mode != "raw_all")
    residuals.append(meta)
    for fn, z, m in zip(net, x, w, strict=True):
        fn.append(z, m * s.sqrt(), True)
    return net.eval(), dict(weights=sum(p.numel() for p in net.parameters()), canonical=residuals)


def scores(sim):
    # rows are queries, true matches on diagonal. Fractional ties with random order.
    truth = sim.diagonal(dim1=1, dim2=2)[..., None]
    ahead = (sim > truth).sum(2)
    ties = (sim == truth).sum(2)
    assert (ties > 0).all()
    ranks = torch.arange(sim.size(2))[None, None, :]
    hist = ((ranks >= ahead[..., None]) & (ranks < (ahead + ties)[..., None])).double() / ties[
        ..., None
    ]
    return hist.sum(1)


@torch.no_grad()
def measure(net, x, g, u, plain):
    a, b = [
        embed(fn, z[g > 0] if plain else z[g > 0].double()) for fn, z in zip(net, x, strict=True)
    ]
    sim = (a @ b.transpose(1, 2)).double()
    hist = torch.stack([scores(sim), scores(sim.transpose(1, 2))], 1)
    # Reorder candidates. After moving the target positions, identical ranks must follow.
    p = torch.tensor([5, 2, 0, 3, 1, 4])
    assert torch.equal(hist[:, 0], scores(sim[:, p][:, :, p]))
    assert torch.equal(hist[:, 1], scores(sim.transpose(1, 2)[:, p][:, :, p]))
    rows = {}
    for split, name in ((1, "validation"), (2, "known"), (3, "novel")):
        mask = g[g > 0] == split
        people = u[g > 0][mask]
        rows[name] = [hist[mask][people == person].sum(0).tolist() for person in people.unique()]
    return rows


def run(seed):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    x, g, u, inputs_id = inputs()
    init = time.process_time()
    for dtype in (torch.float32, torch.float64):
        device.FastNet(8, True).to(dtype)(torch.zeros(2, 8, 8, dtype=dtype))
    warm = nn.Linear(2, 2)
    warm(torch.ones(2, 2)).sum().backward()
    torch.optim.AdamW(warm.parameters()).step()
    setup = time.process_time() - init
    arms = ["bp", "attention", "lif", "unpair", "order"]
    if seed == SEEDS[0]:
        arms += ["direct", "tanh", "raw", "raw_all"]
    random.Random(seed + 98).shuffle(arms)
    results = {}
    for mode in arms:
        v = perturb(x, g, mode, seed)
        train = [a[g == 0] for a in v]
        bp = mode in ("bp", "attention", "lif")
        t = time.process_time()
        net, meta = contrastive(train, mode, seed) if bp else write(train, mode)
        elapsed = time.process_time() - t
        t = time.process_time()
        rows = measure(net, v, g, u, bp)
        results[mode] = dict(fit=elapsed, measure=time.process_time() - t, panels=rows, **meta)
    return dict(seed=seed, inputs=inputs_id, setup=setup, results=results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("seed", type=int, choices=SEEDS)
    print(json.dumps(run(parser.parse_args().seed), allow_nan=False))
