"""Finite train-only quality proxy. Prepared statically; ROOT alone executes.
Original model/codecs/tree are unchanged. This is not the derivative of actual
serialized codec/Hamilton evaluation. All quality VJPs share one complete theta.
"""
import hashlib
import math
import struct
import torch
import neural_media_model as media
import shared_ndu_step as oldstep

MODALITIES = (1, 2, 3)
FAMILIES = ("continuous_q", "legacy_cell")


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


def quality_graph(model, packet, anchor, check, progress):
    groups, observations = oldstep.public_skeleton(anchor)
    need(anchor["all_text_quality_one"] is True, "actual anchor text equals target")
    counts = anchor["legacy_leaf_counts"]
    need(len(counts) == 73 and all(type(v) is int and v > 0 for v in counts)
         and sum(counts) == 1024, "complete positive original Hamilton leaf counts")
    counters = dict(initial=0, advance=0, policy=0, head=0, nontext_proxy=0,
                    text_head_commitments=0, head_commitments=0, node_commitments=0)
    progress["current_proxy_counters"] = counters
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
            return torch.ones((), dtype=torch.float64, device="cpu")
        counters["nontext_proxy"] += 1
        return aligned_quality(mode, raw, packet["targets"][mode])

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

    initial = [emission(h0, m, 0) for m in range(4)]
    q0 = policy(h0, 2, 0)
    rows, masses = [torch.stack(initial)], [q0[4]]
    for n in range(8):
        action, sigma = n // 2, (-1 if n % 2 == 0 else 1)
        current = list(initial)
        current[action] = emission(h0, action, sigma)
        check()
        observation = h0.new_tensor(observations[n])
        h1 = model.advance(h0, action, observation, 1, packet["mask"])
        counters["advance"] += 1
        q1 = policy(h1, 1, 1 + n)
        reach = q0[action] / 2
        rows.append(torch.stack(current))
        masses.append(reach * q1[4])
        for second in range(4):
            for innovation in (-1, 1):
                changed = list(current)
                changed[second] = emission(h1, second, innovation)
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
    outputs = tuple(value[m] for m in MODALITIES for value in (cq, lq))
    need(len(outputs) == 6 and all(v.requires_grad for v in outputs), "six quality scalars")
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
        "frozen_actual_feedback": True, "feedback_derivative_included": False,
        "serialized_objective_exact_gradient": False, "new_NDU_inverse_calls": 0,
    }
    return outputs, report


def collect_native_gradients(model, packets, anchors, write_gradient, check, progress):
    oldstep.admit_training_packets(packets)
    need(len(anchors) == 8 and len({a["root_key"] for a in anchors}) == 8, "eight actual roots")
    parameters = tuple(model.weights[name] for name, _ in media.SHAPES)
    need(len(parameters) == 16 and sum(p.numel() for p in parameters) == media.PARAMETERS == 827123
         and all(p.requires_grad and p.dtype == torch.float32 and p.device.type == "cpu"
                 for p in parameters), "whole shared trainable F32 theta")
    before, layout = model.checkpoint()
    need(hashlib.sha256(before).hexdigest() == oldstep.BASELINE_SHA256, "same original baseline")
    records, contexts = [], []
    total = dict(initial=0, advance=0, policy=0, head=0, nontext_proxy=0,
                 VJP_entered=0, VJP_returned=0)
    progress["gradient_records"], progress["proxy_contexts"], progress["proxy_totals"] = records, contexts, total
    for context, (packet, anchor) in enumerate(zip(packets, anchors)):
        progress.update(stage="quality_proxy", context=context)
        outputs, report = quality_graph(model, packet, anchor, check, progress)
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
        del outputs
    need(total == dict(initial=8, advance=64, policy=72, head=608, nontext_proxy=456,
                       VJP_entered=48, VJP_returned=48), "complete common quality VJP menu")
    need(model.checkpoint() == (before, layout), "VJP phase leaves baseline unchanged")
    return {"records": records, "contexts": contexts, "totals": total,
            "full_theta_shared": True, "foundation_encoder_calls": 0,
            "actual_science_acceptance_here": False}
