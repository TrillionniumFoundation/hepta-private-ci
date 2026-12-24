"""Differentiable Hepta boundary transport for chunks in one eight-frame window.

The returned state belongs to a fixed model and an ordered batch. Carry it between
chunks of the same window. Pass None to start a new window. Keep field tables in
float32 or float64. No compiler, native runtime or generated program is required.
"""

from typing import NamedTuple
from functools import lru_cache

import torch
from torch import Tensor, nn

from cohort import SmoothTable, lookup
from contracts import coefficients, contract_grid
from killed import Killed


class Window(NamedTuple):
    clocks: tuple[Tensor, ...] = ()
    boundaries: tuple[Tensor, ...] = ()
    emissions: tuple[Tensor, ...] = ()


class Trace(NamedTuple):
    boundary: Tensor
    message: Tensor
    call: Tensor
    put: Tensor
    first_passage: Tensor
    active: Tensor
    refractory: Tensor
    state: Window


@lru_cache(1)
def field_data():
    bank, _ = contract_grid()
    moment = lookup()[0].permute(1, 2, 0)
    directions = bank[:-3].reshape(769, 193, 5)[..., 2:]
    base = torch.cat((moment, directions), -1)
    rest = torch.cat((torch.from_numpy(Killed().moments(0.0, 0.2)), bank[-3:]))
    return base.contiguous(), rest


def split_channels(values, c):
    # The equity directions come with gain 8. The loss direction has gain 6.
    survival, call, put, k, r, p = values.unbind(-1)
    a, b, g = c.unbind(-1)
    return survival, call + (k * a + r * b) / 8, put + p * g / 6


class BoundaryFlow(nn.Module):
    """Share the fixed grid over all layers. Inputs are [batch, frames, units]."""

    def __init__(self, *, dtype=torch.float32, whiten=True):
        super().__init__()
        if dtype not in (torch.float32, torch.float64):
            raise ValueError("use float32 or float64")
        grid, rest = field_data()
        if whiten:
            from balance import basis

            center, mix, _ = basis("dual")
        else:
            center = torch.zeros(8, dtype=torch.double)
            mix = torch.eye(8, dtype=torch.double)
        for key, v in (("grid", grid), ("rest", rest), ("center", center), ("mix", mix)):
            self.register_buffer(
                key, v.to(dtype=dtype, copy=True), persistent=key in ("center", "mix")
            )

    def sample(self, age, distance):
        i, a = SmoothTable.axis(age * 256, 769)
        j, b = SmoothTable.axis((distance - 0.05) * 640, 193)
        rows = self.grid[i.unsqueeze(-1), j.unsqueeze(-2)]

        def interpolate(v, w):
            # Keep the derivatives proportional to adjacent knot differences.
            low, mid, high = v.unbind(-2)
            return mid + w[..., 0, None] * (low - mid) + w[..., 2, None] * (high - mid)

        return interpolate(interpolate(rows, b.unsqueeze(-2)), a)

    def forward(
        self, drive: Tensor, logits: Tensor | None = None, state: Window | None = None
    ) -> Trace:
        if drive.ndim != 3 or not drive.numel():
            raise ValueError("expected a nonempty [batch, frames, units] drive")
        if (
            drive.dtype not in (torch.float32, torch.float64)
            or drive.dtype != self.grid.dtype
            or drive.device != self.grid.device
        ):
            raise ValueError("model and input must have matching float32/64 type and device")
        state = Window() if state is None else state
        n = drive.shape[-1]
        clocks, bounds, emissions = state
        start = len(clocks)
        if len(bounds) != start or len(emissions) != start or start + drive.size(1) > 8:
            raise ValueError("inconsistent state or window longer than eight frames")
        zero = torch.zeros_like(drive[:, 0])
        for t in (*clocks, *bounds, *emissions):
            if t.shape != zero.shape or t.dtype != drive.dtype or t.device != drive.device:
                raise ValueError("window is incompatible with drive")
        if logits is None:
            logits = drive.new_zeros(n, 2)
        if logits.shape != (n, 2) or logits.dtype != drive.dtype or logits.device != drive.device:
            raise ValueError("expected matching [units, 2] contract logits")
        c = coefficients(logits)
        _, c0, p0 = split_channels(self.rest, c)
        calls, puts, active, rests = [], [], [], []

        for d in drive.unbind(1):
            i = len(clocks)
            last = bounds[-1] if i else zero
            clock = (clocks[-1] if i else zero) + 0.1 + 0.07 * torch.tanh(d + 4 * last)
            times = [zero]
            distances = [zero + 0.2]
            masses = [zero + 1.0]
            for j in range(3, i + 1):
                times.append(clocks[j - 1])
                distances.append(0.2 - bounds[j - 1])
                masses.append(emissions[j - 3])
            weight = torch.stack(masses)
            field = self.sample(clock - torch.stack(times), torch.stack(distances))
            s, x, y = split_channels(field, c)
            survived = (weight * s).sum(0)
            call = (weight * x).sum(0)
            # At the observation just before release, the previous two cohorts
            # and the new hits are still refractory. The oldest then re-enters.
            waiting = sum(emissions[-2:], zero)
            fire = 1 - waiting - survived
            refractory = 1 - survived
            put = refractory + (weight * y).sum(0)
            b = 0.35 * last + 0.08775 * torch.tanh(8 * (call - c0) + 6 * (put - p0))
            clocks += (clock,)
            emissions += (fire,)
            bounds += (b,)
            calls.append(call)
            puts.append(put)
            active.append(survived)
            rests.append(refractory)
        state = Window(clocks, bounds, emissions)
        end = len(clocks)
        raw = torch.stack(bounds, 1)
        # Keep the same reduction layout for each frame in every chunking.
        msg = torch.stack(
            [
                sum((self.mix[i, j] * (bounds[j] - self.center[j]) for j in range(i + 1)), zero)
                for i in range(start, end)
            ],
            1,
        )
        return Trace(
            raw[:, start:],
            msg,
            torch.stack(calls, 1),
            torch.stack(puts, 1),
            torch.stack(emissions[start:], 1),
            torch.stack(active, 1),
            torch.stack(rests, 1),
            state,
        )


class HeptaContinuousSpiking(nn.Module):
    """A stack of boundary-only layers, with one learnable contract per neuron."""

    def __init__(
        self,
        features: int,
        classes: int,
        width: int = 24,
        depth: int = 2,
        *,
        learn_contract: bool = True,
        dtype=torch.float32,
        whiten=True
    ):
        super().__init__()
        if min(features, classes, width, depth) < 1:
            raise ValueError("dimensions must be positive")
        self.flow = BoundaryFlow(dtype=dtype, whiten=whiten)
        self.blocks = nn.ModuleList(
            nn.Linear(features if i == 0 else width, width, dtype=dtype) for i in range(depth)
        )
        for block in self.blocks:
            nn.init.normal_(block.weight, std=0.65 / block.in_features**0.5)
            nn.init.zeros_(block.bias)
        self.contract_logit = nn.Parameter(
            torch.zeros(depth, width, 2, dtype=dtype), requires_grad=learn_contract
        )
        self.head = nn.Linear(8 * width, classes, dtype=dtype)

    def stream(self, x: Tensor, states: tuple[Window, ...] | None = None) -> tuple[Trace, ...]:
        if x.ndim != 3 or not x.numel() or x.shape[2] != self.blocks[0].in_features:
            raise ValueError("expected [batch, frames, features]")
        if states is None:
            states = tuple(Window() for _ in self.blocks)
        if len(states) != len(self.blocks) or len({len(s.clocks) for s in states}) != 1:
            raise ValueError("expected one synchronized window per layer")
        traces = []
        for i, layer in enumerate(self.blocks):
            driven = torch.stack([layer(frame.contiguous()) for frame in x.unbind(1)], 1)
            trace = self.flow(driven, self.contract_logit[i], states[i])
            x = trace.message
            traces.append(trace)
        return tuple(traces)

    def encode(self, x: Tensor) -> Tensor:
        return self.stream(x)[-1].message

    def forward(self, x: Tensor) -> Tensor:
        if x.ndim != 3 or x.size(1) != 8:
            raise ValueError("the classifier reads one eight-frame window")
        return self.head(self.encode(x).flatten(1))
