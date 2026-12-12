"""Optional CPU PyTorch adapter for the analytic recurrent reset operator.

The backward uses the implicit-function VJP in reset_operator.py. Bisection
decisions are not an autograd graph. Only first derivatives are implemented.
See https://docs.pytorch.org/docs/stable/notes/extending.html .
"""
import numpy as np
import torch
from torch.autograd.function import once_differentiable

if __package__:
    from .reset_operator import ContinuousResetOperator, INPUTS, OUTPUTS
else:
    from reset_operator import ContinuousResetOperator, INPUTS, OUTPUTS


class _ImplicitReset(torch.autograd.Function):
    @staticmethod
    def forward(ctx, settings, *inputs):
        if len(inputs) != len(INPUTS) or any(not isinstance(v, torch.Tensor) for v in inputs):
            raise TypeError('nine tensor inputs are required')
        dtype = inputs[0].dtype
        if dtype not in (torch.float32, torch.float64):
            raise TypeError('float32 or float64 tensors required')
        if any(v.dtype != dtype or v.device.type != 'cpu' for v in inputs):
            raise TypeError('all inputs must be CPU tensors with the same dtype')
        operator = ContinuousResetOperator(dtype=np.float64 if dtype == torch.float64 else np.float32,
                                           **settings)
        ctx.tape = operator.evaluate(**dict(zip(INPUTS, (v.detach().numpy() for v in inputs))))
        ctx.save_for_backward(*inputs)
        ctx.set_materialize_grads(False)
        return tuple(torch.from_numpy(value.copy()) for value in ctx.tape.channels.as_dict().values())

    @staticmethod
    @once_differentiable
    def backward(ctx, *output_gradients):
        # Reading saved tensors also enforces PyTorch's input-version checks.
        inputs = ctx.saved_tensors
        cotangents = {name: grad.detach().numpy() for name, grad in zip(OUTPUTS, output_gradients)
                      if grad is not None}
        gradients = ctx.tape.vjp(cotangents)
        return (None, *(torch.as_tensor(gradients[name], dtype=value.dtype)
                        for name, value in zip(INPUTS, inputs)))


class ContinuousResetLayer(torch.nn.Module):
    """Broadcasting CPU layer returning (boundary, value, risk, repeat_count).

    Callers may supply nn.Parameter tensors for any of the eight model
    parameters. Inputs must remain in the domain defined by the cost/gap floors.
    The layer does not silently move a crossing active state back above b.
    """

    def __init__(self, min_cost=1e-8, min_gap=1e-6, min_denominator=1e-8, min_margin=0.):
        super().__init__()
        self.settings = dict(min_cost=min_cost, min_gap=min_gap,
                             min_denominator=min_denominator, min_margin=min_margin)
        ContinuousResetOperator(**self.settings)  # validate once, before a forward call

    def forward(self, y, mu, sigma, r, kappa, c, cost, delay, reset):
        return _ImplicitReset.apply(self.settings, y, mu, sigma, r, kappa, c, cost, delay, reset)
