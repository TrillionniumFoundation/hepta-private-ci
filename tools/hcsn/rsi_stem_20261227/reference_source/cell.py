"""Two-stage rollover, endogenous boundary and an exact two-state renewal map."""
from fractions import Fraction

import torch
from torch import nn


def contract():
    # D=1, mu=0, r=4, delta=3, q=5, lambda=4, coupon=1, face=1, tax=0.
    d1 = Fraction(5, 9)
    d2 = (1 + 4 * d1) / 9
    slope = Fraction(2, 3)
    recovery = (3 * d2 - slope * d1) / (3 - slope)
    j = 2 * (d2 - recovery)
    k = 1 + 2 * (1 - d2)
    w = 3 * j / 5
    u = (j + 6 * w) / 5
    b = (k / 2 + u - w) / 3
    a = k / 4 - b - u
    return (d1, d2, recovery, k, b, a, u, w)


D1, D2, RECOVERY, K, B, A, U, W = map(float, contract())
ALPHA = RECOVERY / B
GAIN = 0.35
BIAS = 0.825


def channels(x):
    """Return normalized equity, loss and jitter-averaged real hit probability."""
    y = x.clamp_min(0)
    z = torch.exp(-y)
    zz = z * z
    z3 = zz * z
    # Use matching and smooth pasting to remove the large cancelling constants.
    gap = -torch.expm1(-y)
    call = gap.square() * ((A/B)*(2+z) + (U/B)*(3+2*z+zz)) + (W/B)*(y*zz*zz-gap)
    put = (1 + 3 * y) * z3
    hit = torch.where(x >= 0, (0.625 + 0.5 * y) * zz, 1 - 0.375 * torch.exp(2*x.clamp_max(0)))
    return call, put, hit


def advance(b, ready, drive, gain=GAIN, mode="dual"):
    x = BIAS - drive - gain * b
    c, p, f = channels(x)
    if mode == "no_call":
        c = torch.zeros_like(c) + 0.5
    elif mode == "no_put":
        p = torch.zeros_like(p) + 0.5
    elif mode == "no_reset":
        ready = torch.ones_like(ready)
    elif mode != "dual":
        raise ValueError(mode)
    events = ready * f
    target = (3*c + 9*p + 4*events) / 16
    return 0.25*b + 0.75*target, 0.5 + 0.5*ready - events, events


def flow(drives, state=None, gain=GAIN, mode="dual"):
    """Time-major input [T, ..., width]. Only b crosses the layer interface."""
    if drives.shape[0] == 0:
        raise ValueError("empty sequence")
    b, ready = (torch.full_like(drives[0], 0.5),) * 2 if state is None else state
    trace, events = [], []
    for drive in drives.unbind(0):
        b, ready, fired = advance(b, ready, drive, gain, mode)
        trace.append(b)
        events.append(fired)
    return torch.stack(trace), (b, ready), torch.stack(events)


class Encoder(nn.Module):
    """All interlayer values are affine recodings of the normalized log boundary."""
    def __init__(self, features, width, depth=2, mode="dual"):
        super().__init__()
        self.layers = nn.ModuleList(
            nn.Linear(features if i == 0 else width, width) for i in range(depth)
        )
        self.mode = mode
        if not self.layers:
            raise ValueError("positive depth required")

    def forward(self, x, states=None):
        if states is None:
            states = [None] * len(self.layers)
        carry = []
        for layer, state in zip(self.layers, states, strict=True):
            u = layer(x)
            b, final, _ = flow(u, state, mode=self.mode)
            x = 6 * (b - 0.375)
            carry.append(final)
        return x, carry
