"""Optional CPU-f64 training adapter. SOURCE_ONLY; no model or Torch run here.

The finite native bridge menu does not import this module or qualify Torch.
Law forecasting must use the detached role; known-law gradients require actual
upstream authorization. Real price/clock/preferences are not free trainable gains.
"""
from dataclasses import dataclass
import torch
from torch.autograd.function import once_differentiable
from .identity import NodeInputs


@dataclass(frozen=True)
class NodeTensor:
    """Actual tensor plus its same-owner forward content identity for a parent."""
    value: torch.Tensor
    forward_id: str


class _CallSlot:
    def __init__(self):
        self.forward_id = None


class _MomentValue(torch.autograd.Function):
    @staticmethod
    def forward(ctx, p, y, driver, bound, context, owner, slot):
        for tensor in (p, y, driver):
            if not isinstance(tensor, torch.Tensor):
                raise TypeError("actual tensors required")
            if tensor.device.type != "cpu" or tensor.dtype != torch.float64:
                raise TypeError("this adapter requires CPU float64")
        if (p.ndim != 1 or y.shape != p.shape or not 1 <= p.numel() <= 1024
                or driver.shape != (5,)):
            raise ValueError("p/Y length 1..1024 and driver[k,Delta,rho,lambda,beta] required")
        with owner._stage("ingress", 16+8*p.numel()) as row:
            pv, yv, dv = tuple(p.detach().tolist()), tuple(y.detach().tolist()), driver.detach().tolist()
            inputs = NodeInputs(pv, yv, *dv, bound)
            row["tensor_ingress"] = {"atoms": p.numel(), "driver_fields": 5,
                                     "scope": "actual CPU tensor values copied once"}
        tape = owner.forward(inputs, context)
        # PyTorch version counters also guard mutation of the actual supplied tensors.
        ctx.save_for_backward(p, y, driver)
        ctx.owner, ctx.tape = owner, tape
        ctx.forward_id = tape.forward_id
        slot.forward_id = tape.forward_id
        return p.new_tensor(tape.value)

    @staticmethod
    @once_differentiable
    def backward(ctx, seed):
        p, y, driver = ctx.saved_tensors
        if seed.device.type != "cpu" or seed.dtype != torch.float64 or seed.shape != ():
            raise TypeError("one CPU-f64 cotangent required")
        result = ctx.owner.backward(ctx.tape, float(seed.item()), expected_forward_id=ctx.forward_id)
        partials = result["partials"]
        dp = (p.new_tensor(partials["probability_tangent"])
              if result["law_gradient_exposed"] and ctx.needs_input_grad[0] else None)
        dy = y.new_tensor(partials["continuations"]) if ctx.needs_input_grad[1] else None
        dd = (driver.new_tensor([partials[name] for name in
              ("additive_reward", "delta", "rho", "lambda", "beta")])
              if ctx.needs_input_grad[2] else None)
        return dp, dy, dd, None, None, None, None


def moment_value(probabilities, continuations, driver, *, bound, context, owner):
    """One real public-law node, one owned forward tape, one first-order backward.

    Different nodes/batches retain their own conditional law. Shared upstream
    theta receives autograd's sum, not an average invented here. For k=Delta*r,
    supply that actual tensor expression so both paths remain in the caller graph.
    No optimization, control solve, detach of Y, double-backward or vmap claim.
    """
    slot = _CallSlot()
    value = _MomentValue.apply(probabilities, continuations, driver, bound, context, owner, slot)
    if slot.forward_id is None:
        raise RuntimeError("actual forward did not publish its identity")
    return NodeTensor(value, slot.forward_id)
