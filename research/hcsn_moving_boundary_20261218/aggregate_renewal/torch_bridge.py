"""Single-path CPU/FP64 Torch bridge for aggregate renewal intensity."""

import numpy as np
import torch
from torch.autograd.function import once_differentiable

from .forward import AggregateProfile, evaluate
from .manual import vjp


class _AggregateFunction(torch.autograd.Function):
    @staticmethod
    def forward(ctx, boundary, initial_margin, reset_margin, drift, sigma, profile):
        ctx.save_for_backward(boundary, initial_margin, reset_margin, drift, sigma)
        ctx.tape = evaluate(
            profile,
            boundary.detach().numpy(),
            initial_margin.item(),
            reset_margin.item(),
            drift.item(),
            sigma.item(),
        )
        return torch.from_numpy(np.array(ctx.tape.intensity, copy=True))

    @staticmethod
    @once_differentiable
    def backward(ctx, upstream):
        tensors = ctx.saved_tensors
        result = vjp(ctx.tape, upstream.detach().numpy())
        names = ("boundary", "initial_margin", "reset_margin", "drift", "sigma")
        return (
            *[
                torch.as_tensor(
                    result["gradients"][name], dtype=t.dtype, device=t.device
                )
                for name, t in zip(names, tensors)
            ],
            None,
        )


class AggregateIntensity(torch.nn.Module):
    """Relative-margin inputs, fixed profile, and first derivatives of J/count.

    Stored terminal density is not exposed as an autograd output. Persist the
    profile alongside checkpoints. No GPU, trainable clock/delay, cusp-corrected
    mapping or higher-order derivative is provided by this bridge.
    """

    def __init__(self, profile: AggregateProfile):
        super().__init__()
        if not isinstance(profile, AggregateProfile):
            raise TypeError("an AggregateProfile is required")
        self.profile = profile

    def forward(self, boundary, initial_margin, reset_margin, drift, sigma):
        if (
            not isinstance(boundary, torch.Tensor)
            or boundary.dtype != torch.float64
            or boundary.device.type != "cpu"
            or boundary.ndim != 1
            or boundary.numel() != len(self.profile.times)
        ):
            raise ValueError(
                "a CPU/FP64 boundary vector matching fixed times is required"
            )
        scalars = []
        for value in (initial_margin, reset_margin, drift, sigma):
            if isinstance(value, torch.Tensor):
                if (
                    value.dtype != torch.float64
                    or value.device.type != "cpu"
                    or value.ndim != 0
                ):
                    raise ValueError("physical tensors must be CPU/FP64 scalars")
                scalars.append(value)
            else:
                converted = torch.tensor(value, dtype=torch.float64)
                if converted.ndim != 0:
                    raise ValueError("physical inputs must be scalars")
                scalars.append(converted)
        return _AggregateFunction.apply(boundary, *scalars, self.profile)

    def mean_count(self, boundary, initial_margin, reset_margin, drift, sigma):
        intensity = self(boundary, initial_margin, reset_margin, drift, sigma)
        weights = torch.full_like(intensity, self.profile.dt)
        weights[0] *= 0.5
        weights[-1] *= 0.5
        return (weights * intensity).sum()
