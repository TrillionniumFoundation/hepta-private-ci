"""A noisy prefix determines one eight-dimensional initial value for six full deliveries."""

import copy
import math
import time

import torch
from torch import nn
from torch.nn import functional as F

from boundary import DTYPE, LOW, SPAN, Evolution, clock

TRAIN = 4096
TEST = 2048
BATCH = 384
WARM = 96
MORE = 32
SEEDS = (17, 71, 131)
WORDS = (
    "east",
    "north-east",
    "north",
    "north-west",
    "west",
    "south-west",
    "south",
    "south-east",
)


def world(n, seed, device):
    gen = torch.Generator().manual_seed(seed)
    factors = 2 * torch.rand((n, 8), generator=gen, dtype=DTYPE) - 1
    start = 0.4 * factors[:, :2]
    velocity = 0.48 * factors[:, 2:4]
    accel = 0.30 * factors[:, 4:6]
    strength = 0.72 + 0.23 * factors[:, 6]
    width = 0.27 + 0.07 * factors[:, 7]
    grid = torch.linspace(-1, 1, 5, dtype=DTYPE)
    xy = torch.stack(torch.meshgrid(grid, grid, indexing="xy"), -1).flatten(0, 1)
    timecode = torch.linspace(-1, 1, 12, dtype=DTYPE)

    def center(t):
        return start + t * velocity + 0.5 * t * t * accel

    def frame(t):
        dist = (xy[None] - center(t)[:, None]).square().sum(2)
        return strength[:, None] * torch.exp(-dist / (2 * width[:, None].square()))

    def transient(t):
        d = (timecode[None] - 0.72 * center(t)[:, :1]) / (0.88 * width[:, None])
        return strength[:, None] * d * torch.exp(0.5 - 0.5 * d.square())

    def direction(v, divisions):
        index = torch.atan2(v[:, 1], v[:, 0]) * divisions / (2 * math.pi)
        return torch.remainder(torch.floor(index + 0.5).long(), divisions)

    coarse = direction(
        velocity + 0.16 * torch.randn(velocity.shape, generator=gen, dtype=DTYPE), 4
    )
    z = (accel[:, 0] > 0).long() + 2 * (accel[:, 1] > 0).long()
    obs = torch.cat((transient(0), frame(0), frame(-0.45), frame(-0.22)), 1)
    inputs = torch.cat(
        (
            F.one_hot(coarse, 4).to(DTYPE),
            obs + 0.025 * torch.randn(obs.shape, generator=gen, dtype=DTYPE),
        ),
        1,
    )
    target = []
    for j in range(1, 7):
        t = j / 6
        label = F.one_hot(direction(velocity + t * accel, 8), 8).to(DTYPE)
        target.append(
            torch.cat(
                (
                    label,
                    frame(t),
                    transient(t),
                    frame(t - 2 / 18),
                    frame(t - 1 / 18),
                    frame(t),
                ),
                1,
            )
        )
    return (
        inputs.to(device),
        torch.stack(target, 1).to(device),
        F.one_hot(4 * coarse + z, 16).to(device=device, dtype=DTYPE),
    )


class Forecast(nn.Module):
    def __init__(self, kind, seed):
        super().__init__()
        with torch.random.fork_rng(devices=[]):
            torch.random.default_generator.manual_seed(seed)
            self.encoder = nn.Sequential(
                nn.Linear(91, 64, dtype=DTYPE), nn.SiLU(), nn.Linear(64, 8, dtype=DTYPE)
            )
            self.readout = nn.Sequential(
                nn.Linear(13, 64, dtype=DTYPE),
                nn.SiLU(),
                nn.Linear(64, 120, dtype=DTYPE),
            )
            self.evolution = Evolution(kind)
            self.register_buffer(
                "clock", torch.stack([clock(j, "cpu") for j in range(1, 7)])
            )

    def encode(self, inputs):
        return LOW + SPAN * self.encoder(inputs).sigmoid()

    def decode(self, b):
        y = self.evolution.advance(b).transpose(0, 1)
        return self.readout(
            torch.cat(
                (2 * (y - LOW) / SPAN - 1, self.clock[None].expand(len(b), -1, -1)), 2
            )
        )

    def forward(self, inputs):
        return self.decode(self.encode(inputs))


def quality(logits, target, hard=False):
    y, a, b, c = target.split((8, 25, 12, 75), 2)
    l, x, v, w = logits.split((8, 25, 12, 75), 2)
    prob = F.one_hot(l.argmax(-1), 8).to(DTYPE) if hard else l.softmax(-1)
    text = (prob * y).sum(-1)
    image = (x.sigmoid() - a).square().mean(-1)
    sound = (v.tanh() - b).square().mean(-1)
    movie = (w.sigmoid() - c).square().mean(-1)
    grade = torch.stack(
        (text, torch.exp(-24 * image), torch.exp(-4 * sound), torch.exp(-24 * movie)), 2
    )
    supervised = -(y * l.log_softmax(-1)).sum(-1) + 24 * (image + movie) + 4 * sound
    return grade, supervised.mean()


def objective(grade, group):
    r = 0.5 * (grade.mean(2) + grade.amin(2))
    u = -torch.expm1(-4 * r).mean(1) / 4
    n = group.sum(0).reshape(4, 4)
    means = (group.T @ u).reshape(4, 4) / n.clamp_min(1)
    mass = n.sum(1)
    h = (n * (means - means.square())).sum(1) / mass.clamp_min(1)
    return (mass @ (h - h.square())) / len(u)


@torch.no_grad()
def assess(net, data):
    x, y, group = data
    pred = net(x)
    soft, loss = quality(pred, y)
    hard, _ = quality(pred, y, True)
    return {
        "J": float(objective(hard, group)),
        "soft": float(objective(soft, group)),
        "quality": hard.mean((0, 1)).tolist(),
        "weakest": float(hard.amin(2).mean()),
        "last": hard[:, -1].mean(0).tolist(),
        "loss": float(loss),
    }


def batches(seed, warm=WARM, more=MORE):
    return torch.randint(
        0,
        TRAIN,
        (warm + more, BATCH),
        generator=torch.Generator().manual_seed(seed + 513215),
    )


def learn(net, data, rows, utility, rate):
    opt = torch.optim.AdamW(
        net.parameters(), lr=rate, weight_decay=0.001, foreach=False
    )
    start = time.perf_counter()
    norms = []
    for idx in rows:
        x, y, g = (t.index_select(0, idx) for t in data)
        pred = net(x)
        q, loss = quality(pred, y)
        if utility:
            loss = -objective(q, g)
        opt.zero_grad(set_to_none=True)
        loss.backward()
        norms.append(
            torch.nn.utils.clip_grad_norm_(net.parameters(), 2.0, foreach=False)
        )
        opt.step()
    v = torch.stack(norms)
    if not torch.isfinite(v).all() or not all(
        torch.isfinite(x).all() for x in net.parameters()
    ):
        raise ArithmeticError("nonfinite")
    return {
        "steps": len(rows),
        "norms": [float(v[0]), float(v.max()), float(v[-1])],
        "seconds": time.perf_counter() - start,
    }


def trial(device, train, test, seed, kind, warm=WARM, more=MORE):
    rows = batches(seed, warm, more).to(device)
    model = Forecast(kind, seed).to(device)
    out = {
        "seed": seed,
        "kind": kind,
        "parameters": sum(p.numel() for p in model.parameters()),
        "start": assess(model, test),
    }
    out["warm"] = learn(model, train, rows[:warm], False, 0.006)
    out["parent"] = assess(model, test)
    for name in ("S", "E"):
        branch = copy.deepcopy(model)
        out[name] = {
            "fit": learn(branch, train, rows[warm:], name == "E", 0.002),
            "test": assess(branch, test),
        }
    return out
