"""Fourteen fixed synthetic requests for anchored_feedback, never a model benchmark.
Prepared statically; ROOT alone imports/runs. There is no dataset, codec or LP call.
"""
import struct
import torch
import anchored_feedback as F

MENU = (
    "zero_offset_preserves_F32_words",
    "dyadic_nonzero_offset",
    "first_order_identity_VJP",
    "image_codec_feedback_scale",
    "audio_codec_feedback_scale",
    "video_codec_feedback_scale",
    "shared_theta_full_chain",
    "frozen_feedback_control",
    "zero_feedback_coupling",
    "reject_soft_shape",
    "reject_soft_dtype",
    "reject_actual_dtype",
    "reject_trainable_reference",
    "reject_nonfinite_soft",
)


def run_fixed(check, progress):
    reports, records = [], []
    counters = {"requests_entered": 0, "requests_returned": 0,
                "expected_ValueError": 0, "autograd_calls": 0,
                "finite_difference_evaluations": 0,
                "smooth_feedback_calls": 0, "smooth_feedback_raw_values": 0}
    progress.update(requests=reports, callback_records=records, counters=counters)

    def need(ok, why):
        check()
        if not ok:
            raise AssertionError(why)

    def record(mode=1):
        value = F.new_record(0, len(records), mode)
        records.append(value)
        return value

    def apply(soft, ref, actual, mode=1):
        return F.anchored_feedback(soft, ref, actual, check, record(mode))

    def grad(output, parameter, seed=None):
        check()
        counters["autograd_calls"] += 1
        value, = torch.autograd.grad(output, (parameter,), grad_outputs=seed,
                                     create_graph=False, retain_graph=False)
        need(bool(torch.isfinite(value).all()), "finite synthetic adjoint")
        return value

    def call(name, function, reject=False):
        need(name == MENU[len(reports)], "fixed request order")
        counters["requests_entered"] += 1
        try:
            detail = function()
        except ValueError as error:
            if not reject:
                raise
            counters["expected_ValueError"] += 1
            detail = {"expected_rejection": True, "error_type": "ValueError", "reason": str(error)}
        else:
            need(not reject, "declared invalid input must fail")
        counters["requests_returned"] += 1
        reports.append({"name": name, "normal": True, **detail})

    def zero_offset():
        words = (0x00000000, 0x80000000, 0x00000001, 0x80000001,
                 0x00800000, 0x80800000, 0x3f800000, 0xbf800000,
                 0x3e800000, 0xbe800000, 0x3f000000, 0xbf000000,
                 0x3d800000, 0xbd800000, 0x3f400000, 0xbf400000)
        raw = struct.pack("<16I", *words)
        actual = torch.tensor(struct.unpack("<16f", raw), dtype=torch.float32)
        soft = torch.arange(16, dtype=torch.float64) / 16
        out = apply(soft, soft.detach().clone(), actual)
        need(F.word_bytes(actual) == raw and F.word_bytes(out) == raw,
             "all finite F32 words including signed zero/subnormals preserved")
        return {"actual_and_output_f32_hex": raw.hex(), "words": 16}

    def nonzero_offset():
        soft = torch.full((16,), 1/16, dtype=torch.float64)
        ref = torch.zeros(16, dtype=torch.float64)
        actual = torch.full((16,), 1/4, dtype=torch.float32)
        out = apply(soft, ref, actual)
        need(torch.equal(out, torch.full((16,), 5/16, dtype=torch.float32)),
             "exact fixed dyadic offset")
        return {"output_f32_hex": F.word_bytes(out).hex()}

    def identity_vjp():
        soft = torch.zeros(16, dtype=torch.float64, requires_grad=True)
        ref = torch.zeros(16, dtype=torch.float64)
        actual = torch.full((16,), 1/4, dtype=torch.float32)
        seed = torch.tensor([(-1 if j % 2 else 1)*(j+1)/32 for j in range(16)],
                            dtype=torch.float32)
        out = apply(soft, ref, actual)
        value = grad(out, soft, seed)
        need(value.dtype == torch.float64 and torch.equal(value, seed.double()),
             "declared first-order identity from F32 downstream to F64 soft")
        need(not ref.requires_grad and not actual.requires_grad,
             "constants receive no derivative")
        return {"seed_f32_hex": F.word_bytes(seed).hex(),
                "gradient_f64_hex": F.word_bytes(value).hex()}

    def codec_scale(mode):
        length = F.LENGTHS[mode]
        raw = torch.full((length,), 1/4, dtype=torch.float32, requires_grad=True)
        soft = F.smooth_codec_feedback(mode, raw)
        counters["smooth_feedback_calls"] += 1
        counters["smooth_feedback_raw_values"] += length
        sizes = torch.tensor([length*(k+1)//15-length*k//15 for k in range(15)],
                             dtype=torch.float64)
        value = grad((soft[:15]*sizes).sum(), raw)
        scale = 32767/32768 if mode == 2 else 1
        need(torch.equal(value, torch.full_like(raw, scale)),
             "samplewise codec-feedback chain scale after F64 reduction/F32 adjoint")
        need(float(soft[15].detach()) == 1, "fixed validity flag")
        return {"mode": mode, "raw_values": length, "expected_scale": float(scale).hex(),
                "gradient_F32_constant": True, "soft_feedback_f64_hex": F.word_bytes(soft).hex()}

    def theta_graph(theta, coupled=True, coupling_zero=False):
        # Both branches and both heads use the SAME scalar theta.
        # References remain fixed at theta_bar=1/4 for forward differences.
        raw1, raw2 = theta.double(), 2*theta.double()
        actual1 = torch.full((16,), 1/2, dtype=torch.float32)
        actual2 = torch.full((16,), -1/4, dtype=torch.float32)
        if coupled:
            obs1 = apply(raw1.expand(16), torch.full((16,), 1/4, dtype=torch.float64), actual1)
            obs2 = apply(raw2.expand(16), torch.full((16,), 1/2, dtype=torch.float64), actual2)
        else:
            obs1, obs2 = actual1, actual2
        factor1, factor2 = (0, 0) if coupling_zero else (2, 4)
        h1 = theta + factor1*obs1[0]
        h2 = theta + factor2*obs2[0]
        return (3/4)*theta*h1 + (1/4)*theta*h2

    def shared_chain():
        theta = torch.tensor(1/4, dtype=torch.float32, requires_grad=True)
        value = grad(theta_graph(theta), theta)
        delta = 1/256
        plus = theta_graph(torch.tensor(1/4+delta, dtype=torch.float32))
        minus = theta_graph(torch.tensor(1/4-delta, dtype=torch.float32))
        counters["finite_difference_evaluations"] += 2
        difference = (float(plus)-float(minus))/(2*delta)
        need(float(value) == 15/8 and difference == 15/8,
             "shared direct paths plus both anchored-feedback paths")
        return {"gradient": float(value).hex(), "fixed_central_difference": difference.hex(),
                "delta": float(delta).hex(), "expected_exact_rational": [15, 8],
                "references_recaptured_in_FD": False}

    def frozen_control():
        theta = torch.tensor(1/4, dtype=torch.float32, requires_grad=True)
        value = grad(theta_graph(theta, coupled=False), theta)
        need(float(value) == 1, "frozen-feedback diagnostic control")
        return {"gradient": float(value).hex(), "expected_exact_rational": [1, 1],
                "benchmark_or_new_policy": False}

    def zero_coupling():
        theta = torch.tensor(1/4, dtype=torch.float32, requires_grad=True)
        full = grad(theta_graph(theta, coupled=True, coupling_zero=True), theta)
        theta2 = torch.tensor(1/4, dtype=torch.float32, requires_grad=True)
        frozen = grad(theta_graph(theta2, coupled=False, coupling_zero=True), theta2)
        need(float(full) == float(frozen) == 1/2,
             "zero downstream feedback Jacobian means no added gradient")
        return {"full_gradient": float(full).hex(), "frozen_gradient": float(frozen).hex(),
                "expected_exact_rational": [1, 2]}

    def rejected(kind):
        soft = torch.zeros(16, dtype=torch.float64)
        ref = torch.zeros(16, dtype=torch.float64)
        actual = torch.zeros(16, dtype=torch.float32)
        if kind == "shape":
            soft = soft[:15]
        elif kind == "soft_dtype":
            soft = soft.float()
        elif kind == "actual_dtype":
            actual = actual.double()
        elif kind == "reference":
            ref.requires_grad_(True)
        elif kind == "nonfinite":
            soft[0] = float("inf")
        else:
            raise AssertionError("fixed reject kind")
        apply(soft, ref, actual)
        return {"unexpected_acceptance": True}

    call(MENU[0], zero_offset)
    call(MENU[1], nonzero_offset)
    call(MENU[2], identity_vjp)
    call(MENU[3], lambda: codec_scale(1))
    call(MENU[4], lambda: codec_scale(2))
    call(MENU[5], lambda: codec_scale(3))
    call(MENU[6], shared_chain)
    call(MENU[7], frozen_control)
    call(MENU[8], zero_coupling)
    for name, kind in zip(MENU[9:], ("shape", "soft_dtype", "actual_dtype", "reference", "nonfinite")):
        call(name, lambda kind=kind: rejected(kind), reject=True)
    need(counters == {"requests_entered": 14, "requests_returned": 14,
                      "expected_ValueError": 5, "autograd_calls": 8,
                      "finite_difference_evaluations": 2,
                      "smooth_feedback_calls": 3, "smooth_feedback_raw_values": 31360},
         "entire fixed functional request menu")
    need(len(records) == 16 and sum(r["forward_entered"] for r in records) == 16
         and sum(r["forward_returned"] for r in records) == 11
         and sum(r["backward_entered"] for r in records) == 5
         and sum(r["backward_returned"] for r in records) == 5,
         "complete callback and expected-invalid prefix accounting")
    return {"schema": "anchored-feedback-fixed-functional-result.v1",
            "status": "COMPLETE_FIXED_SYNTHETIC_FIRST_ORDER_CHECKS",
            "normal": True, "counters": counters, "requests": reports, "records": records,
            "real_model_calls": 0, "actual_quality_or_feasibility_claimed": False,
            "higher_order_verified": False, "no_F32_or_codec_exact_derivative_claim": True}
