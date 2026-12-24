"""Fit a new ten-class boundary model from additive summaries on CPU."""

import math
import torch
from torch import nn
from boundary_decoder import Baseline
from delta_flow import CenteredFlow
from moment_editor import Moments, apply_proxy, fit_moments, chart


class IncrementalBoundary(nn.Module):
    """One layer with a centered boundary link and a trainable ten-class readout."""

    def __init__(self, d, width):
        super().__init__()
        self.layer = nn.Linear(d, width, dtype=torch.float32)
        self.head = nn.Linear(width * 8, 10, dtype=torch.float32)
        self.node = CenteredFlow()

    def encode(self, x):
        if x.ndim != 3 or not x.numel() or x.shape[1:] != (8, self.layer.in_features):
            raise ValueError("expected one full eight-frame window per example")
        return self.node(self.layer(x)).flatten(1)

    def forward(self, x):
        return self.head(self.encode(x))

    @classmethod
    @torch.no_grad()
    def from_moments(cls, record: Moments, *, width=None, seed=11, gain=0.02):
        """Fit a fresh CPU candidate. Inputs must use the same units as the stored record."""
        G, H = record
        if any(t.dtype != torch.double or t.device.type != "cpu" for t in (G, H)):
            raise TypeError("use double-precision moments on CPU")
        if G.ndim != 2 or G.shape[0] != G.shape[1] or H.shape != (len(G), 10) or (len(G) - 1) % 8:
            raise ValueError("expected Gram and ten cross-products with a final intercept")
        if (
            not torch.isfinite(G).all()
            or not torch.isfinite(H).all()
            or not math.isfinite(gain)
            or gain <= 0
        ):
            raise ValueError("invalid input moments or gain")
        if (
            record.n <= 0
            or float(G[-1, -1]) != record.n
            or (H[-1] < 0).any()
            or not torch.allclose(G, G.T)
        ):
            raise ValueError("inconsistent input statistics")
        if not torch.allclose(G[:, -1], H.sum(-1), rtol=2e-6, atol=1e-8):
            raise ValueError("inconsistent one-hot cross-products")
        d = (len(G) - 1) // 8
        width = min(d, 34) if width is None else width
        p = fit_moments(record, seed, width)
        _, J = chart(Baseline(torch.double))
        # Changing the centered network to a conventional absolute-message model
        # requires restoring its nonzero reference when folding the head intercept.
        with torch.random.fork_rng(devices=[]):
            net = cls(d, width).eval()
        apply_proxy(net, p, (J.new_zeros(8), J), gain)
        if not all(t.isfinite().all() for t in net.parameters()):
            raise ArithmeticError("nonfinite FP32 write")
        return net
