"""Exact boundary readout through twelve HCSNQ001 substeps from a fresh reset law."""

import math
from dataclasses import dataclass

import torch
from qvi_torch import DELTA, DIFF, DT, KILL, LOW, MU, RESET, SCALE, SIGMA, SPAN, H, K, R

MAX = 12


@dataclass(frozen=True)
class Flight:
    t: int
    b: torch.Tensor
    moments: torch.Tensor
    wait: torch.Tensor
    left: torch.Tensor

    def size(self):
        return sum(
            x.numel() for x in (self.b, self.moments, self.wait, self.left)
        ) // len(self.b)


class Short:
    """Borrow a model's parameters. Never claim a full physical state."""

    def __init__(self, net):
        self.net = net
        x = (torch.arange(40, device=net.p.device, dtype=net.p.dtype) + 0.5) * H
        self.map = torch.stack(
            (torch.ones_like(x), x, torch.exp(-K * x), torch.exp(-2 * K * x)), 1
        )
        self.laws = []
        for c in (K, 2 * K):
            self.laws.append(
                (
                    math.expm1(-c * H),
                    math.expm1(c * H),
                    math.exp(-c * H / 2),
                    math.exp(c * H / 2),
                )
            )

    def start(self, x):
        b, a, _, _ = self.net.begin(x)
        return Flight(
            0, b, a @ self.map, torch.zeros_like(b), a[:, :, : MAX - 1].clone()
        )

    def velocity(self, s, lower, gains):
        p = self.net.p
        b = s.b
        m, y, u, v = s.moments.unbind(2)
        hit = torch.exp(-K * (RESET - b))
        psi = hit * (2 - hit)
        amp = (-math.expm1(-R * 0.1)) / (1 - DELTA * psi)
        iv = (b + SIGMA**2 * K / (2 * R)) / R
        z = K * (RESET - b)
        reset = iv + (z + torch.expm1(-z)) / (R * K)
        call = ((K * y + u - m) / (R * K) + s.wait * reset - (1 - m) * iv) / SCALE
        risk = amp * (2 * u - v + s.wait * psi)
        normalized = 2 * (b - LOW) / SPAN - 1
        connect = torch.cat((lower, normalized[:, :4] @ p[52:68].view(4, 4).T), 1)
        d = (
            p[20:28]
            + connect
            + call * gains[:, 0]
            + risk * gains[:, 1]
            + normalized * p[44:52]
        )
        return 1.5 * (LOW + SPAN * torch.sigmoid(d) - b)

    def step(self, s, lower, gains):
        velocity = self.velocity(s, lower, gains)
        b = s.b + DT * velocity
        if s.t == MAX - 1:
            empty = b.new_empty((len(b), 8, 0))
            return Flight(MAX, b, empty, empty, empty)
        r = DIFF + (MU - velocity) / (2 * H)
        l = DIFF - (MU - velocity) / (2 * H)
        m, y, u, v = s.moments.unbind(2)
        zero = s.left[:, :, 0]
        loss = DT * KILL * zero
        wait = math.exp(R * DT) * s.wait + math.exp(-R * 7.5 * DT) * loss
        x = y + DT * H * ((r - l) * m + (l - KILL / 2) * zero)
        moment = [m - loss, x]
        for old, (dr, dl, f0, ghost) in zip((u, v), self.laws, strict=True):
            change = old * (r * dr + l * dl) + zero * ((l - KILL) * f0 - l * ghost)
            moment.append(old + DT * change)
        f = s.left
        if f.shape[2] == 1:
            prefix = f.new_empty((len(b), 8, 0))
        else:
            head = (1 - DT * (r + KILL)) * zero + DT * l * f[:, :, 1]
            tail = (1 - DT * 2 * DIFF) * f[:, :, 1:-1] + DT * (
                r[:, :, None] * f[:, :, :-2] + l[:, :, None] * f[:, :, 2:]
            )
            prefix = torch.cat((head[:, :, None], tail), 2)
        return Flight(s.t + 1, b, torch.stack(moment, 2), wait, prefix)

    def advance(self, state, x, steps):
        if (
            type(steps) is not int
            or steps < 0
            or type(state) is not Flight
            or state.t < 0
            or state.t + steps > MAX
            or x.shape != (len(state.b), 5)
            or x.device != self.net.p.device
            or x.dtype != torch.float64
        ):
            raise ValueError("not a supported short continuation")
        p = self.net.p
        gains = torch.logaddexp(p[28:44].view(8, 2), p.new_zeros(())) * self.net.sign
        lower = x @ p[:20].view(4, 5).T
        s = state
        for _ in range(steps):
            s = self.step(s, lower, gains)
        return s
