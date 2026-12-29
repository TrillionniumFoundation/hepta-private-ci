"""Equal-context global entropic objective, retaining the complete autograd graph."""
from dataclasses import dataclass
import math
import torch


@dataclass(frozen=True)
class PooledObjective:
    pooled_ce: torch.Tensor
    loss: torch.Tensor
    mean_conditional_ce: torch.Tensor
    conditional_ce: torch.Tensor
    weights: torch.Tensor
    pooled_log_moment: torch.Tensor


def aggregate(log_moments, *, eta=4.0):
    """Aggregate a nonempty tuple of CPU float64 scalar log moments.

    The context prior is fixed uniform. Each input must already include every
    supported action/innovation probability and its paired terminal reward.
    Existing policy, payoff, state, and feedback paths remain differentiable.
    No extra score term is appended outside those complete log moments.
    """
    if (not isinstance(log_moments, tuple) or not log_moments
            or isinstance(eta, bool) or not isinstance(eta, (int, float))
            or not math.isfinite(eta) or eta <= 0):
        raise ValueError("nonempty tuple and fixed positive finite scalar eta required")
    for item in log_moments:
        if (not isinstance(item, torch.Tensor) or item.device.type != "cpu"
                or item.dtype != torch.float64 or item.ndim != 0):
            raise TypeError("every log moment must be a CPU float64 scalar tensor")
        if not bool(torch.isfinite(item)):
            raise ValueError("finite context log moments required")
    values = torch.stack(log_moments)
    pooled_log_moment = torch.logsumexp(values, dim=0)-math.log(len(log_moments))
    conditional_ce = -values/eta
    pooled_ce = -pooled_log_moment/eta
    mean_conditional_ce = conditional_ce.mean()
    weights = torch.softmax(values, dim=0)
    outputs = (pooled_ce, mean_conditional_ce, conditional_ce, weights, pooled_log_moment)
    if any(not bool(torch.isfinite(item).all()) for item in outputs):
        raise FloatingPointError("unrepresentable pooled objective result")
    if bool((weights <= 0).any()):
        raise FloatingPointError("a positive context prior lost all represented risk weight")
    return PooledObjective(pooled_ce, -pooled_ce, mean_conditional_ce,
                           conditional_ce, weights, pooled_log_moment)
