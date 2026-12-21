"""Local quality VJPs at the retained checkpoint with anchored soft feedback.
Prepared statically; ROOT alone executes. Original model/codecs/tree are unchanged.
This declares a new first-order continuous surrogate, not a hard codec, F32 RNE,
Hamilton-cell-boundary or serialized-objective derivative. All VJPs share theta.
"""
import hashlib
import math
import struct
from fractions import Fraction
import torch
import neural_media_model as media
import shared_ndu_step as oldstep
import anchored_feedback as feedback

MODALITIES = (1, 2, 3)
FAMILIES = ("continuous_q", "legacy_cell")
ORIGINAL_SHA256 = "677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"
RETAINED_SHA256 = "0f54dab2f46a6f386d1c4677597f4b9d30647c7b054f55596fb65222cdac08f2"
PROTECTED = ((0, 12288, "adapter_w"), (12288, 12304, "adapter_b"),
             (14387, 277555, "head0_w"), (277555, 294003, "head0_b"))


def need(ok, why):
    if not ok:
        raise ValueError(why)


def finite(value, label):
    need(value.device.type == "cpu" and bool(torch.isfinite(value).all()), label + " finite CPU")


def aligned_quality(mode, raw, target):
    need(mode in MODALITIES and target[0], "valid original nontext target")
    values = torch.tensor(target[1], dtype=torch.float64, device="cpu")
    represented = raw.double()
    need(values.numel() == represented.numel(), "complete target shape")
    if mode == 2:
        samples, span = represented * 32767, 65535
    else:
        samples, span = (represented + 1) * 127.5, 255
    result = 1 - ((samples - values) ** 2).mean() / (span * span)
    finite(result, "aligned proxy quality")
    need(result.numel() == 1 and 0 <= float(result.detach()) <= 1, "proxy quality domain")
    return result


def quality_graph(model, packet, anchor, context, actual_quality_pairs, check, progress):
    """Capture references once at theta_bar; the caller may not recapture them
    while claiming a finite difference of the same fixed-reference surrogate."""
    need(type(context) is int and 0 <= context < 8, "fixed training context")
    need(type(actual_quality_pairs) is list and len(actual_quality_pairs) == 6,
         "six independently received actual quality pairs")
    exact_anchor_quality = []
    for pair in actual_quality_pairs:
        need(type(pair) is list and len(pair) == 2
             and all(type(x) is int for x in pair)
             and pair[1] > 0 and 0 <= pair[0] <= pair[1],
             "actual anchor quality is a bounded exact rational")
        exact_anchor_quality.append(Fraction(*pair))
    groups, observations = oldstep.public_skeleton(anchor)
    need(anchor["all_text_quality_one"] is True, "actual anchor text equals target")
    counts = anchor["legacy_leaf_counts"]
    need(len(counts) == 73 and all(type(v) is int and v > 0 for v in counts)
         and sum(counts) == 1024, "complete positive original Hamilton leaf counts")
    counters = dict(initial=0, advance=0, policy=0, head=0, nontext_proxy=0,
                    text_head_commitments=0, head_commitments=0, node_commitments=0)
    progress["current_proxy_counters"] = counters
    feedback_records = []
    progress["current_feedback_records"] = feedback_records
    check()
    h0 = model.initial(packet["embedding"], packet["mask"])
    counters["initial"] += 1
    need(media.tensor_words(h0).hex() == anchor["nodes"][0]["state_f32_hex"],
         "same original initial state")
    cursor = 0

    def emission(state, mode, sigma):
        nonlocal cursor
        check()
        progress["operation"] = "proxy_head:" + str(cursor)
        raw = model.head(h0 if mode == 0 else state, mode, sigma)
        counters["head"] += 1
        finite(raw, "proxy raw head")
        saved = anchor["payloads"][cursor]
        need(saved["mode"] == mode
             and hashlib.sha256(media.tensor_words(raw)).hexdigest() == saved["head_sha256"],
             "same complete original F32 head commitment")
        counters["head_commitments"] += 1
        cursor += 1
        if mode == 0:
            counters["text_head_commitments"] += 1
            return torch.ones((), dtype=torch.float64, device="cpu"), raw
        counters["nontext_proxy"] += 1
        return aligned_quality(mode, raw, packet["targets"][mode]), raw

    def policy(state, remaining, node_index):
        check()
        p = model.policy(state, remaining, packet["mask"])
        counters["policy"] += 1
        finite(p, "attached F32 policy")
        saved = anchor["nodes"][node_index]
        need(p.dtype == torch.float32 and tuple(p.shape) == (5,) and bool((p > 0).all()),
             "five positive actual actor words")
        need(media.tensor_words(state).hex() == saved["state_f32_hex"]
             and media.tensor_words(p).hex() == saved["policy_f32_hex"],
             "same anchor state/policy commitment")
        counters["node_commitments"] += 1
        p64 = p.double()
        q = (1 + 11 * (p64 / p64.sum())) / 16
        finite(q, "attached normalized q")
        return q

    initial = [emission(h0, m, 0)[0] for m in range(4)]
    q0 = policy(h0, 2, 0)
    rows, masses = [torch.stack(initial)], [q0[4]]
    for n in range(8):
        action, sigma = n // 2, (-1 if n % 2 == 0 else 1)
        current = list(initial)
        current[action], first_raw = emission(h0, action, sigma)
        check()
        actual_observation = h0.new_tensor(observations[n])
        if action == 0:
            observation = actual_observation
        else:
            soft = feedback.smooth_codec_feedback(action, first_raw)
            reference = soft.detach().clone()
            record = feedback.new_record(context, n, action)
            observation = feedback.anchored_feedback(soft, reference, actual_observation, check, record)
            need(record["zero_offset_coordinates"] == 16
                 and media.tensor_words(observation) == media.tensor_words(actual_observation),
                 "all anchored feedback F32 words equal actual including signed zero")
            feedback_records.append(record)
        del first_raw
        h1 = model.advance(h0, action, observation, 1, packet["mask"])
        counters["advance"] += 1
        q1 = policy(h1, 1, 1 + n)
        reach = q0[action] / 2
        rows.append(torch.stack(current))
        masses.append(reach * q1[4])
        for second in range(4):
            for innovation in (-1, 1):
                changed = list(current)
                changed[second] = emission(h1, second, innovation)[0]
                rows.append(torch.stack(changed))
                masses.append(reach * q1[second] / 2)
    need(cursor == 76 and len(rows) == len(masses) == 73, "full physical graph")
    qualities, mu = torch.stack(rows), torch.stack(masses)
    legacy = torch.tensor([v / 1024 for v in counts], dtype=torch.float64, device="cpu")
    need(tuple(qualities.shape) == (73, 4) and tuple(mu.shape) == (73,)
         and qualities.dtype == mu.dtype == legacy.dtype == torch.float64,
         "complete F64 quality/mass tensors")
    finite(qualities, "quality tensor")
    finite(mu, "continuous mass tensor")
    need(bool((mu > 0).all()) and abs(float(mu.detach().sum()) - 1) <= 2 ** -48,
         "proxy normalization; actual law gate remains exact")
    need(bool((qualities[:, 0] == 1).all()), "text equality proxy")
    cq = (mu[:, None] * qualities).sum(dim=0)
    lq = (legacy[:, None] * qualities).sum(dim=0)
    soft_outputs = tuple(value[m] for m in MODALITIES for value in (cq, lq))
    # The actual rationals remain separate: their represented F64 values only
    # provide the scalar forward anchor, never an exact quality acceptance gate.
    value_references = tuple(v.detach().clone() for v in soft_outputs)
    represented_anchors = tuple(v.new_tensor(float(q)) for v, q in zip(soft_outputs, exact_anchor_quality))
    outputs = tuple((v - ref) + base for v, ref, base in zip(
        soft_outputs, value_references, represented_anchors))
    need(len(outputs) == 6 and all(v.requires_grad for v in outputs)
         and all(feedback.word_bytes(v) == feedback.word_bytes(base)
                 for v, base in zip(outputs, represented_anchors)),
         "six first-order quality scalars at the represented actual anchors")
    need(len(feedback_records) == 6
         and [r["branch"] for r in feedback_records] == list(range(2, 8)),
         "all six nontext first-branch feedback chains")
    need(counters == dict(initial=1, advance=8, policy=9, head=76, nontext_proxy=57,
                          text_head_commitments=19, head_commitments=76, node_commitments=9),
         "complete proxy schedule")
    report = {
        "counters": counters, "public_groups": [list(g) for g in groups],
        "leaf_proxy_qualities_f64_hex": struct.pack("<292d", *qualities.detach().reshape(-1).tolist()).hex(),
        "continuous_mass_f64_hex": struct.pack("<73d", *mu.detach().tolist()).hex(),
        "legacy_leaf_counts": counts,
        "six_quality_f64_hex": struct.pack("<6d", *(float(v.detach()) for v in outputs)).hex(),
        "attached_F32_to_F64_probability_normalization": True,
        "text_proxy_is_actual_anchor_equality_one": True,
        "frozen_actual_feedback": False, "feedback_derivative_included": True,
        "text_branch_feedback_is_fixed_actual": True,
        "feedback_records": feedback_records,
        "soft_quality_reference_f64_hex": feedback.word_bytes(torch.stack(value_references)).hex(),
        "represented_actual_quality_f64_hex": feedback.word_bytes(torch.stack(represented_anchors)).hex(),
        "exact_actual_quality_pairs": [[q.numerator, q.denominator] for q in exact_anchor_quality],
        "quality_value_anchor_is_F64_representation_only": True,
        "feedback_reference_recapture_away_from_anchor_allowed": False,
        "serialized_objective_exact_gradient": False, "new_NDU_inverse_calls": 0,
    }
    return outputs, report


def collect_native_gradients(model, packets, anchors, anchor_quality_pairs,
                             original_checkpoint_raw, write_gradient, check, progress):
    oldstep.admit_training_packets(packets)
    need(len(anchors) == len(anchor_quality_pairs) == 8
         and len({a["root_key"] for a in anchors}) == 8, "eight admitted actual anchor roots")
    parameters = tuple(model.weights[name] for name, _ in media.SHAPES)
    need(len(parameters) == 16 and sum(p.numel() for p in parameters) == media.PARAMETERS == 827123
         and all(p.requires_grad and p.dtype == torch.float32 and p.device.type == "cpu"
                 for p in parameters), "whole shared trainable F32 theta")
    before, layout = model.checkpoint()
    need(type(original_checkpoint_raw) is bytes and len(original_checkpoint_raw) == 3308492
         and hashlib.sha256(original_checkpoint_raw).hexdigest() == ORIGINAL_SHA256
         and oldstep.BASELINE_SHA256 == ORIGINAL_SHA256,
         "complete original theta0 remains the radius and text reference")
    need(hashlib.sha256(before).hexdigest() == RETAINED_SHA256,
         "exact historical retained checkpoint, not a newly chosen candidate")
    protected_receipts = []
    for left, right, name in PROTECTED:
        original = original_checkpoint_raw[4*left:4*right]
        current = before[4*left:4*right]
        need(current == original, "protected anchor block copied from original bytes")
        protected_receipts.append({"name": name, "offset_words": left, "words": right-left,
                                   "sha256": hashlib.sha256(current).hexdigest(),
                                   "bitwise_equal_original": True})
    records, contexts = [], []
    total = dict(initial=0, advance=0, policy=0, head=0, nontext_proxy=0,
                 VJP_entered=0, VJP_returned=0)
    progress["gradient_records"], progress["proxy_contexts"], progress["proxy_totals"] = records, contexts, total
    for context, (packet, anchor, quality_pairs) in enumerate(zip(packets, anchors, anchor_quality_pairs)):
        progress.update(stage="quality_proxy", context=context)
        outputs, report = quality_graph(model, packet, anchor, context, quality_pairs, check, progress)
        contexts.append({"context": context, "video_id": packet["video_id"], **report})
        for key in ("initial", "advance", "policy", "head", "nontext_proxy"):
            total[key] += report["counters"][key]

        for local, (mode, family) in enumerate((m, f) for m in MODALITIES for f in FAMILIES):
            check()
            ordinal = len(records)
            need(ordinal == context * 6 + local and ordinal < 48, "fixed VJP row order")
            progress.update(stage="native_quality_VJP", gradient_row=ordinal, modality=mode, family=family)
            total["VJP_entered"] += 1
            actual = torch.autograd.grad(outputs[local], parameters, retain_graph=local != 5,
                                         create_graph=False, allow_unused=True)
            total["VJP_returned"] += 1
            need(len(actual) == 16, "all parameter blocks accounted for")
            pieces, blocks, offset = [], [], 0
            for (name, shape), parameter, gradient in zip(media.SHAPES, parameters, actual):
                unused = gradient is None
                if unused:
                    gradient = torch.zeros_like(parameter)
                need(tuple(gradient.shape) == tuple(shape) and gradient.dtype == torch.float32
                     and gradient.device.type == "cpu", "native VJP shape/dtype/device")
                finite(gradient, "native quality VJP")
                raw = media.tensor_words(gradient)
                need(len(raw) == 4 * math.prod(shape), "full block byte count")
                if unused:
                    need(raw == bytes(len(raw)), "unused block exact zero bytes")
                blocks.append({"name": name, "shape": list(shape), "offset": offset, "bytes": len(raw),
                               "sha256": hashlib.sha256(raw).hexdigest(),
                               "source": "structurally_unused_zero" if unused else "returned_tensor"})
                pieces.append(raw)
                offset += len(raw)
            raw = b"".join(pieces)
            need(len(raw) == 3308492, "complete native F32 row")
            item = {"ordinal": ordinal, "context": context, "video_id": packet["video_id"],
                    "modality": mode, "family": family, "dtype": "f32le", "parameter_words": 827123,
                    "blocks": blocks, "native_before_any_F64_conversion": True,
                    "create_graph": False, "allow_unused": True}
            item["file"] = write_gradient(ordinal, raw)
            records.append(item)
            del actual, pieces, raw
        need(all(r["forward_entered"] == r["forward_returned"] == 1
                 and r["backward_entered"] == r["backward_returned"] == 6
                 for r in report["feedback_records"]),
             "each captured feedback reference receives all six shared quality VJPs")
        del outputs
    need(total == dict(initial=8, advance=64, policy=72, head=608, nontext_proxy=456,
                       VJP_entered=48, VJP_returned=48), "complete common quality VJP menu")
    need(model.checkpoint() == (before, layout), "VJP phase leaves retained anchor unchanged")
    all_feedback_records = [r for c in contexts for r in c["feedback_records"]]
    need(len(all_feedback_records) == 48
         and sum(r["backward_returned"] for r in all_feedback_records) == 288,
         "complete 48 captured feedback references and 288 first-order callbacks")
    return {"records": records, "contexts": contexts, "totals": total,
            "feedback_forward_calls": 48, "feedback_backward_calls": 288,
            "original_checkpoint_sha256": ORIGINAL_SHA256,
            "retained_checkpoint_sha256": RETAINED_SHA256,
            "protected_original_receipts": protected_receipts,
            "full_theta_shared": True, "foundation_encoder_calls": 0,
            "original_theta0_radius_still_required": True,
            "actual_science_acceptance_here": False}
