"""Causal residual corrections for the fixed eight-frame spline population."""

import torch
from torch import nn

from hepta_flow import BoundaryFlow
from moment_editor import chart


class Baseline(nn.Module):
    def __init__(self, dtype):
        super().__init__()
        self.node = BoundaryFlow(dtype=dtype)

    def forward(self, x):
        return self.node(x).message


class LocalDecoder(nn.Module):
    """Only the calibrated population's message enters. Accuracy is local to rest."""

    def __init__(self, *, dtype=torch.double):
        super().__init__()
        self.operator = Baseline(dtype)
        _, J = chart(Baseline(torch.double))
        self.register_buffer("J", J.to(dtype))
        # Center in receiving precision. This cancels deterministic zero-input bias.
        self.register_buffer("base", self.operator(torch.zeros(1, 8, 1, dtype=dtype)))

    def forward(self, message, steps=1):
        if message.ndim != 3 or message.shape[1] != 8 or not message.numel():
            raise ValueError("expected [batch, 8, units] at baseline")
        if message.device != self.J.device or message.dtype != self.J.dtype:
            raise ValueError("dtype and device must match decoder")
        if type(steps) is not int or steps < 0:
            raise ValueError("nonnegative integer correction count required")

        def solve(b):
            return torch.linalg.solve_triangular(self.J, b, upper=False)

        trial = solve(message - self.base)
        for _ in range(steps):
            trial = trial + solve(message - self.operator(trial))
        return trial
