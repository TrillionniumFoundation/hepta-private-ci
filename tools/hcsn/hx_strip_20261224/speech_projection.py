"""Shared projections, two affine solvers, and equal training/validation counters."""

from itertools import product
from time import process_time as tick

import torch
from torch.nn import functional as F
from program_flow import _axes, _head

GEOMETRY = tuple(product(((0.75, 0.0), (0.0, 0.0), (0.75, 1.0), (0.0, 1.0)), (0.2, 0.65, 1.4)))
HEADS = tuple(product(("ridge", "lda"), (0.005, 0.05, 0.0005)))


@torch.no_grad()
def geometry(net, m, x, y, seed, i):
    (tau, eta), gain = GEOMETRY[i]
    Y = F.one_hot(y, 20).double()
    target = Y - Y.mean(0)
    rng = torch.Generator().manual_seed(seed)
    c = m.coefficients(net.contract_logit)
    for j, layer in enumerate(net.blocks):
        sd, center = torch.std_mean(x.double(), (0, 1), correction=0)
        sd = sd.clamp_min(0.001)
        W, _ = _axes(
            (x.double() - center) / sd, target, 24, 0.005, rng, importance=tau, whitening=eta
        )
        W = W * (gain / sd[:, None])
        layer.weight.copy_(W.T)
        layer.bias.copy_(-center @ W)

        def apply(a):
            b = m.Adaptive.apply(layer(a), net.curve, net.anchor, c[j])
            return net.mix @ (b - net.offset)

        x = torch.cat([apply(a) for a in x.split(256)])
    return x, Y


@torch.no_grad()
def head(net, x, Y, j):
    tag, r = HEADS[j]
    if tag == "ridge":
        _head(net.head, x, Y, r)
        return
    a = x.flatten(1).double()
    sd, center = torch.std_mean(a, 0, correction=0)
    sd = sd.clamp_min(0.001)
    Z = (a - center) / sd
    count = Y.sum(0)
    if not (count > 0).all():
        raise ValueError("absent class")
    means = (Y.T @ Z) / count[:, None]
    h = Z - Y @ means
    S = h.T @ h / len(Z)
    S.diagonal().add_(r)
    W = torch.cholesky_solve(means.T, torch.linalg.cholesky(S))
    b = (count / count.sum()).log() - 0.5 * (means * W.T).sum(1)
    coef = W / sd[:, None]
    net.head.weight.copy_(coef.T)
    net.head.bias.copy_(b - center @ coef)


@torch.no_grad()
def direct(net, m, x, y, seed, index=0):
    i, j = divmod(index, len(HEADS))
    if not 0 <= i < len(GEOMETRY):
        raise ValueError("unknown candidate")
    features, Y = geometry(net, m, x, y, seed, i)
    head(net, features, Y, j)


def count(scores, y, h, people):
    if not scores.isfinite().all():
        raise ArithmeticError("nonfinite scores")
    same = scores.argmax(1) == y
    return [int((same & (h == who)).sum()) for who in people]


@torch.no_grad()
def search(net, m, data, seed, people):
    x, y, v, u, h = data
    output = []
    for i in range(len(GEOMETRY)):
        a, Y = geometry(net, m, x, y, seed, i)
        encoded = torch.cat([net.encode(b) for b in v.split(256)])
        for j in range(len(HEADS)):
            head(net, a, Y, j)
            output.append(count(net.head(encoded), u, h, people))
    return output


def train(net, x, y, seed, report, initial=0.0):
    trace = []
    start = tick()
    opt = torch.optim.AdamW(net.parameters(), lr=0.004, weight_decay=0.01)
    gen = torch.Generator().manual_seed(seed + 333)
    spent = 0.0
    for epoch in range(1, 13):
        net.train()
        for j in torch.randperm(len(x), generator=gen).split(256):
            opt.zero_grad(set_to_none=True)
            loss = F.cross_entropy(net(x[j]), y[j])
            loss.backward()
            opt.step()
        net.eval()
        with torch.no_grad():
            before = tick()
            info = report(net, epoch)
            spent += tick() - before
            trace.append(
                dict(epoch=epoch, fit=tick() - start - spent + initial, validation=spent, **info)
            )
    return trace


@torch.no_grad()
def initialize(net, m, x, y, seed):
    direct(net, m, x, y, seed)
    net.head.weight.mul_(8.0)
    net.head.bias.mul_(8.0)
