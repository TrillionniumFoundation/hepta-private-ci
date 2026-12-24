"""A causal linear inverse of the resting response, plus SHD speaker and release tests."""

import argparse
import json
from hashlib import sha256
from pathlib import Path
import random
import time

import numpy as np
import torch
from torch import nn
from torch.nn.functional import one_hot

from progress_bench import features
from program_flow import _axes
from roll_cell import MODES, table, equilibrium, evaluate, run
from roll_native import native, binary
from shd_bench import SEEDS, fit
from speech_projection import head

ARMS = (*MODES, "compensated", "tanh", "ssm", "lif")
REGIMES = ("bp", "both", "first")


def response(n):
    ctrl = table()
    q, _ = equilibrium(ctrl)
    a = 1 - 2 * q
    f, h = evaluate(ctrl, np.array(0.2))[:2]
    fx, hx = evaluate(ctrl, np.array(0.2), True)[:2]
    b = u = v = torch.zeros(n, dtype=torch.double)
    rows = []
    for d in torch.eye(n, dtype=torch.double):
        dx = -0.015 * b - 0.085 * d
        da = -u - v
        b = 0.35 * b + 0.65 * (a * hx * dx + h * da)
        u, v = v, a * fx * dx + f * da
        rows.append(b)
    return torch.stack(rows)


def inverse(n):
    return torch.linalg.solve_triangular(response(n), torch.eye(n, dtype=torch.double), upper=False)


def causal(path, carry=None):
    """One inverse filter also works at arbitrary length, with no access to the drive."""
    tab = table()
    q, _ = equilibrium(tab)
    a = 1 - 2 * q
    f, h = evaluate(tab, np.array(0.2))[:2]
    fx, hx = evaluate(tab, np.array(0.2), True)[:2]
    if carry is None:
        carry = path.new_zeros((3, len(path), path.shape[-1]))
    b, u, v = carry
    rows = []
    for y in path.unbind(1):
        da = -u - v
        dx = ((y - 0.35 * b) / 0.65 - h * da) / (a * hx)
        rows.append((-dx - 0.015 * b) / 0.085)
        b, u, v = y, v, a * fx * dx + f * da
    return torch.stack(rows, 1), torch.stack([b, u, v])


def derivative_check(n):
    t = torch.zeros(1, n, 1, dtype=torch.double)
    diff = torch.autograd.functional.jacobian(lambda d: run(d)[0], t).reshape(n, n)
    rng = torch.Generator().manual_seed(n)
    test = torch.randn(3, n, 7, dtype=t.dtype, generator=rng)
    w = inverse(n)
    x, c = causal(test[:, :3])
    z, _ = causal(test[:, 3:], c)
    return dict(
        time=n,
        forward=float((diff - response(n)).abs().max()),
        inverse=float((w @ diff - torch.eye(n)).abs().max()),
        chunks=float((w @ test - torch.cat([x, z], 1)).abs().max()),
        condition=float(torch.linalg.cond(diff)),
    )


class SpeakerNet(nn.Module):
    def __init__(self, arm, seed):
        super().__init__()
        self.arm = "roll" if arm == "compensated" else arm
        self.blocks = nn.ModuleList([nn.Linear(70, 24), nn.Linear(24, 24)])
        torch.manual_seed(seed)
        for block in self.blocks:
            nn.init.normal_(block.weight, std=0.65 / block.in_features**0.5)
            nn.init.zeros_(block.bias)
        self.head = nn.Linear(192, 20)
        if self.arm in MODES:
            tab = table(self.arm)
            q, _ = equilibrium(tab, self.arm != "noqueue")
            self.factor = float(abs(0.085 * (1 - 2 * q) * evaluate(tab, np.array(0.2), True)[1]))
        else:
            self.factor = 1.0
        self.register_buffer("deconvolution", inverse(8).float() if arm == "compensated" else None)

    def stage(self, layer, x):
        y = native(layer(x), mode=self.arm)[0]
        if self.deconvolution is not None:
            return self.deconvolution @ y
        return y / self.factor

    def forward(self, x):
        for layer in self.blocks:
            x = self.stage(layer, x)
        return self.head(x.flatten(1))


@torch.no_grad()
def project(net, x, y, seed, both):
    gen = torch.Generator().manual_seed(seed)
    target = one_hot(y, 20).double()
    for i, layer in enumerate(net.blocks):
        if i == 0 or both:
            s, m = torch.std_mean(x.double(), (0, 1), correction=0)
            s = s.clamp_min(0.001)
            w, _ = _axes(
                (x.double() - m) / s,
                target - target.mean(0),
                24,
                0.005,
                gen,
                importance=0.75,
                whitening=0.0,
            )
            w = w * (0.2 / s[:, None])
            layer.weight.copy_(w.T)
            layer.bias.copy_(-m @ w)
        else:
            layer.weight.copy_(torch.eye(24))
            layer.bias.zero_()
        x = torch.cat([net.stage(layer, batch) for batch in x.split(256)])
    return x, target


@torch.no_grad()
def predict(net, e, z, h):
    net.eval()
    start = time.process_time()
    scores = torch.cat([net(b) for b in e.split(256)])
    assert scores.isfinite().all()
    guess = scores.argmax(1)
    elapsed = time.process_time() - start
    hit = guess == z
    return dict(
        right=int(hit.sum()),
        speaker=torch.bincount(h[hit], minlength=12).tolist(),
        pred=sha256(guess.byte().numpy().tobytes()).hexdigest(),
        query=elapsed,
    )


def test(data, seed, methods):
    x, y, e, z, h = data
    arms = [(a, m) for a in ARMS for m in methods]
    random.Random(seed + 319).shuffle(arms)
    out = {}
    for a, m in arms:
        start = time.process_time()
        net = SpeakerNet(a, seed)
        if m == "bp":
            fit(net, x, y, seed)
        else:
            f, t = project(net, x, y, seed, m == "both")
            head(net, f, t, 5)
        sec = time.process_time() - start
        key = m + "_" + a
        out[key] = dict(fit=sec, **predict(net, e, z, h))
        if a == "roll" and m != "bp":
            start = time.process_time()
            head(net, f, t, 0)
            out[key + "_ridge"] = dict(
                head_only=time.process_time() - start, **predict(net, e, z, h)
            )
        print(seed, key, out[key]["right"], round(sec, 4), flush=True)
    return dict(
        seed=seed,
        counts=torch.bincount(h, minlength=12).tolist(),
        train=len(x),
        test=len(e),
        runs=out,
    )


def folder(root, i):
    with np.load(root / f"fold_{i}.npz", allow_pickle=False) as f:
        arrays = [f[f"arr_{k}"] for k in range(5)]
    meta = json.loads(Path("speech_folds.json").read_text())[i]
    assert [sha256(v.tobytes()).hexdigest() for v in arrays] == meta["inputs"]
    return tuple(map(torch.from_numpy, arrays))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("dest", type=Path)
    p.add_argument("split", choices=("fold", "official"))
    p.add_argument("index", nargs="+", type=int, choices=range(5))
    args = p.parse_args()
    torch.set_num_threads(1)
    binary()
    args.dest.mkdir(exist_ok=True, parents=True)
    for i in args.index:
        data = folder(args.root, i) if args.split == "fold" else features(args.root, "bands")
        if i == args.index[0]:
            for arm in ARMS:
                fit(SpeakerNet(arm, 11), data[0][:64], data[1][:64], 11, 1)
        result = test(data, SEEDS[i], REGIMES)
        path = args.dest / f"roll_audio_{args.split}_{i}.json"
        path.write_text(json.dumps(result, allow_nan=False) + "\n")
