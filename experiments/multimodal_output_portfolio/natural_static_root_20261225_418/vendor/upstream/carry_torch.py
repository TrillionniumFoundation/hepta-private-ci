"""CPU binary64 first-order autograd for the retained continuous carry profile.

The caller must admit the frozen CarryReference and its original scalar sources.
Four shared body tensors contain all 28 affine coordinates. No state is reset,
converted to binary32, or reconstructed from a decoder readout inside this bridge.
"""
from collections.abc import Mapping
import numpy as np
import torch
from torch.autograd.function import once_differentiable
from carry_reference import CarryReference, SHAPES, snapshot

PARAMETER_ORDER = ("U_0", "bias_0", "U_1", "bias_1")


def _tensor(value, shape, name):
    if (not isinstance(value, torch.Tensor) or value.device.type != "cpu"
            or value.layout != torch.strided or value.dtype != torch.float64
            or tuple(value.shape) != tuple(shape)):
        raise ValueError(name + " requires a strided CPU binary64 tensor of the exact shape")
    if not bool(torch.isfinite(value).all().item()):
        raise ValueError(name + " requires finite words")


def _array(value):
    # A new contiguous copy resolves tensor view flags and cannot alias the caller.
    return value.detach().contiguous().clone().numpy()


def _result(value):
    # Copy the reference's immutable bytes before making a mutable Torch tensor.
    return torch.from_numpy(np.array(value, dtype=np.float64, order="C", copy=True))


class _Carry(torch.autograd.Function):
    @staticmethod
    def forward(ctx, engine, steps, state, held_input, u0, bias0, u1, bias1):
        if type(engine) is not CarryReference:
            raise TypeError("An already source-admitted exact CarryReference is required")
        if type(steps) is not int or not 0 <= steps <= 64:
            raise ValueError("Integer macro-step count in [0,64]")
        if (not isinstance(state, torch.Tensor) or state.ndim != 4
                or not 1 <= state.shape[0] <= 128 or tuple(state.shape[1:]) != (2, 4, 2)):
            raise ValueError("All sixteen state coordinates per sample are required")
        n = state.shape[0]
        _tensor(state, (n, 2, 4, 2), "state")
        _tensor(held_input, (n, 1), "held_input")
        operands = (u0, bias0, u1, bias1)
        for name, value in zip(PARAMETER_ORDER, operands):
            _tensor(value, SHAPES[name], name)
        sealed_state = snapshot(_array(state), (n, 2, 4, 2), "Torch initial state")
        body = {name: _array(value) for name, value in zip(PARAMETER_ORDER, operands)}
        transition = engine.step(sealed_state, _array(held_input), body, steps=steps)
        # The VJP consumes this actual forward trace, never a reconstructed forward.
        ctx.engine = engine
        ctx.transition = transition
        ctx.save_for_backward(state, held_input, *operands)
        return _result(transition.final)

    @staticmethod
    @once_differentiable
    def backward(ctx, terminal):
        # Access triggers Torch's saved-tensor version guards before reference VJP.
        saved = ctx.saved_tensors
        _tensor(terminal, tuple(saved[0].shape), "terminal cotangent")
        adjoint = ctx.engine.pullback(ctx.transition, _array(terminal))
        return (None, None, _result(adjoint.initial), _result(adjoint.held_input),
                *(_result(adjoint.parameters[name]) for name in PARAMETER_ORDER))


def carry(engine, state, held_input, parameters, *, steps=4):
    """Return full F64 state. Native Torch may compose projections and readout casts.

    Parameters are shared across the batch; their backward outputs already sum
    every sample's VJP. Tensor inputs must already satisfy CPU/F64 contracts;
    this function never silently casts an input. Higher derivatives, vmap/JVP,
    CUDA, compiled kernels, and derivatives of discrete codecs are not provided.
    """
    if not isinstance(parameters, Mapping) or set(parameters) != set(PARAMETER_ORDER):
        raise ValueError("Supply exactly U_0, bias_0, U_1, bias_1")
    return _Carry.apply(engine, steps, state, held_input,
                        *(parameters[name] for name in PARAMETER_ORDER))
