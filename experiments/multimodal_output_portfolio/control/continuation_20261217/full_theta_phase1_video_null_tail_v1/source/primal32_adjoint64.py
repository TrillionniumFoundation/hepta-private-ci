"""Fixed F32 primal trace with a separately declared F64 first-order adjoint.

No optimizer or changed checkpoint is implemented. Custom backward operators
define the local continuous lift at the admitted represented F32 point; they
are not derivatives of IEEE rounding. All complete parameter VJPs still come
from torch.autograd.grad, independently of the saved-forward tangent checker.
"""
import math
import struct

import torch
import torch.nn.functional as TF
from torch.autograd.function import once_differentiable

import neural_media_model as media

LENGTHS = {1: 3072, 2: 16000, 3: 12288}
CANONICAL = (0, 1, 3, 4, 5, 6, 7, 8)


def need(ok, why):
    if not ok:
        raise ValueError(why)


def finite(value, dtype, shape, why):
    need(isinstance(value, torch.Tensor) and value.device.type == "cpu"
         and value.dtype == dtype and tuple(value.shape) == tuple(shape)
         and bool(torch.isfinite(value).all()), why)


def words(value):
    need(value.dtype in (torch.float32, torch.float64) and value.device.type == "cpu"
         and bool(torch.isfinite(value).all()), "finite diagnostic words")
    data = value.detach().reshape(-1).tolist()
    return struct.pack("<" + str(len(data)) + ("f" if value.dtype == torch.float32 else "d"), *data)


def primal32(value):
    """An exact value conversion at this fixed F32 trace, never a gradient path."""
    need(value.dtype == torch.float64 and value.device.type == "cpu"
         and bool(torch.isfinite(value).all()), "F64 carrier of a finite F32 primal")
    result = value.detach().to(torch.float32)
    need(bool(torch.isfinite(result).all()) and torch.equal(result.double(), value.detach()),
         "live neural value is exactly a represented F32 value")
    return result


class _Linear32(torch.autograd.Function):
    @staticmethod
    def forward(ctx, x, w, b, original_w, original_b):
        finite(x, torch.float64, (w.shape[1],), "linear F64 live input")
        finite(w, torch.float64, original_w.shape, "F64 parameter coordinates")
        finite(b, torch.float64, original_b.shape, "F64 bias coordinates")
        need(w.ndim == 2 and b.shape == (w.shape[0],)
             and original_w.dtype == original_b.dtype == torch.float32
             and original_w.device.type == original_b.device.type == "cpu",
             "unchanged original linear dimensions and F32 parameters")
        x32 = primal32(x)
        result = TF.linear(x32, original_w, original_b)
        finite(result, torch.float32, b.shape, "original F32 linear forward")
        ctx.save_for_backward(x32, w)
        return result.double()

    @staticmethod
    @once_differentiable
    def backward(ctx, cotangent):
        x32, w = ctx.saved_tensors
        finite(cotangent, torch.float64, (w.shape[0],), "F64 linear output adjoint")
        gx = torch.mv(w.t(), cotangent)
        gw = cotangent.unsqueeze(1) * x32.double().unsqueeze(0)
        gb = cotangent
        finite(gx, torch.float64, x32.shape, "finite F64 linear input adjoint")
        finite(gw, torch.float64, w.shape, "finite F64 linear weight adjoint")
        finite(gb, torch.float64, cotangent.shape, "finite F64 linear bias adjoint")
        return gx, gw, gb, None, None


class _Tanh32(torch.autograd.Function):
    @staticmethod
    def forward(ctx, value):
        result = torch.tanh(primal32(value))
        finite(result, torch.float32, value.shape, "original F32 tanh forward")
        ctx.save_for_backward(result)
        return result.double()

    @staticmethod
    @once_differentiable
    def backward(ctx, cotangent):
        (result,) = ctx.saved_tensors
        finite(cotangent, torch.float64, result.shape, "F64 tanh cotangent")
        represented = result.double()
        gradient = cotangent * (1 - represented * represented)
        finite(gradient, torch.float64, result.shape, "saved-output F64 tanh lift")
        return gradient


class _Add32(torch.autograd.Function):
    @staticmethod
    def forward(ctx, left, right):
        need(left.shape == right.shape, "same-shape original addition")
        result = primal32(left) + primal32(right)
        finite(result, torch.float32, left.shape, "original F32 innovation addition")
        ctx.shape = tuple(left.shape)
        return result.double()

    @staticmethod
    @once_differentiable
    def backward(ctx, cotangent):
        finite(cotangent, torch.float64, ctx.shape, "F64 addition cotangent")
        return cotangent, cotangent


class _Policy32(torch.autograd.Function):
    @staticmethod
    def forward(ctx, pre_tanh, owner, node, canonical):
        need(node in range(9) and canonical in CANONICAL, "fixed physical and canonical actor")
        z32 = primal32(pre_tanh)
        finite(z32, torch.float32, (5,), "five original pre-tanh policy words")
        t32 = torch.tanh(z32)
        p32 = torch.softmax(1.5 * t32, dim=0)
        finite(p32, torch.float32, (5,), "same F32 policy primal")
        need(bool((p32 > 0).all()), "strictly positive saved actor")
        if canonical not in owner.policy_cache:
            # Native reverse coefficients and independent math.tanh coefficients
            # are evaluated separately; neither consumes the other's result.
            t64 = torch.tanh(z32.double())
            slope = 1.5 * (1 - t64 * t64)
            finite(slope, torch.float64, (5,), "declared native F64 policy slopes")
            owner.policy_cache[canonical] = (words(z32), words(p32), slope)
            owner.native_policy_tanh_scalars += 5
        saved_z, saved_p, slope = owner.policy_cache[canonical]
        need(saved_z == words(z32) and saved_p == words(p32),
             "literal alias uses exactly the same fixed policy trace")
        owner.policy_primal_records.append(dict(node=node, canonical=canonical,
            pre_tanh_f32_hex=words(z32).hex(), tanh_f32_hex=words(t32).hex(),
            softmax_f32_hex=words(p32).hex(), slope_f64_hex=words(slope).hex()))
        ctx.save_for_backward(p32, slope)
        ctx.owner, ctx.node, ctx.canonical = owner, node, canonical
        return p32.double()

    @staticmethod
    @once_differentiable
    def backward(ctx, cotangent):
        p32, slope = ctx.saved_tensors
        finite(cotangent, torch.float64, (5,), "complete F64 raw-policy adjoint")
        p = p32.double()
        total = p.sum()
        need(float(total) > 0 and bool(torch.isfinite(total)), "positive represented probability sum")
        # J_* = diag(p) - pp^T / S.  The following normalization p/S
        # satisfies DN(p) J_* = diag(r)-rr^T, r=p/S, exactly over reals.
        # Ten unordered pairs center before any F32 export.
        centered = [p.new_zeros(()) for _ in range(5)]
        for i in range(5):
            for j in range(i + 1, 5):
                term = (p[i] * p[j] / total) * (cotangent[i] - cotangent[j])
                centered[i] = centered[i] + term
                centered[j] = centered[j] - term
        gradient = torch.stack(centered) * slope
        finite(gradient, torch.float64, (5,), "pair-centered F64 policy pre-tanh adjoint")
        ctx.owner.record_policy_backward(ctx.node, ctx.canonical, cotangent, gradient)
        return gradient, None, None, None


def smooth_codec_feedback(mode, raw):
    need(mode in LENGTHS, "original nontext feedback mode")
    finite(raw, torch.float64, (LENGTHS[mode],), "F64 live carrier of F32 nontext head")
    primal32(raw)
    need(bool((raw.abs() <= 1).all()), "original head range; no clipping")
    values = raw * (32767 / 32768) if mode == 2 else raw
    n = raw.numel()
    means = [values[n*k//15:n*(k+1)//15].mean() for k in range(15)]
    result = torch.stack(means + [values.new_tensor(1.0)])
    finite(result, torch.float64, (16,), "codec-aligned soft feedback")
    return result


def new_record(context, branch, mode):
    need(type(context) is int and type(branch) is int and mode in LENGTHS,
         "fixed feedback record identity")
    return dict(context=context, branch=branch, mode=mode,
                forward_entered=0, forward_returned=0,
                backward_entered=0, backward_returned=0,
                real_proxy_derivative_only=True,
                hard_codec_or_RNE_derivative_claimed=False,
                higher_order_supported=False, adjoint_dtype="f64")


class _AnchoredFeedback64(torch.autograd.Function):
    @staticmethod
    def forward(ctx, soft, reference, actual, check, record):
        check()
        need(record["forward_entered"] == record["forward_returned"] == 0,
             "one captured feedback reference")
        record["forward_entered"] += 1
        finite(soft, torch.float64, (16,), "F64 live soft feedback")
        finite(reference, torch.float64, (16,), "F64 fixed feedback reference")
        finite(actual, torch.float32, (16,), "original F32 actual feedback")
        need(not reference.requires_grad and reference.grad_fn is None
             and not actual.requires_grad and actual.grad_fn is None, "fixed observations")
        delta = soft - reference
        represented = (actual.double() + delta).to(torch.float32)
        result = torch.where(delta == 0, actual, represented)
        finite(result, torch.float32, (16,), "same F32 feedback anchor, including signed zero")
        record["soft_reference_f64_hex"] = words(reference).hex()
        record["actual_feedback_f32_hex"] = words(actual).hex()
        record["zero_offset_coordinates"] = int((delta == 0).sum().item())
        record["forward_returned"] += 1
        ctx.check, ctx.record = check, record
        check()
        return result.double()

    @staticmethod
    @once_differentiable
    def backward(ctx, cotangent):
        ctx.check()
        record = ctx.record
        record["backward_entered"] += 1
        need(record["backward_entered"] <= 6, "original six fixed VJPs per graph")
        finite(cotangent, torch.float64, (16,), "uncast F64 feedback adjoint")
        record["backward_returned"] += 1
        ctx.check()
        return cotangent, None, None, None, None


def anchored_feedback(soft, reference, actual, check, record):
    return _AnchoredFeedback64.apply(soft, reference, actual, check, record)


class PrimalView:
    """One common F64 parameter chart over the unchanged original F32 checkpoint."""
    def __init__(self, base, check):
        self.base, self.check = base, check
        self.weights = base.weights
        self.static = base.static
        need(self.static is False, "original nonstatic public-feedback model")
        self.original = {}
        self.shadow = {}
        for name, shape in media.SHAPES:
            parameter = base.weights[name]
            finite(parameter, torch.float32, shape, "original shared F32 parameter")
            self.original[name] = parameter.detach()
            self.shadow[name] = parameter.detach().double().requires_grad_(True)
            need(words(self.shadow[name].detach().float()) == words(parameter),
                 "F64 coordinates exactly represent every original F32 word")
        need(len(self.shadow) == 16 and sum(v.numel() for v in self.shadow.values()) == 827123,
             "complete common parameter chart, no omitted block")
        self.adjoint_parameters = tuple(self.shadow[name] for name, _ in media.SHAPES)
        self.policy_cache = {}
        self.policy_primal_records = []
        self.native_policy_tanh_scalars = 0
        self.reverse_index = 0
        self.reverse_open = False
        self.reverse_nodes = set()
        self.reverse_records = []
        self.total_policy_backward_calls = 0

    def checkpoint(self):
        return self.base.checkpoint()

    def linear(self, prefix, value):
        return _Linear32.apply(value, self.shadow[prefix+"_w"], self.shadow[prefix+"_b"],
                               self.original[prefix+"_w"], self.original[prefix+"_b"])

    def initial(self, embedding, mask):
        finite(embedding, torch.float32, (4, 768), "original preencoded input")
        finite(mask, torch.float32, (4,), "original complete mask")
        need(bool((mask == 1).all()), "this fixed functional menu has all modalities")
        blocks = []
        for m in range(4):
            value = _Linear32.apply(embedding[m].double(), self.shadow["adapter_w"][m],
                                    self.shadow["adapter_b"][m], self.original["adapter_w"][m],
                                    self.original["adapter_b"][m])
            blocks.append(_Tanh32.apply(value) * mask[m].double())
        return torch.cat(blocks)

    def policy(self, h, remaining, mask, node, canonical):
        need(remaining in (1, 2), "fixed remaining budget")
        extra32 = mask.new_tensor([remaining / 2, (2 - remaining) / 2])
        value = self.linear("policy", torch.cat((h, extra32.double(), mask.double())))
        return _Policy32.apply(value, self, node, canonical)

    def head(self, h, mode, innovation=0):
        need(mode in (0, 1, 2, 3) and innovation in (-1, 0, 1), "original head choice")
        delta32 = self.original["policy_b"].new_tensor([(2*i-15)/240 for i in range(16)])
        private = h if innovation == 0 else _Tanh32.apply(
            _Add32.apply(h, (innovation * delta32).double()))
        raw = self.linear(f"head{mode}", private)
        return raw.reshape(64, 257) if mode == 0 else _Tanh32.apply(raw)

    def advance(self, h, action, observation, remaining, mask):
        action32 = mask.new_tensor([int(i == action) for i in range(5)])
        budget32 = mask.new_tensor([int(i == remaining) for i in range(3)])
        finite(observation, torch.float64, (16,), "F64 live public observation")
        value = torch.cat((h, action32.double(), observation, budget32.double(), mask.double()))
        return _Tanh32.apply(self.linear("flow2", _Tanh32.apply(self.linear("flow1", value))))

    def begin_reverse(self):
        need(not self.reverse_open and self.reverse_index < 6, "fixed complete-parameter VJP schedule")
        self.reverse_index += 1
        self.reverse_open = True
        self.reverse_nodes, self.reverse_records = set(), []

    def record_policy_backward(self, node, canonical, cotangent, gradient):
        self.check()
        need(self.reverse_open and node == canonical and canonical not in self.reverse_nodes,
             "one reverse visit per live canonical actor in the common graph")
        self.reverse_nodes.add(canonical)
        self.total_policy_backward_calls += 1
        need(self.total_policy_backward_calls <= 48, "at most eight canonical actors times six VJPs")
        self.reverse_records.append(dict(
            call=self.reverse_index, canonical_node=canonical, physical_node=node,
            incoming_raw_policy_cotangent_f64_hex=words(cotangent).hex(),
            outgoing_pre_tanh_cotangent_f64_hex=words(gradient).hex(),
            centered_unordered_pairs=10, final_F32_cast_performed=False))
        self.check()

    def end_reverse(self):
        need(self.reverse_open, "open native reverse")
        self.reverse_open = False
        return dict(
            call=self.reverse_index, visited_canonical_nodes=sorted(self.reverse_nodes),
            records=list(self.reverse_records), all_gradient_coordinates_dtype="f64",
            empty_or_unused_paths_are_not_fabricated=True)

    def forward_summary(self):
        need(len(self.policy_primal_records) == 9 and tuple(sorted(self.policy_cache)) == CANONICAL
             and self.native_policy_tanh_scalars == 40, "exact native slope-capture menu")
        return dict(
            local_lift="original F32 primal; declared first-order F64 adjoint",
            parameter_chart="all 16 blocks / 827123 original represented coordinates",
            native_policy_tanh_f64_scalars=self.native_policy_tanh_scalars,
            policy_primal_records=list(self.policy_primal_records),
            F32_checkpoint_edited=False, exact_rounding_derivative=False,
            higher_order_supported=False, independent_JVP_called_by_reverse=False)
