"""Forward-only Brownian-bridge interval samples, without transport computation.

The diagnostic global hit probability may round to zero or one in float64;
that is recorded and does not trigger a training-transport guard. It is never
used instead of the actual conditional bridge draw. No scores/gradients are
manufactured by this deployed path. Finite sampled states remain mandatory.
"""

from dataclasses import dataclass

import torch

from .hepta_core import first_passage_terms


@dataclass(frozen=True)
class ForwardSample:
    voltage: torch.Tensor
    hit: torch.Tensor
    unreset_endpoint_audit_only: torch.Tensor
    conditional_bridge_probability: torch.Tensor
    hit_probability: torch.Tensor
    diagnostic_probability_saturated: torch.Tensor


def sample_interval_forward(x, b, mu, sigma, dt, reset, *, gaussian, uniform):
    if torch.is_grad_enabled():
        raise ValueError("The forward-only sampler requires an explicit no_grad execution context")
    values = (x, b, mu, sigma, dt, reset, gaussian, uniform)
    if any(not isinstance(v, torch.Tensor) or v.dtype != torch.float64 or v.device.type != "cpu"
           or not bool(torch.isfinite(v).all()) for v in values):
        raise ValueError("Finite CPU float64 input tensors are required")
    if gaussian.requires_grad or uniform.requires_grad:
        raise ValueError("Owned innovations cannot carry gradients")
    x, b, mu, sigma, dt, reset, gaussian, uniform = torch.broadcast_tensors(*values)
    if not x.numel() or bool(((x >= b) | (sigma <= 0) | (dt <= 0) | (uniform < 0) | (uniform >= 1)).any()):
        raise ValueError("Strict interior kernel and U in [0,1) required")
    d, scale, mean = b - x, sigma * dt.sqrt(), x + mu * dt
    if not bool(torch.isfinite(scale.square()).all()) or bool((scale.square() <= 0).any()):
        raise FloatingPointError("Finite positive representable interval variance is required")
    endpoint = mean + scale * gaussian
    bridge = torch.exp(-2 * d * (b - endpoint).clamp_min(0) / scale.square())
    if not bool(torch.isfinite(endpoint).all()) or not bool(torch.isfinite(bridge).all()):
        raise FloatingPointError("Nonfinite forward endpoint or bridge probability")
    hit = uniform < bridge
    voltage = torch.where(hit, reset, endpoint)
    probability = first_passage_terms(d, mu, sigma, dt)["cdf"]
    if not bool(torch.isfinite(probability).all()):
        raise FloatingPointError("Nonfinite diagnostic first-passage probability")
    saturated = (probability <= 0) | (probability >= 1)
    return ForwardSample(voltage, hit, endpoint, bridge, probability, saturated)
