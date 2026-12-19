"""First-order CPU/F64 expected exponential utility of complete trajectories.

For fixed center c and eta>0, J=E[-expm1(-eta*(R-c))/eta] has the same
population maximizers as CE_eta(R) for one declared root law. This is not a CE
numeric value or a general replacement for an average of conditional prompt CEs.
One complete trajectory suffices for an unbiased mathematical gradient estimate.
Floating-point error, finite-sample optimization and policy gaps remain separate.
"""

import math

import torch
from torch.autograd.function import once_differentiable

from ..polynomial_cotangent.torch_polynomial import polynomial_law_value


def _f64(value, name):
    if (not isinstance(value, torch.Tensor) or value.device.type != "cpu"
            or value.dtype != torch.float64 or value.layout != torch.strided):
        raise TypeError(name + " must be a strided CPU float64 tensor")
    if not bool(torch.isfinite(value).all()):
        raise ValueError(name + " must be finite")


class _PartitionPayoff(torch.autograd.Function):
    @staticmethod
    def forward(ctx, reward, eta, center):
        offset = reward - center
        if not bool(torch.isfinite(offset).all()):
            raise ArithmeticError("centered payoff outside F64 range")
        if eta == 0:
            value, weight = offset, torch.ones_like(reward)
        else:
            scaled = -eta * offset
            tiny = torch.finfo(torch.float64).tiny
            if bool(((offset != 0) & (scaled.abs() < tiny)).any()):
                raise ArithmeticError("nonzero scaled payoff lost normal F64 precision")
            if not bool(torch.isfinite(scaled).all()) or bool((scaled.abs() > 700).any()):
                raise ArithmeticError("exponential argument outside declared F64 domain")
            value = -torch.expm1(scaled) / eta
            # Compute the analytic derivative independently of rounded expm1+1.
            weight = torch.exp(scaled)
        if not bool(torch.isfinite(value).all()) or not bool(torch.isfinite(weight).all()):
            raise ArithmeticError("partition payoff or derivative outside F64 range")
        ctx.save_for_backward(weight)
        return value

    @staticmethod
    @once_differentiable
    def backward(ctx, upstream):
        (weight,) = ctx.saved_tensors
        gradient = upstream * weight
        if not bool(torch.isfinite(gradient).all()):
            raise ArithmeticError("partition payoff VJP outside F64 range")
        return gradient, None, None


def entropic_partition_utility(reward, joint_log_density, eta, *, bounds, center=None, sample_dim=0):
    """Return a sample mean of transformed utility with one joint-law score.

    Maximize this utility. In exact arithmetic its gradient expectation is
    E[h*partial_R - (h-1)*score/eta], h=exp(-eta*(R-c)); eta=0 uses E[R-c].
    The score is at fixed common trajectory coordinates. Detach all sampled
    count/gap histories, retain physical payoff paths, and sum each conditional
    law once. Random actions/encoders/decoders need their own score terms.

    Bounds, eta, center and the root-law interpretation are fixed independently
    of the current draws. A prompt-dependent center can change a joint-root
    training objective. This interface does not average conditional CE targets.
    It accepts one or more complete replicas along sample_dim. First order only;
    no ratio, nested sampling, RNG, learned eta or GPU is introduced here.
    Finite-range guards are not a uniform error bound for cancellation/tiny eta.
    """
    _f64(reward, "reward")
    _f64(joint_log_density, "joint_log_density")
    if type(eta) not in (int, float) or not math.isfinite(eta) or eta < 0:
        raise ValueError("eta must be a fixed finite nonnegative Python scalar")
    if (not isinstance(bounds, (tuple, list)) or len(bounds) != 2
            or any(type(x) not in (int, float) or not math.isfinite(x) for x in bounds)):
        raise ValueError("bounds must be two fixed finite Python scalars")
    lower, upper = map(float, bounds)
    if lower >= upper:
        raise ValueError("bounds must have positive width")
    if bool(((reward < lower) | (reward > upper)).any()):
        raise ValueError("reward outside predeclared bounds")
    if center is None:
        center = 0.5 * lower + 0.5 * upper
    if type(center) not in (int, float) or not math.isfinite(center):
        raise ValueError("center must be a fixed finite Python scalar")
    transformed = _PartitionPayoff.apply(reward, float(eta), float(center))
    return polynomial_law_value(
        transformed, joint_log_density, [0.0, 1.0], 0.0, sample_dim=sample_dim
    )
