"""CPU/F64 controlled approximation of a fixed conditional entropic CE.

The reward, bounds and risk parameter define a population objective. The
returned forward value is a polynomial U-statistic. Its first-order backward
estimates that polynomial population gradient through payoff and joint law.
Use independent complete replicas within each conditional branch. Bounds,
eta and degree are fixed independently of the replicas and model parameters.
"""
import math

import torch

if __package__:
    from .torch_polynomial import polynomial_law_value
else:
    from torch_polynomial import polynomial_law_value


def ce_profile(eta, bounds, degree):
    """Return floating constants, not a floating-point error guarantee."""
    if type(eta) not in (int, float) or not math.isfinite(eta) or eta < 0:
        raise ValueError("eta must be a fixed finite nonnegative Python scalar")
    if type(degree) is not int or degree < 1:
        raise ValueError("degree must be a positive fixed integer")
    if not isinstance(bounds, (tuple, list)) or len(bounds) != 2:
        raise TypeError("bounds must be two fixed Python scalars")
    if any(type(v) not in (int, float) or not math.isfinite(v) for v in bounds):
        raise ValueError("bounds must be finite fixed scalars")
    lower, upper = map(float, bounds)
    if lower > upper:
        raise ValueError("reward lower bound exceeds upper bound")
    eta = float(eta)
    if eta == 0:
        return dict(eta=eta, bounds=(lower, upper), midpoint=0., radius=0.,
                    log_cosh=0., coefficients=(0., 1.), effective_degree=1)
    midpoint, half_width = lower / 2 + upper / 2, upper / 2 - lower / 2
    t = eta * half_width
    if not math.isfinite(t):
        raise ArithmeticError("risk times reward range exceeds F64")
    radius = math.tanh(t)
    if radius >= 1:
        raise ArithmeticError("CE expansion radius rounded to one")
    log_cosh = math.log1p(2 * math.sinh(t / 2) ** 2)
    inverse_eta = 1. / eta
    coefficients = (midpoint - log_cosh / eta,) + tuple(
        (-1. if k % 2 else 1.) * inverse_eta / k for k in range(1, degree + 1)
    )
    if not all(math.isfinite(v) for v in (midpoint, log_cosh, *coefficients)):
        raise ArithmeticError("CE polynomial constants exceed F64")
    return dict(eta=eta, bounds=(lower, upper), midpoint=midpoint, radius=radius,
                log_cosh=log_cosh, coefficients=coefficients,
                effective_degree=degree)


def controlled_ce_law_value(reward, log_density, eta, bounds, degree=4, *, sample_dim=0):
    """First-order conditional CE approximation; eta=0 gives the mean.

Only sample_dim is reduced. Shared latent noise has one joint log density;
four modality heads are not four independent law replicas. For reset samples,
detach count/gap and retain the payoff reconstruction V=barrier-gap.

The score baseline is the fixed scalar zero in the transformed coordinates.
The observed reward-domain check cannot prove a uniform population bound.
No clipping, eta learning, coefficient learning, Hessian, GPU, or data-driven
degree selection is performed. Higher-order gradients are rejected by the
underlying explicitly first-order primitive.
"""
    profile = ce_profile(eta, bounds, degree)
    if (not isinstance(reward, torch.Tensor) or reward.device.type != "cpu"
            or reward.dtype != torch.float64):
        raise TypeError("reward must be a CPU float64 tensor")
    if (reward.numel() == 0 or reward.ndim == 0 or type(sample_dim) is not int
            or not -reward.ndim <= sample_dim < reward.ndim):
        raise ValueError("nonempty reward and a valid sample axis required")
    if not bool(torch.isfinite(reward).all()):
        raise ValueError("reward must be finite")
    lower, upper = profile["bounds"]
    if bool(((reward < lower) | (reward > upper)).any()):
        raise ValueError("observed reward violates the fixed population domain")
    if reward.shape[sample_dim] < profile["effective_degree"]:
        raise ValueError("independent replica count must be at least the degree")
    if profile["eta"] == 0:
        transformed = reward
    else:
        offset = reward - profile["midpoint"]
        scaled = -profile["eta"] * offset
        lost = (offset != 0) & (scaled.abs() < torch.finfo(torch.float64).tiny)
        if bool(lost.any()) or not bool(torch.isfinite(scaled).all()):
            raise ArithmeticError("nonzero CE offset lost normal F64 precision")
        transformed = torch.expm1(scaled - profile["log_cosh"])
        if not bool(torch.isfinite(transformed).all()):
            raise ArithmeticError("CE transform exceeds F64")
    return polynomial_law_value(
        transformed, log_density, profile["coefficients"], 0., sample_dim=sample_dim
    )
