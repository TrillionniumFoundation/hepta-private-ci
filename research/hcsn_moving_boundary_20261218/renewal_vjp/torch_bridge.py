"""CPU/FP64 Torch bridge for the budgeted first-order renewal VJP."""

import numpy as np
import torch
from torch.autograd.function import once_differentiable

from .manual import RenewalProfile, evaluate


class _RenewalFunction(torch.autograd.Function):
    @staticmethod
    def forward(ctx, boundary, initial_margin, reset_margin, drift, sigma, profile):
        ctx.save_for_backward(boundary, initial_margin, reset_margin, drift, sigma)
        tape = evaluate(
            profile,
            boundary.detach().numpy(),
            initial_margin.item(),
            reset_margin.item(),
            drift.item(),
            sigma.item(),
        )
        ctx.tape = tape
        return torch.from_numpy(np.array(tape.intensity, copy=True))

    @staticmethod
    @once_differentiable
    def backward(ctx, upstream):
        # Access checks Torch version counters before using the NumPy snapshot.
        boundary, initial_margin, reset_margin, drift, sigma = ctx.saved_tensors
        result = ctx.tape.vjp(upstream.detach().numpy())
        gradients = result["gradients"]
        values = [
            gradients[name]
            for name in ["boundary", "initial_margin", "reset_margin", "drift", "sigma"]
        ]
        tensors = (boundary, initial_margin, reset_margin, drift, sigma)
        return (
            *[
                torch.as_tensor(value, dtype=tensor.dtype, device=tensor.device)
                for value, tensor in zip(values, tensors)
            ],
            None,
        )


class RenewalIntensity(torch.nn.Module):
    """One path, fixed profile; train knots, x0, xr, mu and sigma.

    Input distances are margins, so translating every boundary knot leaves
    outputs unchanged. Only first derivatives are supplied. This CPU bridge
    does not claim CUDA, higher-order, trainable-delay or compiled performance.
    Persist the constructor profile alongside a model checkpoint.
    """

    def __init__(self, profile: RenewalProfile):
        super().__init__()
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
                "a CPU/FP64 boundary vector with one value per knot is required"
            )
        scalars = []
        for value in (initial_margin, reset_margin, drift, sigma):
            if isinstance(value, torch.Tensor):
                if (
                    value.dtype != torch.float64
                    or value.device.type != "cpu"
                    or value.ndim != 0
                ):
                    raise ValueError(
                        "trainable physical scalars must be CPU/FP64 scalar tensors"
                    )
                scalars.append(value)
            else:
                converted = torch.tensor(value, dtype=torch.float64)
                if converted.ndim != 0:
                    raise ValueError("physical inputs must be scalars")
                scalars.append(converted)
        return _RenewalFunction.apply(boundary, *scalars, self.profile)

    def mean_count(self, boundary, initial_margin, reset_margin, drift, sigma):
        intensity = self(boundary, initial_margin, reset_margin, drift, sigma)
        weights = torch.full_like(intensity, self.profile.dt)
        weights[0] *= 0.5
        weights[-1] *= 0.5
        return (weights * intensity).sum()
