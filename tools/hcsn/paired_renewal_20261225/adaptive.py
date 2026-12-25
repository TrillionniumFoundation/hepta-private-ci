"""Train signed per-pair feedback against an equal-size tangent-matched pressure shift."""

import copy
import json
import math
from pathlib import Path
import random
import sys

import torch
from torch import nn

from bench import SEEDS, assess, build, fit
from fit_quotes import Model, coefficients
from paired import RHO
from quotes import Q0, DQ, boundary, receive, velocity
from sensors import data


def match():
    u = torch.zeros((), dtype=torch.float64, requires_grad=True)
    m = torch.zeros_like(u, requires_grad=True)
    du, dm = torch.autograd.grad(velocity(u, Q0 + DQ * m), [u, m])
    return float(dm / du)


TANGENT = match()


class Adaptive(Model):
    def __init__(self, base, tables, linearized):
        super().__init__(base, tables, True)
        self.gain = nn.Parameter(torch.zeros(len(self.body), self.body[0].out_features))
        self.linearized = linearized

    def layer(self, u, gain, analytic):
        m = torch.zeros_like(u[:, 0])
        phase = torch.zeros_like(m)
        h = torch.zeros_like(m)
        frames = []
        for z in u.unbind(1):
            pressure = gain * m
            if self.linearized:
                z = z + TANGENT * pressure
                pressure = torch.zeros_like(m)
            if analytic:
                v = velocity(z, Q0 + DQ * pressure)
            else:
                v = self.rate(z, pressure)
            ac = (
                (RHO / math.pi)
                * torch.sin(math.pi * v)
                * torch.cos(2 * math.pi * (phase + 0.5 * v))
            )
            phase = phase + v
            m = 0.5 * m + v - 0.5
            h = 0.5 * h + ac
            frames.append(torch.cat((m + h, m - h), 1))
        y = torch.stack(frames, 1)
        return receive(boundary(Q0 + DQ * y)) if analytic else self.quote(y)

    def forward(self, x, analytic=False):
        for op, gain in zip(self.body, self.gain.tanh(), strict=True):
            x = self.layer(op(x), gain, analytic)
        return self.head(x.mean(1))


@torch.no_grad()
def qualify(net, test):
    x, y = test
    fast = net(x)
    model = copy.deepcopy(net).double()
    outputs = torch.cat([model(t.double(), True) for t in x.split(512)])
    if not torch.isfinite(outputs).all():
        raise ArithmeticError("original equation")
    return dict(
        changed=int((fast.argmax(1) != outputs.argmax(1)).sum()),
        correct=int((outputs.argmax(1) == y).sum()),
        max_logit_error=float((fast - outputs).abs().max()),
    )


def tangent_check(tab):
    x = torch.randn(
        7, 8, 12, dtype=torch.float64, generator=torch.Generator().manual_seed(880)
    )
    results = []
    for control in (True, False):
        base = build("hx_bp", 53, "cpu").double()
        fixed = Model(base, tab, False)
        net = Adaptive(base, tab, control)
        with torch.no_grad():
            if not torch.equal(net(x), fixed(x)):
                raise ValueError("zero pressure mismatch")
        subset = torch.randn(
            net.gain.shape, dtype=x.dtype, generator=torch.Generator().manual_seed(148)
        )
        exact = torch.autograd.grad(net(x, True).sum(), net.gain)[0]
        fast = torch.autograd.grad(net(x).sum(), net.gain)[0]
        with torch.no_grad():
            net.gain.copy_(1.0e-5 * subset)
            val = net(x, True).sum()
            net.gain.copy_(-1.0e-5 * subset)
            fd = (val - net(x, True).sum()) / 2.0e-5
            err = float(abs(fd - (subset * exact).sum()))
            interp = float((exact - fast).abs().max())
        if err > 1e-5 or interp > 1e-4:
            raise ValueError((err, interp))
        results.append(dict(linearized=control, fd=err, interpolation=interp))
    return results


def run(archive, out):
    torch.set_num_threads(1)
    train, valid, test, people = data("cpu", Path(archive).read_bytes())
    tabs = coefficients()
    meta = dict(tangent=TANGENT, checks=tangent_check(tabs), records=[])
    print(meta, flush=True)
    for ctl in (False, True):
        fit(
            Adaptive(build("hx_bp", 53, "cpu"), tabs, ctl),
            "signed_bp",
            [a[:256] for a in train],
            [a[:128] for a in valid],
            53,
            1,
        )
    for seed in SEEDS:
        controls = [True, False]
        random.Random(seed + 7).shuffle(controls)
        for ctl in controls:
            net = Adaptive(build("hx_bp", seed, "cpu"), tabs, ctl)
            arm = "shift_bp" if ctl else "signed_bp"
            rec = fit(net, arm, train, valid, seed)
            rec.update(assess(net, test, people))
            rec["precise"] = qualify(net, test)
            rec["gain"] = net.gain.detach().tanh().tolist()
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


if __name__ == "__main__":
    run(*sys.argv[1:])
