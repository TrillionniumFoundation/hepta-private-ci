"""A layered stream of rolling boundaries with a bounded-memory segmented classifier."""

import json
from pathlib import Path
from typing import NamedTuple

import numpy as np
import torch
from torch import nn
import torch.nn.functional as F

from roll_cell import run, table, evaluate, equilibrium
from roll_native import native


class Progress(NamedTuple):
    layers: tuple[torch.Tensor, ...]
    segment: int
    count: int
    mean: torch.Tensor
    m2: torch.Tensor
    scores: torch.Tensor


class RollingNetwork(nn.Module):
    """Each layer sends scaled log boundaries. encode has no implicit window resets."""

    def __init__(self, features, width, depth, classes, *, segments=4, frames=32, compiled=False):
        super().__init__()
        if min(features, width, depth, classes, segments, frames) < 1:
            raise ValueError("positive dimensions required")
        self.segments = segments
        self.frames = frames
        self.width = width
        self.compiled = compiled
        self.blocks = nn.ModuleList(
            [nn.Linear(features if k == 0 else width, width) for k in range(depth)]
        )
        self.head = nn.Linear(width * 2 * segments, classes)
        self.register_buffer("center", torch.zeros(features))
        self.register_buffer("spread", torch.ones(features))
        ctrl = table()
        q, _ = equilibrium(ctrl)
        self.scale = float(abs(0.085 * (1 - 2 * q) * evaluate(ctrl, np.array(0.2), True)[1]))

    def _check(self, x):
        if (
            x.ndim != 3
            or min(x.shape) < 1
            or x.shape[-1] != self.center.numel()
            or x.device != self.center.device
            or x.dtype != self.center.dtype
            or x.dtype not in (torch.float32, torch.float64)
            or not torch.isfinite(x).all()
        ):
            raise ValueError("finite [batch, time, features] must match the module")

    def _encode(self, x, layers):
        x = (x - self.center) / self.spread
        step = native if self.compiled else run
        new = []
        if layers is None:
            layers = [None] * len(self.blocks)
        if len(layers) != len(self.blocks):
            raise ValueError("one incoming state per layer")
        for block, state in zip(self.blocks, layers):
            if state is not None and (
                state.shape != (3, len(x), self.width)
                or state.device != x.device
                or state.dtype != x.dtype
                or not torch.isfinite(state).all()
                or state[0].abs().max() > 1
                or state[1:].min() < 0
                or state[1:].max() > 0.294
            ):
                raise ValueError("invalid layer state")
            x, s = step(block(x), state)
            x = x / self.scale
            new.append(s)
        return x, tuple(new)

    def encode(self, x, layers=None):
        """Time-preserving encoder for arbitrary chunk lengths, with graph-carrying state."""
        self._check(x)
        return self._encode(x, layers)

    def forward(self, x):
        self._check(x)
        if x.shape[1] != self.frames * self.segments:
            raise ValueError("forward expects exactly one classification window")
        y, _ = self._encode(x, None)
        pieces = y.unflatten(1, (self.segments, self.frames))
        stats = torch.cat((pieces.mean(2), 0.5 * (pieces.var(2, correction=0) + 1e-6).log()), -1)
        return self.head(stats.flatten(1))

    def stream(self, x, state=None):
        """Return [batch,finished windows,classes] and carry, resetting only on window ends."""
        self._check(x)
        if state is not None:
            if not (0 <= state.segment < self.segments and 0 <= state.count < self.frames):
                raise ValueError("invalid counters")
            for t, w in (
                (state.mean, self.width),
                (state.m2, self.width),
                (state.scores, self.head.out_features),
            ):
                if (
                    t.shape != (len(x), w)
                    or t.device != x.device
                    or t.dtype != x.dtype
                    or not torch.isfinite(t).all()
                ):
                    raise ValueError("invalid pooling state")
        offset = 0
        complete = []
        while offset < x.size(1):
            if state is None:
                layers = None
                idx = count = 0
                mu = m2 = x.new_zeros((len(x), self.width))
                score = self.head.bias.expand(len(x), -1)
            else:
                layers, idx, count, mu, m2, score = state
            n = min(x.size(1) - offset, self.frames - count)
            z, layers = self._encode(x[:, offset : offset + n], layers)
            offset += n
            variance, mean = torch.var_mean(z, dim=1, correction=0)
            total = count + n
            delta = mean - mu
            mu = mu + delta * (n / total)
            m2 = m2 + n * variance + delta.square() * (count * n / total)
            count = total
            if count == self.frames:
                f = torch.cat([mu, 0.5 * (m2 / self.frames + 1e-6).log()], -1)
                score = score + F.linear(
                    f, self.head.weight.narrow(1, idx * 2 * self.width, 2 * self.width)
                )
                idx += 1
                count = 0
                mu = m2 = torch.zeros_like(mu)
            if idx == self.segments:
                complete.append(score)
                state = None
            else:
                state = Progress(layers, idx, count, mu, m2, score)
        outputs = (
            torch.stack(complete, 1)
            if complete
            else x.new_empty((len(x), 0, self.head.out_features))
        )
        return outputs, state


def activity_model(*, compiled=False):
    """Load the teacher-free first-layer fit. Expects six unstandardized sensor channels."""
    here = Path(__file__).resolve().parent
    spec = json.loads((here / "roll_transform.json").read_text())
    record = json.loads((here / "roll_spatial_roll_1_log.json").read_text())
    if (
        record["source"] != spec["sha"]
        or record["arm"] != "roll"
        or record["metric"] != "log"
        or record["depth"] != 1
    ):
        raise ValueError("inconsistent activity model")
    net = RollingNetwork(6, 16, 2, 6, compiled=compiled).float()
    mapped = {"center": torch.tensor(spec["mean"]), "spread": torch.tensor(spec["sd"])}
    for k, v in record["params"].items():
        mapped[k.replace("embed.", "blocks.0.").replace("out.", "blocks.1.")] = torch.tensor(v)
    net.load_state_dict(mapped)
    return net.eval()
