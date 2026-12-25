"""CPU float64, first-order Torch bridge returning intensity and corrected count."""

import numpy as np
import torch
from torch.autograd.function import once_differentiable

from .manual import RenewalProfile, evaluate


class _CuspFunction(torch.autograd.Function):
    @staticmethod
    def forward(ctx, boundary, initial_margin, reset_margin, drift, sigma, profile):
        ctx.save_for_backward(boundary, initial_margin, reset_margin, drift, sigma)
        ctx.set_materialize_grads(False)
        ctx.tape = evaluate(
            profile,
            boundary.detach().numpy(),
            initial_margin.item(),
            reset_margin.item(),
            drift.item(),
            sigma.item(),
        )
        return (
            torch.from_numpy(np.array(ctx.tape.intensity, copy=True)),
            torch.tensor(ctx.tape.mean_count, dtype=torch.float64),
        )

    @staticmethod
    @once_differentiable
    def backward(ctx, intensity_upstream, count_upstream):
        # Reading saved tensors checks versions before consulting the NumPy tape.
        tensors = ctx.saved_tensors
        result = ctx.tape.vjp(
            None if intensity_upstream is None else intensity_upstream.detach().numpy(),
            0.0 if count_upstream is None else count_upstream.item(),
        )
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


class CuspRenewal(torch.nn.Module):
    """One path, fixed profile. Return (intensity_vector, corrected_mean_count).

    Knots, relative x0/xr, drift and sigma support first derivatives only.
    Profile configuration must accompany checkpoints. No GPU or second-order API.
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
                "a CPU/FP64 boundary vector matching the fixed times is required"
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
        return _CuspFunction.apply(boundary, *scalars, self.profile)

    def mean_count(self, boundary, initial_margin, reset_margin, drift, sigma):
        return self(boundary, initial_margin, reset_margin, drift, sigma)[1]
