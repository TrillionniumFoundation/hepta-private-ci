"""Train local contextual prices, an exponential replacement, and conventional controls."""

from pathlib import Path
import math
import sys
import json
import torch
import torch.nn.functional as F

import byte_net
from abandonment import RHO, transmit, quotes_to_coordinates
from contract_table import coefficients, digest, fast, multiple, pair, physical
from longer import Variant, DIGEST
import maturity as base
from maturity import lag

ARMS = [
    "amount",
    "uniform",
    "exponent",
    "plainexp",
    "reset",
    "direct",
    "local",
    "gru",
    "recency",
]
HOST = [2617, 2621, 2633, 2647]
T4 = [2707, 2711, 2719, 2729]
# Match the local voltage derivative at the contact for the second difference.
SCALE = 0.2111314833164215


def packet(z, co, amt, arm, truth=False):
    u, w = z.chunk(2, -1)
    t = w.tanh()
    if arm in ("amount", "uniform", "reset"):
        h, m = physical(u, t) if truth else fast(u, t, co, amt)
        v, r = pair(h, m)
    elif arm in ("exponent", "plainexp"):
        m = physical(u, t)[1] if truth else multiple(t, amt)
        v = torch.sigmoid(2 * u)
        r = torch.sigmoid(2 * (u + m.log()))
    else:
        raise ValueError(arm)
    return torch.cat([v, r], -1)


def receiver(j):
    a, b = j.chunk(2, -1)
    return torch.cat([2 * a - 1, (2 / SCALE) * (b - a)], -1)


def communicate(v, arm):
    if arm in ("uniform", "plainexp"):
        return receiver(v)
    d = 2 * math.pi * v
    if arm == "reset":
        offset = (RHO / (2 * math.pi)) * torch.sin(d)
    else:
        a = lag(d)
        b = a + lag(a)
        offset = (RHO / (6 * math.pi)) * (
            torch.sin(d)
            + torch.sin(a + d)
            - torch.sin(a)
            + torch.sin(b + d)
            - torch.sin(b)
        )
    p, q = offset.chunk(2, -1)
    return receiver(v + torch.cat([p, -q], -1))


def deliver(v, arm):
    """Round trip through physical optimal boundaries. Only the two prices cross each pair."""
    if arm not in ("amount", "exponent", "reset", "uniform", "plainexp"):
        raise ValueError(arm)
    r = 0.0 if arm in ("uniform", "plainexp") else RHO
    z = torch.stack(v.chunk(2, -1), -1)
    if arm == "reset":
        # All phase histories are zero, pressure still advances.
        c = z.flatten(0, 1)[:, None]
        msg, _ = transmit(c, rho=r)
        raw = quotes_to_coordinates(msg).reshape_as(z)
        y = torch.stack([torch.zeros_like(raw[:, 0])])
        states = []
        s = y[0]
        for w in raw.unbind(1):
            s = 0.5 * s + w
            states.append(s)
        from quotes import boundary, Q0, DQ

        prices = boundary(Q0 + DQ * torch.stack(states, 1))
    else:
        prices, _ = transmit(z, rho=r)
    y = quotes_to_coordinates(prices)
    j = y - 0.5 * lag(y) + 0.5
    return receiver(torch.cat(j.unbind(-1), -1)), prices


class Market(Variant):
    def __init__(self, arm):
        if arm in ("local", "gru", "recency"):
            super().__init__(arm)
            return
        if arm not in ARMS:
            raise ValueError(arm)
        super().__init__("local")
        self.arm = arm
        if arm != "direct":
            a, b = coefficients()
            self.register_buffer(
                "co", a if arm not in ("plainexp", "exponent") else torch.empty(0)
            )
            self.register_buffer("amt", b)

    def preact(self, x):
        e = F.pad(self.input(x), (0, 0, 3, 0))
        return self.body[0](
            torch.cat([e[:, 3 - j : 3 - j + x.size(1)] for j in range(4)], -1)
        )

    def features(self, x):
        if self.arm in ("local", "gru", "recency"):
            return super().features(x)
        z = self.preact(x)
        if self.arm == "direct":
            output = 2 * torch.sigmoid(2 * z) - 1
        else:
            output = communicate(packet(z, self.co, self.amt, self.arm), self.arm)
        return self.body[2](output)


def lightweight():
    torch.set_num_threads(1)
    torch.manual_seed(157)
    tokens = torch.randint(128, (8, 64))
    out = {}
    for arm in ARMS:
        torch.manual_seed(1559)
        m = Market(arm)
        y = m(tokens)
        F.cross_entropy(y.flatten(0, 1), tokens.flatten()).backward()
        if not all(
            p.grad is not None and torch.isfinite(p.grad).all() for p in m.parameters()
        ):
            raise ArithmeticError(arm)
        out[arm] = dict(
            causal=byte_net.causal(m, (tokens, tokens)),
            parameters=sum(p.numel() for p in m.parameters()),
            max_grad=max(p.grad.abs().max().item() for p in m.parameters()),
            logits=y.detach().abs().max().item(),
        )
        if arm in ARMS[:5]:
            with torch.no_grad():
                z = m.preact(tokens).double()
                raw = packet(z, None, None, arm, truth=True)
                d = communicate(raw, arm)
                r, prices = deliver(raw, arm)
                baseline = m.double()
                exact = baseline.head(baseline.body[2](r))
                error = float((d - r).abs().max())
                gap = float((y - exact).abs().max())
                if error > 1e-8 or gap > 1.0e-4:
                    raise ArithmeticError((arm, error, gap))
                out[arm].update(
                    transmitted=prices.numel(), inverse=error, logit_error=gap
                )
    return out


def run(prefix, passage, device, seeds, steps=900, interval=100, arms=ARMS):
    cls, old = base.Cohorts, base.HELD
    base.Cohorts, base.HELD = Market, DIGEST
    try:
        out = base.study(prefix, passage, device, steps, interval, seeds, arms)
        out["coefficients"] = list(map(digest, coefficients()))
        dest = Path("contract_" + device + ".json")
        dest.write_text(json.dumps(out, allow_nan=False, separators=(",", ":")) + "\n")
        return out
    finally:
        base.Cohorts, base.HELD = cls, old


if __name__ == "__main__":
    if len(sys.argv) == 1:
        print(json.dumps(lightweight(), indent=1, allow_nan=False))
    else:
        import os

        text = Path(sys.argv[1]).resolve()
        prefix = byte_net.raw(text)
        dst = Path(sys.argv[2]).resolve()
        dst.mkdir(exist_ok=False)
        os.chdir(dst)
        run(prefix, text.read_bytes()[700000:831073], "cpu", HOST)
