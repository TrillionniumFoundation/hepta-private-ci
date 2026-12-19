"""CPU/F64 first-order Torch bridge for the frozen initial-gap reference.

Parameters are (initial_gap, drift, sigma, barrier, time), never rounded voltage.
Samples (N,U) are detached; reconstruct payoff voltage as barrier-U in Torch.
No RNG, CE implementation, GPU support, or higher-order derivative is supplied.
"""
import hashlib
import importlib.util
from pathlib import Path

import numpy as np
import torch
from torch.autograd.function import once_differentiable

REFERENCE_BLOB = "607ec103d97a4abb6fa4805a658b5abbfb5fc996"
_REFERENCE_PATH = Path(__file__).resolve().with_name("initial_gap_kernel.py")
_raw = _REFERENCE_PATH.read_bytes()
_blob = hashlib.sha1(b"blob " + str(len(_raw)).encode() + b"\0" + _raw).hexdigest()
if _blob != REFERENCE_BLOB:
    raise RuntimeError("initial_gap_kernel.py does not match the reviewed Git blob")
_spec = importlib.util.spec_from_file_location("_frozen_initial_gap_reference", _REFERENCE_PATH)
reference = importlib.util.module_from_spec(_spec)
exec(compile(_raw, str(_REFERENCE_PATH), "exec"), reference.__dict__)


def _f64(value, name):
    if (not isinstance(value, torch.Tensor) or value.device.type != "cpu"
            or value.dtype != torch.float64 or value.layout != torch.strided):
        raise TypeError(name + " must be a strided CPU float64 tensor")
    if not bool(torch.isfinite(value).all()):
        raise ValueError(name + " must be finite")
    return value


def _array(value):
    return value.detach().numpy()


def _tensor(value):
    return torch.from_numpy(np.array(value, copy=True))


def _first_order(function):
    once = once_differentiable(function)
    def backward(ctx, grad_output):
        if torch.is_grad_enabled():
            raise RuntimeError("first-order VJP rejects create_graph=True")
        return once(ctx, grad_output)
    return backward


class _InitialGapLogDensity(torch.autograd.Function):
    @staticmethod
    def forward(ctx, count, gap, *physical):
        if (not isinstance(count, torch.Tensor) or count.device.type != "cpu"
                or count.dtype not in (torch.int32, torch.int64)
                or count.layout != torch.strided):
            raise TypeError("count must be a strided CPU int32/int64 tensor")
        _f64(gap, "gap")
        if gap.requires_grad:
            raise ValueError("gap is a fixed sample coordinate; it must be detached")
        for name, value in zip(reference.PARAMETERS, physical):
            _f64(value, name)
        result = reference.initial_gap_log_density_score(
            _array(count), _array(gap), *map(_array, physical))
        ctx.shapes = tuple(value.shape for value in physical)
        ctx.save_for_backward(_tensor(result["score"]))
        return _tensor(result["log_density"])

    @staticmethod
    @_first_order
    def backward(ctx, grad_output):
        (score,) = ctx.saved_tensors
        gradients = tuple((grad_output * score[..., j]).sum_to_size(shape)
                          for j, shape in enumerate(ctx.shapes))
        if not all(bool(torch.isfinite(value).all()) for value in gradients):
            raise ArithmeticError("initial-gap log-density VJP outside F64 range")
        return (None, None) + gradients


def initial_gap_log_density(count, gap, initial_gap, drift, sigma, barrier, time):
    """Log p(N,U) and a broadcast VJP in five fixed-sample gap coordinates."""
    return _InitialGapLogDensity.apply(
        count, gap, initial_gap, drift, sigma, barrier, time)


def sample_initial_gap_from_base(normal, exponential, initial_gap, drift, sigma, barrier, time):
    """Return detached count/gap from supplied independent normal/Exp(1) bases.

    Physical tensors may require gradients, but none passes through sampling.
    Use barrier-gap for payoff transport and a log-density term for law effects.
    Retain the returned gap as the next shared-barrier state's initial gap.
    """
    for name, value in (("normal", normal), ("exponential", exponential)):
        _f64(value, name)
        if value.requires_grad:
            raise ValueError("base noise must be detached")
    physical = (initial_gap, drift, sigma, barrier, time)
    for name, value in zip(reference.PARAMETERS, physical):
        _f64(value, name)
    result = reference.sample_from_base(
        _array(normal), _array(exponential), *map(_array, physical))
    return {"count": _tensor(result["count"]), "gap": _tensor(result["gap"])}
