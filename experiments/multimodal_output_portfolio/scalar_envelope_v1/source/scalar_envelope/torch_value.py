"""CPU float64 first-order custom value VJP; controls are not outputs."""
import torch
from torch.autograd.function import once_differentiable
from .envelope import FIELDS, evaluate, _emit


class _OptimalValue(torch.autograd.Function):
    @staticmethod
    def forward(ctx, profiles, observer):
        _emit(observer, "torch_value_forward_begin",
              {"input_type": type(profiles).__name__,
               "shape": list(profiles.shape) if isinstance(profiles,torch.Tensor) else None})
        if not isinstance(profiles, torch.Tensor):
            raise TypeError("profile tensor required")
        if profiles.device.type != "cpu" or profiles.dtype != torch.float64:
            raise TypeError("this layer requires CPU float64")
        if profiles.ndim < 1 or profiles.shape[-1] != len(FIELDS) or profiles.numel() == 0:
            raise ValueError("nonempty (...,7) profile tensor required")
        if not bool(torch.isfinite(profiles).all()):
            raise ValueError("finite profile tensor required")
        rows = profiles.detach().reshape(-1,len(FIELDS)).tolist()
        values, gradients = [], []
        for index, row in enumerate(rows):
            _emit(observer, "torch_value_row", {"index": index, "profile": row})
            record = evaluate(row, observer)
            values.append(record["value"])
            gradients.append(record["gradient"])
        saved = profiles.new_tensor(gradients).reshape(profiles.shape)
        ctx.save_for_backward(saved)
        ctx.observer = observer
        output = profiles.new_tensor(values).reshape(profiles.shape[:-1])
        _emit(observer, "torch_value_forward_complete",
              {"shape": list(output.shape), "values": output.detach().tolist()})
        return output

    @staticmethod
    @once_differentiable
    def backward(ctx, cotangent):
        _emit(ctx.observer, "torch_value_backward_begin",
              {"shape": list(cotangent.shape), "cotangent": cotangent.detach().tolist()})
        if not bool(torch.isfinite(cotangent).all()):
            raise ArithmeticError("nonfinite value cotangent")
        (gradient,) = ctx.saved_tensors
        output = cotangent.unsqueeze(-1)*gradient
        if not bool(torch.isfinite(output).all()):
            raise ArithmeticError("nonfinite profile VJP")
        _emit(ctx.observer, "torch_value_backward_complete",
              {"profile_vjp": output.detach().tolist()})
        return output if ctx.needs_input_grad[0] else None, None


def optimal_value(profiles, observer=None):
    """Return (...,) values with first-order reported-profile sensitivities.

    Each row has its own driver. Shared upstream parameters receive autograd's
    sum of the returned row gradients. No controls cotangent, double backward,
    vmap or torch.compile claim. Environment estimates require calibration;
    actual task prices, budgets, preferences and clocks remain exogenous.
    """
    return _OptimalValue.apply(profiles, observer)
