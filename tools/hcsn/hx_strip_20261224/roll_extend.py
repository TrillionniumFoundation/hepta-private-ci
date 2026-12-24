"""Budget sensitivity and label-only calibration. Fixed ROLL_EXTEND_PLAN after the ten-epoch comparison."""

import argparse
from copy import deepcopy
from hashlib import sha256
import json
from math import pi, cos
from pathlib import Path
from time import process_time as clock

import torch
import torch.nn.functional as F

from roll_cross import division, whole, warm
from roll_paired import SquareActivity, direct, restore, payload
from roll_har import output, load, SEEDS, BATCH, info


def slope(logits, y):
    if (
        logits.ndim != 2
        or y.shape != (len(logits),)
        or not len(y)
        or logits.size(1) < 2
        or not logits.isfinite().all()
    ):
        raise ValueError("invalid calibration scores")
    diff = logits.double() - logits.gather(1, y[:, None]).double()
    others = diff.clone()
    others.scatter_(1, y[:, None], -torch.inf)
    peak = others.max(1).values
    errors = int((peak > 0).sum())
    ties = int((peak == 0).sum())

    def derivative(t):
        return float((torch.softmax(diff * t, 1) * diff).sum(1).mean())

    def loss(t):
        if t == 0:
            return float(torch.tensor(diff.size(1), dtype=torch.double).log())
        s = t * others
        return float(torch.logaddexp(s.logsumexp(1), s.new_zeros(len(s))).mean())

    if not errors:
        t, status = 1.0, "identity"
    elif derivative(0) >= 0:
        t, status = 0.0, "uniform"
    else:
        lo, hi = 0.0, 1.0
        while hi < 65536 and derivative(hi) < 0:
            hi *= 2
        if derivative(hi) < 0:
            raise ArithmeticError("failed to bracket finite optimum")
        for _ in range(60):
            m = (lo + hi) / 2
            if derivative(m) < 0:
                lo = m
            else:
                hi = m
        t, status = (lo + hi) / 2, "finite"
    return dict(
        t=t,
        status=status,
        errors=errors,
        ties=ties,
        n=len(y),
        derivative=derivative(t),
        before=loss(1.0),
        after=loss(t),
        max_rival=float(peak.max()),
    )


@torch.no_grad()
def calibrate(net, x, y):
    raw = torch.cat([torch.cat(net.statistics(b), 1) for b in x.split(BATCH)])
    net.mu.copy_(raw.double().mean(0))
    net.sd.copy_(raw.double().std(0, correction=0).clamp_min(1e-4))
    stats = []
    motion = y < 3
    start = 0
    for layer, subset, label in zip(
        net.contrasts, (torch.ones_like(motion), motion, ~motion), ((~motion).long(), y, y - 3)
    ):
        end = start + layer.in_features
        s = layer(raw[subset, start:end]).double()
        values = slope(torch.cat([s, torch.zeros_like(s[:, :1])], 1), label[subset])
        stats.append(values)
        t = values["t"]
        w = layer.weight.double() * t
        b = layer.bias.double() * t
        layer.weight.copy_(w * net.sd[start:end])
        layer.bias.copy_(b + w @ net.mu[start:end].double())
        start = end
    net.normalized = True
    return stats


def iterate(data, seed, hybrid, previous):
    torch.manual_seed(seed)
    (x, y), (v, z), (test, labels) = data
    begin = clock()
    logs = []
    packets = {}
    best = -1

    def validate(net, tag):
        nonlocal chosen, save, best
        fitted = deepcopy(net).eval().fold()
        n = int((output(fitted, v).argmax(1) == z).sum())
        if n > best:
            chosen = tag
            save = fitted
            best = n
        logs.append([tag, n, clock() - begin])
        print(seed, "warm" if hybrid else "cold", tag, n, round(logs[-1][2], 2), flush=True)
        return fitted

    chosen = save = None
    stats = None
    if hybrid:
        net, _ = direct(data, "roll")
        assert sha256(payload(net)).hexdigest() == previous["sha"]
        validate(net, -1)
        packets["direct"] = (chosen, save)
        stats = calibrate(net, x, y)
        packets["temperature"] = (0, validate(net, 0))
        opt = torch.optim.AdamW(
            [
                {"params": [*net.embed.parameters(), *net.out.parameters()], "lr": 0.0002},
                {"params": net.contrasts.parameters(), "lr": 0.001},
            ],
            weight_decay=0.01,
        )
    else:
        net = SquareActivity()
        net.normalize(x)
        opt = torch.optim.AdamW(net.parameters(), lr=0.004, weight_decay=0.01)
    g = torch.Generator().manual_seed(seed + 333)
    for epoch in range(1, (10 if hybrid else 40) + 1):
        if epoch > 10:
            opt.param_groups[0]["lr"] = 0.002 * (1 + cos(pi * (epoch - 10) / 31))
        net.train()
        for idx in torch.randperm(len(x), generator=g).split(BATCH):
            opt.zero_grad(set_to_none=True)
            F.nll_loss(net(x[idx]), y[idx]).backward()
            opt.step()
        validate(net, epoch)
        if epoch in (10, 20, 40):
            packets["hybrid" if hybrid else f"bp{epoch}"] = (chosen, save)
        if epoch == 10 and not hybrid:
            assert [q[1] for q in logs] == [q[0] for q in previous["history"]]
            assert (
                chosen == previous["choice"]
                and sha256(payload(save)).hexdigest() == previous["sha"]
            )
    rows = {}
    for name, (tag, model) in packets.items():
        packet = payload(model)
        scores = output(restore(packet), test)
        p = scores.double().exp()
        assert (p.sum(1) - 1).abs().max() < 2e-5
        rows[name] = dict(
            choice=tag,
            sha=sha256(packet).hexdigest(),
            nll=float(F.nll_loss(scores.double(), labels)),
            brier=float((p - F.one_hot(labels, 6)).square().sum(1).mean()),
            **info(scores, labels),
        )
    assert rows["direct" if hybrid else "bp10"]["guesses"] == previous["guesses"]
    return dict(seed=seed, history=logs, results=rows, calibration=stats)


def evaluate(corpus, k, seed):
    data = load()[:3] if k == 10 else division(corpus, k)[0]
    old = json.loads(Path(f"roll_paired_{k}.json").read_text())["rows"]
    results = {}
    for style in (("write", "bp") if seed % 4 == 1 else ("bp", "write")):
        previous = next(r for r in old if r["seed"] == seed and r["key"] == style + "_roll")
        results[style] = iterate(data, seed, style == "write", previous)
    return dict(fold=k, seed=seed, runs=results)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("tasks", type=int, nargs="+", choices=range(15))
    args = p.parse_args()
    warm()
    corpus = whole()
    for j in args.tasks:
        result = evaluate(corpus, min(j, 10), SEEDS[j % 5])
        Path(f"roll_corrected_{j}.json").write_text(json.dumps(result, allow_nan=False) + "\n")
