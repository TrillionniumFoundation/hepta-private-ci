"""An initial-condition-only recurrent API. No observation enters after begin()."""

import math
from types import SimpleNamespace

import torch
from qvi_torch import DT, LOW, QVI, SPAN, deposit
from torch import nn

DTYPE = torch.float64
COUNT = 24


def clock(phase, device):
    t = phase / 6
    return torch.tensor(
        [t, t * t, math.sin(math.pi * t), math.cos(math.pi * t), 1.0],
        device=device,
        dtype=DTYPE,
    )


def constrained(raw):
    alpha = 0.02 + 0.104 * raw[28:44].sigmoid()
    gain = torch.log(torch.expm1(alpha))
    matrix = raw[52:].reshape(4, 4).tanh()
    feedback = raw[44:52].tanh()
    scale = torch.clamp(matrix.abs().sum(1) + feedback[4:].abs(), min=1.0)
    return torch.cat(
        (
            raw[:28],
            gain,
            feedback[:4],
            feedback[4:] / scale,
            (matrix / scale[:, None]).flatten(),
            raw.new_zeros(8),
        )
    )


def start_law(b):
    return b, deposit(b), b.new_zeros((*b.shape, 8)), torch.zeros_like(b)


class Evolution(nn.Module):
    def __init__(self, kind):
        super().__init__()
        self.kind = kind
        if kind == "H":
            self.raw = nn.Parameter(0.5 * torch.randn(68, dtype=DTYPE))
            fixed = QVI(torch.zeros(76, dtype=DTYPE), torch.zeros(8, 6, dtype=DTYPE))
            for n, b in fixed.named_buffers():
                self.register_buffer(n, b)
        elif kind == "R":
            self.map = nn.Linear(13, 8, dtype=DTYPE)
        elif kind != "F":
            raise ValueError("unknown evolution")

    def advance(self, b, periods=6):
        if (
            type(periods) is not int
            or not 1 <= periods <= 6
            or b.dtype != DTYPE
            or b.ndim != 2
            or b.shape[1] != 8
        ):
            raise ValueError("eight boundaries required")
        physical = self.kind == "H"
        if physical:
            state = start_law(b)
            kernel = SimpleNamespace(
                p=constrained(self.raw),
                sign=self.sign,
                call=self.call,
                psi=self.psi,
                waiting=self.waiting,
            )
        output = []
        for phase in range(1, periods + 1):
            u = clock(phase, b.device).expand(len(b), 5)
            if physical:
                state = QVI.advance(kernel, state, u, 4)
                b = state[0]
            elif self.kind == "R":
                for _ in range(4):
                    z = 2 * (b - LOW) / SPAN - 1
                    target = LOW + SPAN * self.map(torch.cat((z, u), 1)).sigmoid()
                    b = b + 1.5 * DT * (target - b)
            output.append(b)
        return torch.stack(output)

    @torch.no_grad()
    def recover(self, y, periods=6, iterations=32):
        if self.kind != "H" or type(iterations) is not int or iterations < 1:
            raise ValueError("unsupported inverse")
        b = torch.full_like(y, LOW + SPAN / 2)
        anchor = (1 - 1.5 * DT) ** (4 * periods)
        for _ in range(iterations):
            b = (b + (y - self.advance(b, periods)[-1]) / anchor).clamp(LOW, LOW + SPAN)
        return b
