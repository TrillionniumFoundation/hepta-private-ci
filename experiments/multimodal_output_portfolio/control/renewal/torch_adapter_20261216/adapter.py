"""CPU/F64 first-order bridge to the unchanged frozen reset-gap law.

Sampling returns detached (N,U); reconstruct V=barrier-U in the payoff.
The CE backward estimates a population law gradient, not the derivative of
its finite-sample numeric forward value. eta and the independent baseline
are constants. This module supplies no GPU, Hessian, or scientific result.
"""
import hashlib
import importlib.util
import math
from pathlib import Path

import numpy as np
import torch
from torch.autograd.function import once_differentiable

REFERENCE_BLOB = "1025ab7e0a86d3debfec16744fbcaca5a9070d0f"
_REFERENCE_PATH = Path(__file__).resolve().parent.parent / "reset_gap_law.py"
_raw = _REFERENCE_PATH.read_bytes()
_blob = hashlib.sha1(b"blob " + str(len(_raw)).encode() + b"\0" + _raw).hexdigest()
if _blob != REFERENCE_BLOB:
    raise RuntimeError("reset_gap_law.py does not match the reviewed Git blob")
_spec = importlib.util.spec_from_file_location("_frozen_reset_gap_reference", _REFERENCE_PATH)
reference = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(reference)


def _f64(x, name):
    if not isinstance(x, torch.Tensor) or x.device.type != "cpu" or x.dtype != torch.float64:
        raise TypeError(name + " must be a CPU float64 tensor")
    if not bool(torch.isfinite(x).all()):
        raise ValueError(name + " must be finite")
    return x


def _array(x):
    return x.detach().numpy()


def _tensor(x):
    return torch.from_numpy(np.array(x, copy=True))


def _first_order(fn):
    once = once_differentiable(fn)

    def backward(ctx, grad_output):
        if torch.is_grad_enabled():
            raise RuntimeError("first-order VJP rejects create_graph=True")
        return once(ctx, grad_output)

    return backward


class _FixedGapLogDensity(torch.autograd.Function):
    @staticmethod
    def forward(ctx, count, gap, *physical):
        if (not isinstance(count, torch.Tensor) or count.device.type != "cpu"
                or count.dtype not in (torch.int32, torch.int64)):
            raise TypeError("count must be a CPU int32/int64 tensor")
        _f64(gap, "gap")
        if gap.requires_grad:
            raise ValueError("gap is a fixed sample coordinate; it must be detached")
        for name, x in zip(reference.PARAMETERS, physical):
            _f64(x, name)
        result = reference.gap_log_density_score(
            _array(count), _array(gap), *map(_array, physical))
        ctx.shapes = tuple(x.shape for x in physical)
        ctx.save_for_backward(_tensor(result["score"]))
        return _tensor(result["log_density"])

    @staticmethod
    @_first_order
    def backward(ctx, grad_output):
        (score,) = ctx.saved_tensors
        grads = tuple((grad_output * score[..., j]).sum_to_size(shape)
                      for j, shape in enumerate(ctx.shapes))
        for grad in grads:
            if not bool(torch.isfinite(grad).all()):
                raise ArithmeticError("log-density VJP outside F64 range")
        return (None, None) + grads


def fixed_gap_log_density(count, gap, voltage, drift, sigma, barrier, time):
    """Log p(N,U); VJP holds count and gap fixed, including broadcast sums."""
    return _FixedGapLogDensity.apply(count, gap, voltage, drift, sigma, barrier, time)


def sample_fixed_gap_from_base(normal, exponential, voltage, drift, sigma, barrier, time):
    """Deterministic supplied-base bridge; creates no RNG and no sample gradient.

    For actual IID sampling the caller supplies independent N(0,1), Exp(1)
    bases. Reconstruct V=barrier-U; never differentiate a sampled floor.
    """
    for name, x in (("normal", normal), ("exponential", exponential)):
        _f64(x, name)
        if x.requires_grad:
            raise ValueError("base noise must be detached")
    physical = (voltage, drift, sigma, barrier, time)
    for name, x in zip(reference.PARAMETERS, physical):
        _f64(x, name)
    result = reference.sample_from_base(
        _array(normal), _array(exponential), *map(_array, physical))
    return {"count": _tensor(result["count"]), "gap": _tensor(result["gap"])}


class _EntropicLawValue(torch.autograd.Function):
    @staticmethod
    def forward(ctx, reward, log_density, eta, baseline, dim):
        n = reward.shape[dim]
        if eta == 0:
            h = torch.ones_like(reward)
            k = reward - baseline
            value = reward.mean(dim)
        else:
            offset = reward - baseline
            centered = -eta * offset
            underflow = (offset != 0) & (centered.abs() < torch.finfo(torch.float64).tiny)
            if bool(underflow.any()):
                raise ArithmeticError("nonzero entropic offset lost normal F64 precision")
            if not bool(torch.isfinite(centered).all()) or bool((centered > 700).any()):
                raise ArithmeticError("centered entropic weights outside F64 range")
            em1, h = torch.expm1(centered), torch.exp(centered)
            k = -em1 / eta
            partition = h.mean(dim)
            if not bool(torch.isfinite(partition).all()) or bool((partition <= 0).any()):
                raise ArithmeticError("zero or nonfinite empirical partition function")
            centered_mean = em1.mean(dim)
            log_partition = torch.where(
                centered_mean.abs() <= .25, torch.log1p(centered_mean), torch.log(partition))
            value = baseline - log_partition / eta
        average_weight = h.mean(dim, keepdim=True)
        payoff_vjp, law_vjp = (h / average_weight) / n, (k / average_weight) / n
        for x in (value, payoff_vjp, law_vjp):
            if not bool(torch.isfinite(x).all()):
                raise ArithmeticError("entropic value/VJP outside F64 range")
        ctx.dim = dim
        ctx.save_for_backward(payoff_vjp, law_vjp)
        return value

    @staticmethod
    @_first_order
    def backward(ctx, grad_output):
        payoff_vjp, law_vjp = ctx.saved_tensors
        multiplier = grad_output.unsqueeze(ctx.dim)
        grads = multiplier * payoff_vjp, multiplier * law_vjp
        if not all(bool(torch.isfinite(x).all()) for x in grads):
            raise ArithmeticError("entropic VJP outside F64 range")
        return grads + (None, None, None)


def entropic_law_value(reward, log_density, eta, *, baseline=0., sample_dim=0):
    """CE numeric value and first-order fixed-sample payoff + law-score VJP.

    reward and log_density have equal shape; reduce only sample_dim.
    The baseline must be fixed independently of these draws. The backward
    ratio is consistent under the reference law's regularity conditions;
    for eta>0 it is not finite-sample unbiased. It does not differentiate eta.
    Do not gradcheck this value as an ordinary fixed-data objective: check
    the density VJP and compare its law-gradient estimate to the reference.
    """
    _f64(reward, "reward")
    _f64(log_density, "log_density")
    if reward.shape != log_density.shape:
        raise ValueError("reward and log_density must have equal shapes")
    if (reward.ndim == 0 or type(sample_dim) is not int
            or not -reward.ndim <= sample_dim < reward.ndim):
        raise ValueError("valid sample_dim and non-scalar reward required")
    dim = sample_dim % reward.ndim
    if reward.shape[dim] < 2:
        raise ValueError("at least two samples required")
    if type(eta) not in (int, float) or type(baseline) not in (int, float):
        raise TypeError("eta and baseline must be fixed Python scalar constants")
    eta, baseline = float(eta), float(baseline)
    if not math.isfinite(eta) or eta < 0 or not math.isfinite(baseline):
        raise ValueError("finite eta>=0 and baseline required")
    return _EntropicLawValue.apply(reward, log_density, eta, baseline, dim)
