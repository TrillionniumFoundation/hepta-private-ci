"""First-order anchored codec-aligned feedback for a new continuous proxy.
Prepared statically. ROOT alone imports or executes this module.
The backward is for the declared real surrogate, not hard codec/F32 RNE.
"""
import struct
import torch
from torch.autograd.function import once_differentiable

LENGTHS = {1: 3072, 2: 16000, 3: 12288}


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def word_bytes(tensor):
    need(isinstance(tensor, torch.Tensor) and tensor.device.type == "cpu"
         and tensor.dtype in (torch.float32, torch.float64)
         and bool(torch.isfinite(tensor).all()), "bounded finite CPU words")
    values = tensor.detach().reshape(-1).tolist()
    return struct.pack("<" + str(len(values)) + ("f" if tensor.dtype == torch.float32 else "d"), *values)


def smooth_codec_feedback(mode, raw):
    """Unquantized codec scale followed by the actual 15-bin feedback scale."""
    need(mode in LENGTHS and isinstance(raw, torch.Tensor)
         and raw.dtype == torch.float32 and raw.device.type == "cpu"
         and tuple(raw.shape) == (LENGTHS[mode],)
         and bool(torch.isfinite(raw).all()) and bool((raw.abs() <= 1).all()),
         "declared original nontext raw head")
    values = raw.double()
    if mode == 2:
        values = values * (32767 / 32768)
    n = raw.numel()
    means = [values[n*k//15:n*(k+1)//15].mean() for k in range(15)]
    result = torch.stack(means + [values.new_tensor(1.0)])
    need(result.dtype == torch.float64 and tuple(result.shape) == (16,)
         and bool(torch.isfinite(result).all()), "complete finite F64 soft feedback")
    return result


def new_record(context, branch, mode):
    need(type(context) is int and type(branch) is int and mode in LENGTHS, "feedback record identity")
    return {
        "context": context, "branch": branch, "mode": mode,
        "forward_entered": 0, "forward_returned": 0,
        "backward_entered": 0, "backward_returned": 0,
        "real_proxy_derivative_only": True,
        "hard_codec_or_RNE_derivative_claimed": False,
        "higher_order_supported": False,
    }


class _AnchoredFeedback(torch.autograd.Function):
    @staticmethod
    def forward(ctx, soft, reference, actual, check, record):
        check()
        need(type(record) is dict and record["forward_entered"] == 0
             and record["forward_returned"] == 0, "one captured reference per forward")
        record["forward_entered"] += 1
        need(isinstance(soft, torch.Tensor) and isinstance(reference, torch.Tensor)
             and isinstance(actual, torch.Tensor)
             and soft.dtype == reference.dtype == torch.float64 and actual.dtype == torch.float32
             and soft.device.type == reference.device.type == actual.device.type == "cpu"
             and tuple(soft.shape) == tuple(reference.shape) == tuple(actual.shape) == (16,),
             "explicit CPU F64 soft/reference and F32 actual feedback")
        need(not reference.requires_grad and reference.grad_fn is None
             and not actual.requires_grad and actual.grad_fn is None,
             "reference and actual observation are fixed constants")
        need(all(bool(torch.isfinite(x).all()) for x in (soft, reference, actual)),
             "finite anchored feedback operands")
        delta = soft-reference
        represented = (actual.double()+delta).to(torch.float32)
        # Preserve actual F32 words, including negative zero, at an exact-zero offset.
        result = torch.where(delta == 0, actual, represented)
        need(bool(torch.isfinite(result).all()), "finite F32 anchored feedback")
        record["soft_reference_f64_hex"] = word_bytes(reference).hex()
        record["actual_feedback_f32_hex"] = word_bytes(actual).hex()
        record["zero_offset_coordinates"] = int((delta == 0).sum().item())
        record["forward_returned"] += 1
        ctx.check = check
        ctx.record = record
        check()
        return result

    @staticmethod
    @once_differentiable
    def backward(ctx, grad_output):
        ctx.check()
        record = ctx.record
        record["backward_entered"] += 1
        need(record["backward_entered"] <= 6, "at most the fixed six quality VJPs per graph")
        need(isinstance(grad_output, torch.Tensor) and grad_output.dtype == torch.float32
             and grad_output.device.type == "cpu" and tuple(grad_output.shape) == (16,)
             and bool(torch.isfinite(grad_output).all()), "finite same-shape downstream F32 adjoint")
        gradient = grad_output.double()
        need(bool(torch.isfinite(gradient).all()), "finite F64 soft-feedback adjoint")
        record["backward_returned"] += 1
        ctx.check()
        # d(actual + soft - fixed_reference)/dsoft = identity in the declared real proxy.
        # No derivative flows into the captured reference or the actual constant observation.
        return gradient, None, None, None, None


def anchored_feedback(soft, reference, actual, check, record):
    return _AnchoredFeedback.apply(soft, reference, actual, check, record)
