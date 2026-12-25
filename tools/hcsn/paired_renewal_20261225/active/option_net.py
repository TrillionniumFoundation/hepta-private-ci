"""Five center- and slope-matched velocities with the same three-cohort receiver."""

import hashlib
import json
from pathlib import Path

import torch
from paired import CURVE, speed

import maturity as base
from abandonment import velocity

ARMS = ["option", "scalar", "exponential", "double", "sigmoid"]
HOST = [2351, 2371, 2383, 2399]
CLOUD = [2511, 2521, 2531, 2541]
DIGEST = "a911e7ac159a572bfe3146569d479d766461bfbb16ae90100efa5344927160cc"
SIZE = 1024


def normalize():
    table = torch.tensor(CURVE["pieces"], dtype=torch.float64)
    lo, hi = -1.0, 1.0
    for _ in range(58):
        mid = (lo + hi) / 2
        if float(speed(torch.tensor(mid, dtype=torch.float64), table)) < 0.5:
            lo = mid
        else:
            hi = mid
    s = torch.tensor((lo + hi) / 2, dtype=torch.float64, requires_grad=True)
    g = torch.autograd.grad(speed(s, table), s)[0]
    return table, s.item(), 0.5 / g.item()


PRIOR, OFFSET, GAIN = normalize()


def exact(x, arm):
    if arm == "double":
        return speed(OFFSET + GAIN * x, PRIOR)
    if arm == "sigmoid":
        return torch.sigmoid(2 * x)
    if arm in ARMS:
        return velocity(x, x.new_tensor(0.09), arm)
    raise ValueError(arm)


def onset(arm):
    lo, hi = -4.0, 0.0
    for _ in range(52):
        mid = (lo + hi) / 2
        if float(exact(torch.tensor(mid, dtype=torch.float64), arm)) > 0:
            hi = mid
        else:
            lo = mid
    return -lo


ZERO = {k: onset(k) for k in ARMS if k != "sigmoid"}


ENDPOINT = (0.121 / 0.086 - OFFSET) / GAIN
FACTOR = {
    k: ((ENDPOINT - a) / (2 * ENDPOINT) if k == "double" else 0.5)
    for k, a in ZERO.items()
}


def build(arm):
    w = torch.arange(SIZE + 1, dtype=torch.float64) / SIZE
    w.requires_grad_()
    scale = ZERO[arm]
    x = scale * (2 * w - 1) / (1 - 2 * FACTOR[arm] * w).clamp_min(1.0e-7)
    y = exact(x, arm)
    m = (torch.autograd.grad(y.sum(), w)[0] / SIZE).clamp_min(0)
    y = y.detach()
    if float((y[:-1] - y[1:]).max()) > 1.0e-12 or float(y[0]) != 0.0:
        raise ValueError("continuation")
    y = y.cummax(0).values
    delta = y[1:] - y[:-1]
    m[[0, -1]] = 0
    # Jointly reduce the node derivatives for non-negative derivative Bernstein coefficients.
    shrink = (3 * delta / (m[:-1] + m[1:]).clamp_min(1.0e-300)).clamp_max(1.0)
    m[1:-1] *= torch.minimum(shrink[:-1], shrink[1:])
    left, right = m[:-1], m[1:]
    assert float((3 * delta - left - right).min()) > -1.0e-14
    return torch.stack(
        (y[:-1], left, 3 * delta - 2 * left - right, left + right - 2 * delta), 1
    ).float()


COEF = {k: build(k) for k in ARMS if k != "sigmoid"}


def interp(x, t, arm):
    a = ZERO[arm]
    if arm == "double":
        u = x.clamp(-a, ENDPOINT)
        z = (u + a) / (2 * (a + FACTOR[arm] * u)) * SIZE
        z = z.clamp_max(SIZE)
    else:
        u = (x + a).relu()
        z = (u / (a + u)) * SIZE
    i = z.long().clamp_max(SIZE - 1)
    h = z - i
    a, b, c, d = t[i].unbind(-1)
    return a + h * (b + h * (c + h * d))


class Unit(base.Cohorts):
    def __init__(self, k):
        super().__init__("hybrid")
        self.option = k
        self.table = COEF[k].clone() if k != "sigmoid" else torch.empty(0)

    def wires(self, x):
        v = (
            torch.sigmoid(2 * x)
            if self.option == "sigmoid"
            else interp(x, self.table, self.option)
        )
        return base.receiver(base.packet(v, "hybrid", self.filter), "hybrid")


def hashes():
    return {k: hashlib.sha256(v.numpy().tobytes()).hexdigest() for k, v in COEF.items()}


def run(prefix, passage, device, steps=900, interval=100):
    cls, old = base.Cohorts, base.HELD
    base.Cohorts, base.HELD = Unit, DIGEST
    try:
        out = base.study(
            prefix,
            passage,
            device,
            steps,
            interval,
            HOST if device == "cpu" else CLOUD,
            ARMS,
        )
        out["tables"] = hashes()
        out["zero"] = ZERO
        Path("option_" + device + ".json").write_text(
            json.dumps(out, allow_nan=False, separators=(",", ":")) + "\n"
        )
        return out
    finally:
        base.Cohorts, base.HELD = cls, old


def check():
    torch.set_num_threads(1)
    out = {
        "zero": ZERO,
        "offset": OFFSET,
        "gain": GAIN,
        "hashes": hashes(),
        "curves": {},
    }
    x = torch.cat(
        [
            torch.linspace(-10, 52, 65537, dtype=torch.float64),
            torch.zeros(1, dtype=torch.float64),
        ]
    ).requires_grad_()
    for arm in ARMS:
        value = exact(x, arm)
        slope = torch.autograd.grad(value.sum(), x)[0]
        y = x.detach().float().requires_grad_()
        test = interp(y, COEF[arm], arm) if arm != "sigmoid" else torch.sigmoid(2 * y)
        grad = torch.autograd.grad(test.sum(), y)[0]

        def err(z):
            return z.detach().abs().max().item()

        out["curves"][arm] = dict(
            value=value[-1].item(),
            slope=float(slope[-1]),
            err=err(test - value),
            derivative=err(grad - slope),
            min=float(test.detach().min()),
            max=float(test.detach().max()),
            negative=float(grad.min()),
        )
        net = Unit(arm)
        assert sum(p.numel() for p in net.parameters()) == 25568
        torch.manual_seed(73)
        scores = net(torch.randint(128, (4, 64)))
        scores.square().mean().backward()
        assert all(
            p.grad is not None and torch.isfinite(p.grad).all()
            for p in net.parameters()
        )
        assert (
            max(abs(float(value[-1].detach()) - 0.5), abs(float(slope[-1]) - 0.5))
            < 1.0e-7
        )
    return out


if __name__ == "__main__":
    import os
    import sys

    if len(sys.argv) == 1:
        print(json.dumps(check(), indent=1, allow_nan=False))
    else:
        text = Path(sys.argv[1]).resolve()
        prefix = base.original.raw(text)
        dst = Path(sys.argv[2]).resolve()
        dst.mkdir(exist_ok=False)
        os.chdir(dst)
        run(prefix, text.read_bytes()[700000:831073], "cpu")
