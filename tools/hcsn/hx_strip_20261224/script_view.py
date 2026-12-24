"""Estimate only a residual conditional on known context and time. Fit one validation shrinkage."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import random
from time import process_time as tick
import torch
from torch import nn

from program_flow import _head
from cross_view import fit, SEEDS, examples, warmup
import intensity_data

TASKS = ("A", "V", "AT", "VT", "ATI", "VTI")
METHODS = ("hcsn", "lif", "tanh", "wide12", "write", "write_tanh")
RAW = ("frame", "position")


class Position(nn.Module):
    @torch.no_grad()
    def __init__(self, x, y):
        super().__init__()
        self.layers = nn.ModuleList()
        for i in range(8):
            l = nn.Linear(x.size(-1), y.size(-1), dtype=torch.double)
            err = _head(l, x[:, i : i + 1].double(), y[:, i].double(), 0.005)
            assert max(err) < 1e-8
            self.layers.append(l)

    def forward(self, x):
        return torch.stack([l(x[:, i].double()) for i, l in enumerate(self.layers)], 1)


def base(y, text, observed, all_text):
    # The tuple of all eight text descriptors is static context disclosed before inference.
    mean = y.double().mean(0)
    if not observed:
        return mean.expand(len(all_text), -1, -1), 0
    keys, ix = torch.unique(text.flatten(1), dim=0, return_inverse=True)
    values = torch.stack([y[ix == i].double().mean(0) for i in range(len(keys))])
    membership = (all_text.flatten(1)[:, None] == keys[None]).all(-1)
    present = membership.any(1)
    assert len(keys) == 8 and membership.sum(1).max() == 1
    return (
        torch.where(present[:, None, None], values[membership.long().argmax(1)], mean),
        keys.numel() + values.numel(),
    )


def metrics(pred, y, n):
    d = pred - y
    risk = d.square().mean((1, 2))
    velocity = d.diff(dim=1).square().mean((1, 2))
    distance = (
        (pred.unflatten(0, (-1, n))[:, :, None] - y.unflatten(0, (-1, n))[:, None])
        .square()
        .mean((3, 4))
    )
    own = distance.diagonal(dim1=1, dim2=2)
    torch.testing.assert_close(risk, own.flatten())
    rate = (own == distance.min(2).values).double() / (distance == own[:, :, None]).sum(2)
    wrong = (distance.sum(2) - own) / (n - 1)
    return torch.stack([risk, velocity, rate.flatten(), wrong.flatten()], 1)


def summarize(pred, y, person, n):
    v = metrics(pred, y, n)
    return torch.stack([v[person == p].mean(0) for p in person.unique()])


def calibration(p, r):
    b = float(p.square().sum())
    a = float((p * r).sum())
    coefficient = min(1.0, max(0.0, a / b)) if b else 0.0
    cost = (r - p * coefficient).square().mean()
    assert cost <= min(r.square().mean(), (r - p).square().mean()) + 1e-12
    return coefficient, [a, b, float(cost)]


def digest(t):
    return sha256(t.contiguous().numpy().tobytes()).hexdigest()


@torch.no_grad()
def evaluate(net, sets):
    ps = []
    a = sets[0][0][:8]
    ref = net(a)
    for t in range(1, 8):
        alt = a.clone()
        alt[:, t:] += 1
        torch.testing.assert_close(net(alt)[:, :t], ref[:, :t], rtol=0.0, atol=1e-5)
    for x, *_ in sets:
        ps.append(torch.cat([net(b) for b in x.split(192)]).double())
    _, y, b, _, _ = sets[0]
    scale, validation = calibration(ps[0], y - b)
    scores = []
    for p, (_, y, b, u, n) in zip(ps[1:], sets[1:], strict=True):
        full = summarize(b + p, y, u, n)
        shrunk = summarize(b + scale * p, y, u, n)
        assert torch.isfinite(full).all() and torch.isfinite(shrunk).all()
        scores.append([full.tolist(), shrunk.tolist()])
    return dict(
        scale=scale, validation=validation, scores=scores, predictions=[digest(p) for p in ps]
    )


def create(task):
    a, g, u, ref = examples()
    key = "V" if task[0] == "A" else "A"
    use = "T" in task
    x = torch.cat([a[v] for v in task if v != "T"], -1)
    y = a[key].double()
    people = u[g == 2].unique()
    i = g.repeat_interleave(6)
    actors = u.repeat_interleave(6)
    train = i == 0
    b, size = base(y[train], a["T"][train], use, a["T"])
    mu = y[train].mean(0)
    if use:
        torch.testing.assert_close(b[i == 3], mu.expand_as(b[i == 3]), rtol=0, atol=0)
        assert not (b[i < 3] == mu).all((1, 2)).any()
    residual = y[train] - b[train]
    torch.testing.assert_close(residual + b[train], y[train], rtol=0, atol=1e-12)
    sets = [(x[i == k], y[i == k], b[i == k], actors[i == k], 6) for k in (1, 2, 3)]
    if not use:
        v, manifest = intensity_data.load(people)
        ref = ref + [manifest]
        va = dict(A=v[0].flatten(0, 1), V=v[1].flatten(0, 1))
        sets.append(
            (va[task], va[key].double(), mu.expand(405, -1, -1), people.repeat_interleave(15), 3)
        )
    baseline = [summarize(base, y, u, n).tolist() for _, y, base, u, n in sets]
    return (
        x[train],
        residual.float(),
        sets,
        dict(task=task, refs=ref, storage=size + mu.numel(), baseline=baseline),
    )


def run(task, folder):
    torch.set_num_threads(1)
    torch.backends.mha.set_fastpath_enabled(False)
    x, y, sets, out = create(task)
    out["warm"] = warmup(x, y)
    rows = []
    cases = [(k, 11) for k in RAW] + [(k, seed) for seed in SEEDS for k in METHODS]
    random.Random(387).shuffle(cases)
    for k, seed in cases:
        t = tick()
        net = Position(x, y) if k == "position" else fit(k, x, y, seed)[0]
        elapsed = tick() - t
        r = evaluate(net, sets)
        rows.append(
            dict(
                method=k,
                seed=seed,
                seconds=elapsed,
                count=sum(p.numel() for p in net.parameters()),
                **r,
            )
        )
        print(task, k, seed, round(elapsed, 3), flush=True)
    out["rows"] = rows
    with (folder / f"script_{task}.json").open("x") as f:
        print(json.dumps(out, allow_nan=False, separators=(",", ":")), file=f)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("task", choices=TASKS)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    run(args.task, args.out)
