"""First-order Torch boundary for the frozen, complete-state phase process.

The physical forward and VJP are source-verified by the caller.  CPU F32/F64
tensors cross an explicit binary64 NumPy boundary; this is ordinary numerical
AD through casts, not differentiation of IEEE rounding or a media codec.
"""
import numpy as np
import torch
from torch import nn
from torch.autograd.function import once_differentiable

from bridge import CENTER, SCALE
from backward import BatchedPhaseVJP


def checked_tensor(value, shape, dtype):
    if (not isinstance(value, torch.Tensor) or tuple(value.shape) != tuple(shape)
            or value.device.type != "cpu" or value.dtype != dtype
            or not bool(torch.isfinite(value).all())):
        raise ValueError("Finite CPU tensors with the exact shape and common dtype are required")


def binary64(value):
    return np.array(value.detach().to(dtype=torch.float64).numpy(),
                    dtype=np.float64, order="C", copy=True)


def tensor_copy(value, dtype):
    result = torch.from_numpy(np.array(value, dtype=np.float64, order="C", copy=True)).to(dtype=dtype)
    if not bool(torch.isfinite(result).all()):
        raise ArithmeticError("The requested Torch dtype cannot represent a finite phase result")
    return result


class InitialPhaseFunction(torch.autograd.Function):
    @staticmethod
    def forward(ctx, hidden, bias0, upper_weight, bias1, engine, adjoint, steps):
        if (getattr(adjoint, "forward", None) is not engine
                or engine.signature != adjoint.signature
                or engine.network.signature() != adjoint.signature):
            raise ValueError("The forward and VJP must share the unchanged physical profile")
        if (not isinstance(hidden, torch.Tensor) or hidden.ndim != 2
                or not 0 < hidden.shape[0] <= 128 or hidden.shape[1] != 16
                or hidden.dtype not in (torch.float32, torch.float64)):
            raise ValueError("Hidden inputs require shape [1..128,16] and F32 or F64")
        if isinstance(steps, bool) or not isinstance(steps, int) or not 0 <= steps <= 64:
            raise ValueError("An integer phase step count in [0,64] is required")
        dtype, n = hidden.dtype, hidden.shape[0]
        for value, shape in ((hidden, (n, 16)), (bias0, (4,)),
                             (upper_weight, (4, 4)), (bias1, (4,))):
            checked_tensor(value, shape, dtype)
        h = binary64(hidden)
        if np.max(np.abs(h)) > 1:
            raise ValueError("This initial-state interface requires bounded encoder output")
        body = {"U_0": np.zeros((4, 1), dtype=np.float64),
                "bias_0": binary64(bias0), "U_1": binary64(upper_weight),
                "bias_1": binary64(bias1)}
        initial = CENTER + SCALE * h.reshape(n, 2, 4, 2)
        trace = engine.run(np.zeros((steps, n, 1), dtype=np.float64), body, initial)
        latent = (trace.final_state.reshape(n, 16) - CENTER) / SCALE
        # Saving the real Torch inputs also retains their version checks.
        # The immutable numerical trace contains the values used in this call.
        ctx.save_for_backward(hidden, bias0, upper_weight, bias1)
        ctx.trace, ctx.adjoint, ctx.dtype = trace, adjoint, dtype
        ctx.n = n
        ctx.set_materialize_grads(False)
        return tensor_copy(latent, dtype)

    @staticmethod
    @once_differentiable
    def backward(ctx, output_bar):
        saved = ctx.saved_tensors
        if output_bar is None:
            return (None,) * 7
        checked_tensor(output_bar, (ctx.n, 16), ctx.dtype)
        terminal = (binary64(output_bar) / SCALE).reshape(ctx.n, 2, 4, 2)
        result = ctx.adjoint.pullback(ctx.trace, terminal=terminal)
        if np.any(result.inputs != 0) or np.any(result.parameters["U_0"] != 0):
            raise AssertionError("The fixed zero external-input interface has a nonzero cotangent")
        hidden_bar = SCALE * result.initial.reshape(ctx.n, 16)
        values = (hidden_bar, result.parameters["bias_0"],
                  result.parameters["U_1"], result.parameters["bias_1"])
        gradients = tuple(tensor_copy(value, tensor.dtype) for value, tensor in zip(values, saved))
        return (*gradients, None, None, None)


class PhaseInitial(nn.Module):
    """Trainable initial-state bridge; not a replacement for feedback advance."""
    def __init__(self, forward_engine, body, *, steps=4, dtype=torch.float32,
                 train_body=True):
        super().__init__()
        if dtype not in (torch.float32, torch.float64):
            raise ValueError("Only CPU F32/F64 parameter storage is supported")
        if isinstance(steps, bool) or not isinstance(steps, int) or not 0 <= steps <= 64:
            raise ValueError("An integer phase step count in [0,64] is required")
        checked = forward_engine.scalar.check_body(body)
        self.bias_0 = nn.Parameter(tensor_copy(checked["bias_0"], dtype), requires_grad=bool(train_body))
        self.U_1 = nn.Parameter(tensor_copy(checked["U_1"], dtype), requires_grad=bool(train_body))
        self.bias_1 = nn.Parameter(tensor_copy(checked["bias_1"], dtype), requires_grad=bool(train_body))
        self.engine = forward_engine
        self.adjoint = BatchedPhaseVJP(forward_engine)
        self.steps = steps

    def forward(self, hidden):
        return InitialPhaseFunction.apply(hidden, self.bias_0, self.U_1, self.bias_1,
                                          self.engine, self.adjoint, self.steps)

    @torch.no_grad()
    def project_body_(self):
        """Explicit projected optimizer step; never applied inside forward."""
        self.bias_0.clamp_(-4, 4)
        self.U_1.clamp_(-1, 1)
        self.bias_1.clamp_(-4, 4)
        return self

    def body_snapshot(self):
        return self.engine.scalar.check_body({"U_0": np.zeros((4, 1)),
            "bias_0": binary64(self.bias_0), "U_1": binary64(self.U_1),
            "bias_1": binary64(self.bias_1)})
