"""Full-batch market training with microbatched replay of every information state."""

import json
from dataclasses import dataclass
from types import SimpleNamespace

import basis
import boundary
import coupled
import forward_grid as fg
import numpy as np
import share
import short
import torch
from torch.nn import functional as F

import prepare_book as pb

w = pb.w


def load_model(cache, data, name):
    study = json.loads(pb.PAIRS.read_text())
    if not study["H"]["pass_H_screen"]:
        raise ValueError("selection")
    key = study[name[-1]]["pair"][name]["start"]
    f = cache.parent / "align" / "set1" / (name + "_start") / "model.npz"
    if w.rg.sha(f) != key["weights"]:
        raise ValueError("initial weights")
    model = w.load(f, name[-1])
    parent = pb.frozen.parent(pb.frozen.heads(), cache.parent / "parent1", name)
    frame, detail = basis.estimate(parent, data)
    if key["basis"] != detail or w.stamp(model) != key["trained"]:
        raise ValueError("training start")
    return model, frame


def evolve(model, x):
    if model.kind != "H":
        return model.core.advance(x, 3).transpose(0, 1)
    law = SimpleNamespace(p=boundary.constrained(model.core.raw), sign=model.core.sign)
    kernel = short.Short(law)
    density = boundary.deposit(x)
    s = short.Flight(
        0, x, density @ kernel.map, torch.zeros_like(x), density[:, :, :11].clone()
    )
    a = []
    for phase in range(1, 4):
        u = boundary.clock(phase, x.device).expand(len(x), 5)
        s = kernel.advance(s, u, 4)
        a.append(s.b)
    return torch.stack(a, dim=1)


def reduced(model, x, q):
    b = evolve(model, x)
    z = 2 * (b - fg.LOW) / fg.SPAN - 1
    features = torch.cat([z, model.timing.expand(len(q), -1, -1)], 2)
    h = model.time(features)
    logits = model.text(h[:, -1]).reshape(-1, 2, 4)[
        torch.arange(len(q), device=x.device), q
    ]
    spectrum = F.softplus(model.sound(h)).reshape(len(q), 6, 16)
    film = torch.cat([model.film(h).flatten(1), model.still(h[:, -1])], 1)
    return fg.Output(logits, spectrum, 0.18 * film.tanh().reshape(-1, 16, 8, 8))


def exponential(scores):
    y = scores[:, 1:]
    fail = torch.exp(-0.5 * y.sum(1))
    win = fail * torch.exp(-0.5 - 2 * y.amin(1))
    return fail + scores[:, 0] * (win - fail)


def forward(net, frame, d, lo, hi, fast=True):
    i, q, s = share.ids(hi - lo, d["x"].device)
    i = i + lo
    if fast:
        x = share.shared(net, d["x"][lo:hi], d["y"][lo:hi])
        out = reduced(net, x, q)
    else:
        x = net.begin(d["x"][i], d["y"][i], q, s)
        out = net.emit(x, q)
    parts = fg.loss_parts(out, d, i, q, s)
    ce = F.cross_entropy(frame.logits(x, q), d["labels"][i, q], reduction="none")
    sup = fg.supervised(parts) + 0.5 * ce
    scores = fg.probability(parts)
    moment = exponential(scores)
    return sup, moment, scores, out.logits


@dataclass(frozen=True)
class Panel:
    loss: float
    book: coupled.Book
    quality: np.ndarray
    hard: np.ndarray
    hard_price: float


def groups(d, size, end=None):
    n = len(d["x"]) if end is None else end
    for lo in range(0, n, size):
        yield lo, min(lo + size, n)


@torch.no_grad()
def appraise(net, frame, d, b, z, size=64, fast=True):
    values = [forward(net, frame, d, lo, hi, fast) for lo, hi in groups(d, size)]
    loss, m, scores, logits = [
        torch.cat(u).cpu().numpy() for u in zip(*values, strict=True)
    ]
    quality = scores.reshape(-1, 4, 4)
    m = m.reshape(-1, 4)
    if np.max(abs(m - coupled.moment(quality))) > 1.0e-12:
        raise ArithmeticError("moment drift")
    book = coupled.solve(b, z, m)
    hard = quality.copy()
    hard[:, :, 0] = logits.argmax(1).reshape(-1, 4) == d[
        "labels"
    ].cpu().numpy().reshape(-1, 1)
    hard_price = coupled.solve(b, z, coupled.moment(hard)).price
    return Panel(float(loss.mean()), book, quality, hard, hard_price)


def accumulate(net, frame, d, state, coeff, size=64, fast=True):
    net.zero_grad(set_to_none=True)
    adjoint = torch.as_tensor(state.book.derivative.flatten(), device=d["x"].device)
    for lo, hi in groups(d, size):
        loss, mi, _, _ = forward(net, frame, d, lo, hi, fast)
        a = adjoint[8 * lo : 8 * hi]
        local = loss.sum() / len(adjoint) - coeff * torch.dot(a, mi)
        local.backward()
    g = torch.cat([p.grad.flatten() for p in net.parameters()])
    if not torch.isfinite(g).all():
        raise ArithmeticError("gradient")
    return g
