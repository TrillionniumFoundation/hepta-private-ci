"""From visible instruction and two recordings to eight moving physical boundaries."""

from dataclasses import dataclass

import torch
from boundary import DTYPE, LOW, SPAN, Evolution
from torch import nn
from torch.nn import functional as F

import features as ft


class Stream(nn.Module):
    def __init__(self, width):
        super().__init__()
        self.first = nn.Sequential(
            nn.Linear(width, 32, dtype=DTYPE), nn.LayerNorm(32, dtype=DTYPE), nn.SiLU()
        )
        self.lag = nn.Sequential(
            nn.Linear(5 * 32, 48, dtype=DTYPE), nn.LayerNorm(48, dtype=DTYPE), nn.SiLU()
        )
        self.pool = nn.Sequential(
            nn.Linear(7 * 48, 64, dtype=DTYPE), nn.LayerNorm(64, dtype=DTYPE), nn.SiLU()
        )

    def forward(self, x):
        step = x.shape[1] // 35
        z = self.first(x)
        seq = F.pad(z, (0, 0, 2, 2)).unfold(1, 5, step).flatten(2)
        h = self.lag(seq)
        return self.pool(h.reshape(len(x), 7, 5, 48).amax(2).flatten(1))


@dataclass(frozen=True)
class Output:
    logits: torch.Tensor
    sound: torch.Tensor
    residual: torch.Tensor


def restrict(x, y, seen):
    """Remove unowned features before any linear, temporal or normalization layer."""
    use_a = (seen & 1).bool()
    use_v = (seen & 2).bool()
    a = torch.where(use_a[:, None, None], x[:, 40:], 0.0)
    v = torch.where(use_v[:, None, None], y[:, 20:], 0.0)
    return torch.cat((x[:, :40], a), 1), torch.cat((y[:, :20], v), 1)


class Grid(nn.Module):
    def __init__(self, kind, seed):
        super().__init__()
        if kind not in ("H", "F", "R"):
            raise ValueError("evolution")
        self.kind = kind
        with torch.random.fork_rng(devices=[]):
            torch.random.default_generator.manual_seed(seed)
            self.voice = Stream(64)
            self.vision = Stream(128)
            self.merge = nn.Sequential(
                nn.Linear(134, 96, dtype=DTYPE),
                nn.LayerNorm(96, dtype=DTYPE),
                nn.SiLU(),
                nn.Linear(96, 8, dtype=DTYPE),
            )
            self.time = nn.Sequential(
                nn.Linear(11, 72, dtype=DTYPE),
                nn.SiLU(),
                nn.Linear(72, 64, dtype=DTYPE),
                nn.SiLU(),
            )
            self.text = nn.Linear(64, 8, dtype=DTYPE)
            self.sound = nn.Linear(64, 32, dtype=DTYPE)
            self.film = nn.Linear(64, 320, dtype=DTYPE)
            self.still = nn.Linear(64, 64, dtype=DTYPE)
            with torch.no_grad():
                for module in (self.film, self.still):
                    module.weight.mul_(0.01)
                    module.bias.zero_()
            self.register_buffer("timing", torch.eye(3, dtype=DTYPE))
            self.core = Evolution(kind)

    def begin(self, x, y, q, seen):
        if (
            x.shape != (len(q), 70, 64)
            or y.shape != (len(q), 35, 128)
            or seen.shape != q.shape
            or q.ndim != 1
        ):
            raise ValueError("input")
        if (
            q.dtype != torch.long
            or seen.dtype != torch.long
            or ((q < 0) | (q > 1) | (seen < 0) | (seen > 3)).any()
        ):
            raise ValueError("grant")
        x, y = restrict(x, y, seen)
        z = torch.cat(
            (
                self.voice(x),
                self.vision(y),
                F.one_hot(q, 2).to(x),
                F.one_hot(seen, 4).to(x),
            ),
            1,
        )
        return LOW + SPAN * self.merge(z).sigmoid()

    def emit(self, initial, q):
        # The only mutable neural state is a fresh reset law at the eight boundaries.
        # The instruction remains available to select its legal output vocabulary.
        b = self.core.advance(initial, 3).transpose(0, 1)
        z = 2 * (b - LOW) / SPAN - 1
        hidden = self.time(torch.cat((z, self.timing.expand(len(q), -1, -1)), dim=2))
        final = hidden[:, -1]
        logit = self.text(final).reshape(-1, 2, 4)[
            torch.arange(len(q), device=q.device), q
        ]
        sound = F.softplus(self.sound(hidden)).reshape(-1, 6, 16)
        p = torch.cat((self.film(hidden).flatten(1), self.still(final)), 1)
        return Output(logit, sound, 0.18 * p.tanh().view(-1, 16, 8, 8))

    def forward(self, x, y, q, seen):
        return self.emit(self.begin(x, y, q, seen), q)

    def inference(self, data: ft.Evidence):
        if self.training:
            raise RuntimeError("use eval mode")
        tensors = [
            torch.as_tensor(v, device=self.timing.device)
            for v in (data.acoustic, data.visual, data.cue, data.seen)
        ]
        return self(*tensors)


def loss_parts(out, bank, index, question, seen):
    correct = bank["labels"][index, question]
    cross = F.cross_entropy(out.logits, correct, reduction="none")
    spectrum = (out.sound - bank["sound"][index]).square().mean((1, 2))
    key = seen >> 1
    difference = bank["tile"][index, key]
    residual = out.residual
    pixels = bank["mse"][index, key] + (residual * (residual + 2 * difference)).mean(
        (2, 3)
    )
    return cross, pixels[:, -1] / 0.0025, spectrum, pixels[:, :15].mean(1) / 0.0025


def supervised(parts):
    cross, image, wave, video = parts
    return cross + 0.2 * wave + 0.10 * (image + video)


def probability(parts):
    cross, image, wave, video = parts
    return torch.stack(
        (
            (-cross).exp(),
            (1 + image).reciprocal(),
            (1 + wave).reciprocal(),
            (1 + video).reciprocal(),
        ),
        1,
    )
