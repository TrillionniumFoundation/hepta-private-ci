"""Two physically separate reissue queues, one odd signed signal, identical trainable parameters."""
from itertools import product
import numpy as np
import torch
from audience_network import network as single
from joint_dates import SEEDS
from resource_opt import require
from roll_bank import Reissue, cell

BODIES = ("leak", "roll", "local", "bilateral", "centered")


def tasks():
    for spec in product(BODIES, ("fixed", "adaptive"), ("full", "joint"), SEEDS):
        yield "_".join(map(str, spec)), spec


class Bilateral(Reissue):
    def __init__(self, spec, seed_model):
        kind, risk, _, seed = spec
        super().__init__(("roll", risk, seed), [1.]*4)
        self.centered = kind == "centered"
        self.decode = seed_model.decode
        self.step = seed_model.step
        self.register_buffer("metric", seed_model.metric.clone())
        self.register_buffer("fee", seed_model.fee.clone())
        self.load_state_dict(seed_model.state_dict(), strict=True)

    def blank(self, like):
        zero = torch.zeros_like(like)
        return (zero,)+(zero, zero+self.q, zero+self.q)*2

    def signal_pair(self, m, plus, minus):
        # Stack both signs to evaluate the same physical table without sharing their carried mass.
        b, u, v = (torch.stack(z, 0) for z in zip(plus, minus, strict=True))
        live = 1.-u-v
        ref = .2-.015*b
        drive = torch.stack((m, -m), 0)
        hit, payoff = cell.evaluate(self.knots, ref-.085*drive).unbind(-1)
        w = (live*payoff-self.rest).tanh()
        later = .35*b+.65*w
        mass = live*hit
        if self.centered:
            base = cell.evaluate(self.knots, ref)[..., 1]
            slope = cell.evaluate(self.knots, ref, True)[..., 1]
            w0 = torch.tanh(live*base-self.rest)
            derivative = (-.085*.65)*live*(1.-w0.square())*slope
            change = .65*(w-w0)
            z = (change[0]-change[1])/(derivative[0]+derivative[1])
        else:
            z = (later[0]-later[1])/(2.*self.slope)
        return z, (later[0], v[0], mass[0], later[1], v[1], mass[1])

    def frame(self, x, state):
        h = state[0]
        gain, speed = self.contract.unbind(-1)
        m = torch.tanh(x+torch.tanh(gain)*h)
        z, carry = self.signal_pair(m, state[1:4], state[4:])
        return (h+torch.sigmoid(speed)*(z-h), *carry)


def model(spec, scale, schedule):
    body, risk, _, seed = spec
    require(body in BODIES, "generator")
    more = body in ("bilateral", "centered")
    base = single(("roll" if more else body, risk, seed), scale, schedule)
    net = Bilateral(spec, base) if more else base
    require(sum(p.numel() for p in net.parameters()) == 8450, "parameter budget")
    return net


def profile(kind):
    dim, tables = {"leak": (1, 0), "roll": (4, 1), "local": (4, 3),
                   "bilateral": (7, 2), "centered": (7, 6)}[kind]
    return dict(carry=16*dim, scalar_lookups_per_frame=16*tables)
