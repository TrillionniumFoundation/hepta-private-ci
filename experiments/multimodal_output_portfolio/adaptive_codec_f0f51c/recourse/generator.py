"""Order-dependent Hepta and matched direct generators, with sparse ancestor replay."""

import numpy as np
import torch
from qvi_torch import LOW, QVI, SPAN, validate
from torch import nn
from torch.nn import functional as F

from nine_data import WORDS, T
from policy_tree import FROM, MENU, PATHS

MASK = tuple(sum(p) for p in PATHS)
GRANTS = tuple(p[-1] if p else 0 for p in PATHS)
PREV = tuple(PATHS.index(p[:-1]) if p else 0 for p in PATHS)
VISUAL = tuple(int(2 in p) for p in PATHS)


def ancestors(weights):
    if (
        weights.ndim != 2
        or weights.shape[1] != len(MENU)
        or not np.isfinite(weights).all()
    ):
        raise ValueError("invalid adjoint shape")
    n = len(weights)
    active = np.zeros((n, len(PATHS)), dtype=bool)
    rows, j = np.nonzero(weights)
    active[rows[:, None], FROM[j]] = True
    if not active.any(1).all():
        raise ValueError("empty decision support")
    for h in (4, 3, 2, 1):
        active[:, PREV[h]] |= active[:, h]
    return active


def branches(active):
    if (
        active.dtype != np.bool_
        or active.ndim != 2
        or active.shape[1] != len(PATHS)
        or not active[:, 0].all()
    ):
        raise ValueError("missing root")
    lookup = np.full(active.shape, -1, dtype=np.int64)
    for first, end in ((0, 1), (1, 3), (3, 5)):
        row, node = np.nonzero(active[:, first:end])
        if not len(row):
            break
        node += first
        parent = lookup[row, np.asarray(PREV)[node]]
        if first and np.any(parent < 0):
            raise ValueError("missing predecessor")
        lookup[row, node] = np.arange(len(row))
        yield row, node, parent
    if np.any(lookup[active] < 0):
        raise ValueError("disconnected forest")


class Generator(nn.Module):
    def __init__(self, kind, seed):
        super().__init__()
        if kind not in ("hepta", "direct"):
            raise ValueError("unregistered model")
        self.kind = kind
        with torch.random.fork_rng(devices=[]):
            torch.random.default_generator.manual_seed(seed)
            self.encoder = nn.Sequential(
                nn.Linear(265, 96, dtype=T),
                nn.SiLU(),
                nn.Linear(96, 64, dtype=T),
                nn.LayerNorm(64, dtype=T),
            )
            self.drive = nn.Linear(64, 5, dtype=T)
            self.join = nn.Sequential(nn.Linear(72, 64, dtype=T), nn.SiLU())
            self.text = nn.Linear(64, len(WORDS), dtype=T)
            self.sound = nn.Linear(64, 64, dtype=T)
            self.pixels = nn.Linear(64, 320, dtype=T)
            with torch.no_grad():
                self.pixels.weight.mul_(0.02)
                self.pixels.bias.zero_()
            if kind == "hepta":
                self.physical = QVI(
                    torch.randn(76, dtype=T) * 0.25, torch.randn(8, 6, dtype=T) * 0.4
                )
            else:
                self.start = nn.Linear(5, 8, dtype=T)
                self.update = nn.Linear(13, 8, dtype=T)

    def step(self, x, grant, mask, previous=None):
        """Only the currently entitled feature row, channel id, and carry enter a step."""
        if x.shape != (len(x), 260) or x.dtype != T or not torch.isfinite(x).all():
            raise ValueError("invalid input")
        if (
            grant.shape != mask.shape
            or mask.shape != (len(x),)
            or mask.dtype != torch.long
            or grant.dtype != torch.long
        ):
            raise ValueError("wrong mask shape")
        if previous is None:
            if (mask != 0).any() or (grant != 0).any():
                raise ValueError("initial acquisition")
        elif (
            (mask < 1) | (mask > 3) | (grant < 1) | (grant > 2) | ((mask & grant) == 0)
        ).any():
            raise ValueError("unavailable purchase")
        flags = torch.stack((mask & 1, mask >> 1), 1)
        h = self.encoder(torch.cat((x, F.one_hot(grant, 3).to(x), flags.to(x)), 1))
        u = self.drive(h).tanh()
        if self.kind == "hepta":
            start = self.physical.begin(u) if previous is None else previous
            state = self.physical.advance(start, u, 4)
            validate(state)
            code = 2 * (state[0] - LOW) / SPAN - 1
        else:
            code = (
                self.start(u)
                if previous is None
                else self.update(torch.cat((previous[0], u), 1))
            ).tanh()
            state = (code,)
        y = self.join(torch.cat((h, code), 1))
        return state, (
            self.text(y),
            F.softplus(self.sound(y)).view(-1, 4, 16),
            0.12 * self.pixels(y).tanh().view(-1, 5, 8, 8),
        )

    def forward(self, x, active=None):
        if x.shape != (len(x), 4, 260):
            raise ValueError("information sets")
        if active is None:
            active = np.ones((len(x), 5), dtype=bool)
        if len(active) != len(x):
            raise ValueError("row count")
        outputs = []
        carry = None
        for rows, nodes, parents in branches(active):
            mask = torch.as_tensor(np.asarray(MASK)[nodes], device=x.device)
            grants = torch.as_tensor(np.asarray(GRANTS)[nodes], device=x.device)
            prior = None if carry is None else tuple(v[parents] for v in carry)
            carry, pred = self.step(x[rows, mask], grants, mask, prior)
            outputs.append((rows, nodes, *pred))
        return tuple(outputs)
