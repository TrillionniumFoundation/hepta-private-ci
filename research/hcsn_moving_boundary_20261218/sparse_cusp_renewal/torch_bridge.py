"""Single-path CPU/FP64 bridge for coupled sparse-cusp J and count outputs."""

import numpy as np
import torch
from torch.autograd.function import once_differentiable

from .forward import SparseCuspProfile, evaluate
from .manual import vjp


class _SparseCuspFunction(torch.autograd.Function):
    @staticmethod
    def forward(ctx, theta, initial_margin, reset_margin, drift, sigma, profile):
        ctx.save_for_backward(theta, initial_margin, reset_margin, drift, sigma)
        ctx.tape = evaluate(
            profile,
            theta.detach().numpy(),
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
        tensors = ctx.saved_tensors
        result = vjp(
            ctx.tape,
            None if intensity_upstream is None else intensity_upstream.detach().numpy(),
            0.0 if count_upstream is None else float(count_upstream.detach()),
        )
        names = ("theta", "initial_margin", "reset_margin", "drift", "sigma")
        return (
            *[
                torch.as_tensor(
                    result["gradients"][name], dtype=t.dtype, device=t.device
                )
                for name, t in zip(names, tensors)
            ],
            None,
        )


class SparseCuspRenewal(torch.nn.Module):
    """Fixed macro structure with first derivatives of J and corrected count.

    Both outputs share one custom backward. Count weights depend on beta, so
    a fixed-weight reduction of J would lose part of the parameter chain.
    Margins are relative coordinates independent of theta. Time, delay,
    macro locations, spatial grid and terminal density are not trainable.
    """

    def __init__(self, profile: SparseCuspProfile):
        super().__init__()
        if not isinstance(profile, SparseCuspProfile):
            raise TypeError("a SparseCuspProfile is required")
        self.profile = profile

    def forward(self, theta, initial_margin, reset_margin, drift, sigma):
        if (
            not isinstance(theta, torch.Tensor)
            or theta.dtype != torch.float64
            or theta.device.type != "cpu"
            or theta.ndim != 1
            or theta.numel() != len(self.profile.macro_indices)
        ):
            raise ValueError(
                "a CPU/FP64 theta vector matching fixed macro indices is required"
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
        return _SparseCuspFunction.apply(theta, *scalars, self.profile)

    def mean_count(self, theta, initial_margin, reset_margin, drift, sigma):
        return self(theta, initial_margin, reset_margin, drift, sigma)[1]
