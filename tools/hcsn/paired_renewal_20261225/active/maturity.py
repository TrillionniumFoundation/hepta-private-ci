"""Staggered three-age phase renewals and causal receiver differences."""

import math
import hashlib
from pathlib import Path
import torch
from paired import RHO, speed
import byte_net as original

HELD = "b3bcc504396ce954d934392d37d9e998e74d5816eb5aa19f11281250533e9d0f"
EXTRA = ["split", "history", "maturity", "cross", "hybrid", "sigcross"]
STUDY = ["pair", "flat", "lif", "gru", "attention"] + EXTRA


def lag(x):
    return torch.cat((torch.zeros_like(x[:, :1]), x[:, :-1]), dim=1)


def ages(v):
    # Im of the average initial harmonic from ages 0, 1, 2 after transport.
    p = lag(v)
    t = 2 * math.pi
    a = t * p
    b = t * (p + lag(p))
    d = t * v
    return (RHO / (3 * math.pi)) * (
        torch.sin(d) + torch.sin(a + d) - torch.sin(a) + torch.sin(b + d) - torch.sin(b)
    )


def packet(v, mode, kernel):
    c = 2 * v - 1
    if mode == "history":
        z = 2 * math.pi * v.cumsum(1)
        a = (RHO / math.pi) * (torch.sin(z) - torch.sin(lag(z)))
    elif mode in ["maturity", "hybrid"]:
        a = ages(v)
    else:
        a = 0
    return kernel @ torch.cat((c + a, c - a), -1)


def receiver(w, mode):
    left, right = w.chunk(2, -1)
    m = (left + right) * 0.5
    p = lag(m)
    c = 2 * m - p
    if mode in ["history", "hybrid", "maturity"]:
        h = (left - right) * 0.5
        a = 2 * h - lag(h)
    else:
        a = 0
    second = p * (1 + c) if mode in ["hybrid", "cross", "sigcross"] else p
    return torch.cat((c, second + a), -1)


class Cohorts(original.Net):
    def __init__(self, mode):
        super().__init__("pair" if mode in EXTRA else mode)
        self.receiver_kind = mode

    def wires(self, x):
        mode = self.receiver_kind
        if mode not in EXTRA:
            return super().wires(x)
        v = speed(x, self.table, mode="sigmoid" if mode == "sigcross" else "hx")
        return receiver(packet(v, mode, self.filter), mode)


def confirmation(data, device):
    if hashlib.sha256(data).hexdigest() != HELD or max(data) >= 128:
        raise ValueError("held")
    q = torch.tensor(list(data), device=device)
    return q[:-1].view(-1, 64), q[1:].view(-1, 64)


def study(
    prefix, data, device, steps=300, interval=50, seeds=original.SEEDS, methods=STUDY
):
    extra = confirmation(data, device)
    oldnet, original_split, base = original.Net, original.split, original.assess
    tests = []

    def prepare(*args):
        t, v, h = original_split(*args)
        tests.append(h)
        return t, v, h

    def evaluate(net, panel):
        r = base(net, panel)
        if panel is tests[0]:
            t = original.sync(device)
            r["confirmation"] = base(net, extra)
            r["confirmation_time"] = original.sync(device) - t
        return r

    original.Net = Cohorts
    original.split = prepare
    original.assess = evaluate
    try:
        meta = original.run(prefix, device, steps, seeds, methods, interval)
        # Save a distinct completed-run artifact. The standard file is internal.
        meta.update(
            confirmation_text=HELD,
            check_device=str(extra[0].device),
            check_sum=int(extra[0].long().sum().item()),
            cuda_reduction=(
                int(
                    torch.arange(117, device=device, dtype=torch.float32)
                    .square()
                    .sum()
                    .item()
                )
            ),
        )
        import json

        Path("maturity_" + device + ".json").write_text(
            json.dumps(meta, separators=(",", ":"), allow_nan=False) + "\n"
        )
        return meta
    finally:
        original.Net, original.split, original.assess = oldnet, original_split, base
