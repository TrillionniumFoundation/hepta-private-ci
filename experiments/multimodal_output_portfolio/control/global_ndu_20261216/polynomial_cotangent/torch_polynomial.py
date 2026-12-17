"""First-order CPU/F64 Torch bridge for psi(E R) within a conditional branch.

Forward is a polynomial U-statistic. Reward VJP is its ordinary cotangent w.
Law VJP is w*(R-baseline); this estimates a population law derivative.
An arbitrary sample-dependent outer cotangent need not preserve unbiasedness.
"""
import math
import numpy as np
import torch
from torch.autograd.function import once_differentiable

if __package__:
    from .polynomial_cotangent import polynomial_mean_cotangents, _real_finite
else:
    from polynomial_cotangent import polynomial_mean_cotangents, _real_finite


def _f64(value, name):
    if (not isinstance(value, torch.Tensor) or value.device.type != "cpu"
            or value.dtype != torch.float64):
        raise TypeError(name + " must be a CPU float64 tensor")
    if not bool(torch.isfinite(value).all()):
        raise ValueError(name + " must be finite")


def _first_order(fn):
    once = once_differentiable(fn)

    def backward(ctx, upstream):
        if torch.is_grad_enabled():
            raise RuntimeError("first-order VJP rejects create_graph=True")
        return once(ctx, upstream)

    return backward


class _PolynomialLawValue(torch.autograd.Function):
    @staticmethod
    def forward(ctx, reward, log_density, coefficients, baseline, dim):
        raw = reward.detach().numpy()
        moved = np.moveaxis(raw, dim, -1)
        samples, batch_shape = moved.shape[-1], moved.shape[:-1]
        rows = moved.reshape(-1, samples)
        values = np.empty(len(rows), dtype=np.float64)
        weights = np.empty_like(rows)
        for i, row in enumerate(rows):
            result = polynomial_mean_cotangents(row, coefficients)
            values[i], weights[i] = result["value"], result["weights"]
        weights = np.moveaxis(weights.reshape(moved.shape), -1, dim)
        try:
            with np.errstate(over="raise", invalid="raise", under="raise"):
                law_weights = weights*(raw-baseline)
        except FloatingPointError as error:
            raise ArithmeticError("polynomial law VJP outside float64 range") from error
        if not np.isfinite(law_weights).all():
            raise ArithmeticError("nonfinite polynomial law VJP")
        ctx.dim = dim
        ctx.save_for_backward(torch.from_numpy(np.array(weights, copy=True)),
                              torch.from_numpy(np.array(law_weights, copy=True)))
        return torch.from_numpy(values.reshape(batch_shape).copy())

    @staticmethod
    @_first_order
    def backward(ctx, upstream):
        reward_weights, law_weights = ctx.saved_tensors
        multiplier = upstream.unsqueeze(ctx.dim)
        gradients = multiplier*reward_weights, multiplier*law_weights
        if not all(bool(torch.isfinite(x).all()) for x in gradients):
            raise ArithmeticError("polynomial upstream VJP outside float64 range")
        return gradients + (None, None, None)


def polynomial_law_value(reward, log_density, fixed_coefficients, fixed_baseline=0., *, sample_dim=0):
    """Evaluate each conditional branch separately along sample_dim.

    Samples must be independent complete joint-law replicas given the branch.
    Shared latent noise contributes one joint log density, not one per head.
    log_density must give the score at the same fixed observation coordinates
    used by reward partials, not the total log-probability derivative through
    a reparameterized sample. For reset law, detach count/gap but retain V=b-U.
    Coefficients and baseline are fixed independently of these draws.
    The baseline affects only the score control variate, not the forward value.
    No eta ratio, Hessian, forward AD, GPU, or parameterwise [M,P] matrix is used.
    """
    _f64(reward, "reward")
    _f64(log_density, "log_density")
    if reward.shape != log_density.shape:
        raise ValueError("reward and log_density must have equal shapes")
    if (reward.ndim == 0 or reward.numel() == 0 or type(sample_dim) is not int
            or not -reward.ndim <= sample_dim < reward.ndim):
        raise ValueError("nonempty reward and valid sample_dim required")
    if isinstance(fixed_coefficients, torch.Tensor):
        _f64(fixed_coefficients, "fixed_coefficients")
        if fixed_coefficients.requires_grad:
            raise ValueError("coefficient gradients require a separate declared interface")
        fixed_coefficients = fixed_coefficients.detach().numpy()
    coefficients = _real_finite(fixed_coefficients, "fixed_coefficients").copy()
    if coefficients.ndim != 1 or not coefficients.size:
        raise ValueError("fixed_coefficients must have shape [d+1]")
    if type(fixed_baseline) not in (float, int):
        raise TypeError("baseline must be a fixed Python scalar constant")
    baseline = float(fixed_baseline)
    if not math.isfinite(baseline):
        raise ValueError("baseline must be finite")
    dim = sample_dim % reward.ndim
    return _PolynomialLawValue.apply(reward, log_density, coefficients, baseline, dim)
