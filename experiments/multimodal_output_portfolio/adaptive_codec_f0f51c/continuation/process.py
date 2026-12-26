"""All heads see only the current eight boundaries. Reference pictures live outside."""

import numpy as np
import torch
from boundary import DTYPE, LOW, SPAN, Evolution
from generator import GRANTS, branches
from torch import nn
from torch.nn import functional as F

from build_inputs import SIZE


class Process(nn.Module):
    def __init__(self, kind, seed):
        super().__init__()
        self.kind = kind
        with torch.random.fork_rng(devices=[]):
            torch.random.default_generator.manual_seed(seed)
            self.encode = nn.Sequential(
                nn.Linear(SIZE + 5, 64, dtype=DTYPE),
                nn.SiLU(),
                nn.Linear(64, 8, dtype=DTYPE),
            )
            self.decode = nn.Sequential(nn.Linear(8, 64, dtype=DTYPE), nn.SiLU())
            self.text = nn.Linear(64, 4, dtype=DTYPE)
            self.sound = nn.Linear(64, 64, dtype=DTYPE)
            self.pixels = nn.Linear(64, 320, dtype=DTYPE)
            with torch.no_grad():
                self.pixels.weight.mul_(0.01)
                self.pixels.bias.zero_()
            self.core = Evolution(kind)

    def step(self, x, grant, previous=None):
        if (
            x.ndim != 2
            or x.shape[1] != SIZE + 2
            or x.dtype != DTYPE
            or not torch.isfinite(x).all()
            or grant.dtype != torch.long
            or grant.shape != (len(x),)
        ):
            raise ValueError("malformed evidence")
        text = x[:, SIZE:]
        if previous is None:
            if (
                (grant != 0).any()
                or (text.sum(1) != 1).any()
                or ((text != 0) & (text != 1)).any()
            ):
                raise ValueError("missing initial text")
        elif (
            previous.shape != (len(x), 8)
            or previous.dtype != DTYPE
            or not torch.isfinite(previous).all()
            or (text != 0).any()
            or ((grant < 1) | (grant > 2)).any()
            or previous.min() < LOW - 1e-14
            or previous.max() > LOW + SPAN + 1e-14
        ):
            raise ValueError("malformed jump")
        b = (
            LOW
            + SPAN * self.encode(torch.cat((x, F.one_hot(grant, 3).to(x)), 1)).sigmoid()
        )
        if previous is not None:
            b = 0.5 * (b + previous)
        b = self.core.advance(b, 1)[0]
        return b, self.emit(b)

    def emit(self, b):
        y = self.decode(2 * (b - LOW) / SPAN - 1)
        return (
            self.text(y),
            F.softplus(self.sound(y)).view(-1, 4, 16),
            0.48 * self.pixels(y).tanh().view(-1, 5, 8, 8),
        )

    def forward(self, x, active=None):
        if x.shape != (len(x), 3, SIZE + 2):
            raise ValueError("evidence bank")
        if active is None:
            active = np.ones((len(x), 5), dtype=bool)
        if len(active) != len(x):
            raise ValueError("wrong active shape")
        results = []
        state = None
        for rows, nodes, parents in branches(active):
            grants = torch.as_tensor(np.asarray(GRANTS)[nodes], device=x.device)
            old = None if state is None else state[parents]
            state, out = self.step(x[rows, grants], grants, old)
            results.append((rows, nodes, *out))
        return tuple(results)
