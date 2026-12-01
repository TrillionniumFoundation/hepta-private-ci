"""DRAFT: fixed public weight-only audit; no model, dataset or evaluator import.

The entry adapter is not frozen. Call audit only after the three original files,
the selected author function sources and a declared NumPy runtime are authenticated.
Callbacks persist returned artifacts and enforce the separately frozen budget.
"""
from fractions import Fraction
import hashlib
import json

LAYERS = ("conv1", "conv2", "conv3", "conv4", "fc")
ARMS = ("RTN", "P2_STORED", "DET_CONV", "DET_CONV_FC")
EXPECTED_SHAPES = {"conv1": (8, 3, 3, 3), "conv2": (16, 8, 3, 3),
                   "conv3": (32, 16, 3, 3), "conv4": (48, 32, 3, 3), "fc": (10, 48)}


def array_pin(a):
    raw = a.tobytes(order="C")
    return {"shape": list(a.shape), "dtype": a.dtype.str,
            "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def fraction_record(x):
    return {"numerator": str(x.numerator), "denominator": str(x.denominator)}


def residual_summary(values):
    s = sum(values, Fraction(0))
    return {"sum": fraction_record(s),
            "l1": fraction_record(sum(map(abs, values), Fraction(0))),
            "squared_l2": fraction_record(sum((x*x for x in values), Fraction(0)))}


def all_h_contraction(reference, candidate):
    """Exact all-real-input criterion, not a claim about actual reachable features."""
    if len(reference) != len(candidate) or not reference:
        raise ValueError("same nonempty residual dimension")
    j = next((i for i, x in enumerate(reference) if x), None)
    if j is None:
        return {"proportional": all(x == 0 for x in candidate),
                "contracts_all_real_inputs": all(x == 0 for x in candidate),
                "lambda": None, "reference_zero": True}
    lam = candidate[j] / reference[j]
    proportional = all(y == lam*x for x, y in zip(reference, candidate, strict=True))
    return {"proportional": proportional,
            "contracts_all_real_inputs": proportional and abs(lam) <= 1,
            "lambda": fraction_record(lam) if proportional else None,
            "reference_zero": False}


def validate_layers(np, fl, ql):
    if tuple(fl) != LAYERS or tuple(ql) != LAYERS:
        raise ValueError("fixed five-layer order")
    total = 0
    for name in LAYERS:
        if set(fl[name]) != {"weight", "bias"} or set(ql[name]) != {"q", "scale", "bias"}:
            raise ValueError("exact original layer fields")
        w, q = fl[name]["weight"], ql[name]["q"]
        s, b, fb = ql[name]["scale"], ql[name]["bias"], fl[name]["bias"]
        if w.dtype != np.dtype("float32") or s.dtype != np.dtype("float32") or b.dtype != np.dtype("float32") or fb.dtype != np.dtype("float32"):
            raise ValueError("source-native original F32 arrays")
        if tuple(w.shape) != EXPECTED_SHAPES[name]:
            raise ValueError("fixed author SmallCNN folded weight shape")
        if q.dtype != np.dtype("int32") or q.shape != w.shape:
            raise ValueError("source-native int32 codes and original shape")
        if name == "fc":
            if w.ndim != 2 or not 1 <= w.shape[1] <= 1024:
                raise ValueError("bounded fc rows")
        elif w.ndim != 4 or w.shape[2:] != (3, 3):
            raise ValueError("fixed 3x3 convolution kernels")
        if not 1 <= w.shape[0] <= 1024 or any(d < 1 for d in w.shape):
            raise ValueError("positive bounded dimensions")
        if s.shape != (w.shape[0],) or b.shape != s.shape or fb.shape != s.shape:
            raise ValueError("per-output-channel fields")
        if not all(a.flags.c_contiguous for a in (w, q, s, b, fb)):
            raise ValueError("fixed C-array layout")
        if not all(np.isfinite(a).all() for a in (w, s, b, fb)) or not (s > 0).all():
            raise ValueError("finite F32 and positive scales")
        if not ((q >= -7) & (q <= 7)).all():
            raise ValueError("source int4 symmetric range")
        if b.tobytes() != fb.tobytes():
            raise ValueError("original bias copy")
        total += w.size
    if total != 20280:
        raise ValueError("fixed author weight count")
    return total


def layer_pins(ql):
    return {n: {k: array_pin(v) for k, v in ql[n].items()} for n in LAYERS}


def same_layer_bytes(a, b):
    return all(array_pin(a[n][k]) == array_pin(b[n][k])
               for n in LAYERS for k in a[n])


def protections(parent, candidate, conv_only):
    out = {}
    for name in LAYERS:
        out[name] = {
            "scale_unchanged": array_pin(parent[name]["scale"]) == array_pin(candidate[name]["scale"]),
            "bias_unchanged": array_pin(parent[name]["bias"]) == array_pin(candidate[name]["bias"]),
            "q_unchanged": array_pin(parent[name]["q"]) == array_pin(candidate[name]["q"]),
            "codes_changed": int((parent[name]["q"] != candidate[name]["q"]).sum()),
            "code_l1_change": int(abs(parent[name]["q"] - candidate[name]["q"]).sum()),
        }
    ok = all(v["scale_unchanged"] and v["bias_unchanged"] for v in out.values())
    ok = ok and (not conv_only or out["fc"]["q_unchanged"])
    return {"accepted": ok, "layers": out, "conv_only": conv_only}


def audit(np, fl, q0, stored_reply, author, budget, save, progress):
    """One fixed native reconstruction/replay and exact post-audit.

    save(name, object) must synchronously preserve the full returned object before
    returning. Objects can contain NumPy arrays; the adapter writes raw array bytes
    with their declared dtype/shape plus JSON. It must not print only a digest.
    No arbitrary input changes, fallback, alternate algorithm or accuracy loop.
    """
    if progress:
        raise ValueError("fresh progress required")
    progress.update({"status": "STARTED", "native_rtn_calls_started": 0,
        "native_rtn_calls_returned": 0, "stored_apply_calls_started": 0,
        "stored_apply_calls_returned": 0, "conv_helper_calls_started": 0,
        "conv_helper_calls_returned": 0, "fc_helper_calls_started": 0,
        "fc_helper_calls_returned": 0, "native_dequant_calls_started": 0,
        "native_dequant_calls_returned": 0, "exact_group_arms_completed": 0,
        "exact_residual_coefficients_completed": 0, "candidate_sequence": []})
    budget()
    total = validate_layers(np, fl, q0)
    parent_pins = layer_pins(q0)
    float_pins = {n: {k: array_pin(v) for k, v in fl[n].items()} for n in LAYERS}
    progress["original_weight_count"] = int(total)
    save("ORIGINAL_ARRAY_PINS", {"float": float_pins, "rtn": parent_pins})

    progress["native_rtn_calls_started"] += 1
    reconstructed = author["rtn_quantize"](fl, 4)
    progress["native_rtn_calls_returned"] += 1
    save("RTN_RECONSTRUCTED", reconstructed)
    reconstructed_same = same_layer_bytes(q0, reconstructed)
    progress["original_rtn_all_array_bytes_equal"] = reconstructed_same
    budget()
    if not reconstructed_same:
        raise ValueError("source-native RTN does not reproduce the fixed original bytes")

    blocks = author["chunk_blocks"](stored_reply)
    lines = [line for k in range(1, 12) for line in blocks.get(k, [])]
    if len(lines) > 4096 or any(len(line.encode()) > 4096 for line in lines):
        raise ValueError("bounded original edit lines")
    progress["parsed_chunk_ids"] = sorted(blocks)
    progress["ignored_chunk_ids"] = sorted(set(blocks) - set(range(1, 12)))
    progress["stored_apply_calls_started"] += 1
    p2, edit_report = author["apply_edits"](q0, lines, 4)
    progress["stored_apply_calls_returned"] += 1
    save("P2_RETURNED", {"layers": p2, "edit_report": edit_report})
    validate_layers(np, fl, p2)
    p2_protected = protections(q0, p2, True)
    save("P2_PROTECTIONS", p2_protected)
    budget()
    if not p2_protected["accepted"]:
        raise ValueError("fixed P2 conv-code-only scope not satisfied")

    # Call the unchanged author's complete functions, including their original
    # per-layer/per-group allocation and sum order. Only complete returned helper
    # objects are observable here; internal iterations/unreturned arrays are not.
    budget()
    progress["conv_helper_calls_started"] += 1
    conv = author["kernel_balance"](fl, q0, LAYERS[:-1], 4)
    progress["conv_helper_calls_returned"] += 1
    save("DET_CONV_RETURNED", conv)
    budget()
    progress["fc_helper_calls_started"] += 1
    conv_fc = author["fc_row_balance"](fl, conv, 4)
    progress["fc_helper_calls_returned"] += 1
    save("DET_CONV_FC_RETURNED", conv_fc)
    budget()

    candidates = {"RTN": q0, "P2_STORED": p2, "DET_CONV": conv, "DET_CONV_FC": conv_fc}
    dequantized = {}
    for arm in ARMS:
        candidate = candidates[arm]
        save("CANDIDATE_" + arm, candidate)
        progress["candidate_sequence"].append(arm)
        validate_layers(np, fl, candidate)
        protection = protections(q0, candidate, arm != "DET_CONV_FC")
        save("PROTECTION_" + arm, protection)
        if not protection["accepted"]:
            raise ValueError("frozen unchanged scale/bias/fc boundary")
        progress["native_dequant_calls_started"] += 1
        dequantized[arm] = author["dequantize"](candidate)
        progress["native_dequant_calls_returned"] += 1
        save("NATIVE_DEQUANTIZED_" + arm, dequantized[arm])
        if not all(np.isfinite(dequantized[arm][n]["weight"]).all() for n in LAYERS):
            raise ValueError("native dequantized finite gate")
        budget()

    def exact_group(name, group, arm):
        w = fl[name]["weight"]
        if name == "fc":
            row, wi = group, w[group]
            qi = candidates[arm][name]["q"][group]
            deq = dequantized[arm][name]["weight"][group]
        else:
            row, channel = divmod(group, w.shape[1])
            wi = w[row, channel].reshape(-1)
            qi = candidates[arm][name]["q"][row, channel].reshape(-1)
            deq = dequantized[arm][name]["weight"][row, channel].reshape(-1)
        scale = Fraction.from_float(float(candidates[arm][name]["scale"][row]))
        wf = [Fraction.from_float(float(x)) for x in wi]
        ideal = [int(q)*scale-x for q, x in zip(qi, wf, strict=True)]
        native = [Fraction.from_float(float(q))-x for q, x in zip(deq, wf, strict=True)]
        progress["exact_residual_coefficients_completed"] += 2*len(wf)
        return ideal, native

    for name in LAYERS:
        w = fl[name]["weight"]
        groups = len(w) if name == "fc" else w.shape[0]*w.shape[1]
        for g in range(groups):
            budget()
            reference = None
            for arm in ARMS:
                ideal, native = exact_group(name, g, arm)
                if arm == "RTN":
                    reference = (ideal, native)
                record = {"layer": name, "group": g, "arm": arm,
                    "ideal_q_times_scale_minus_w": residual_summary(ideal),
                    "native_F32_dequantized_minus_w": residual_summary(native),
                    "ideal_all_h_relative_to_RTN": all_h_contraction(reference[0], ideal),
                    "native_all_h_relative_to_RTN": all_h_contraction(reference[1], native),
                    "ideal_residual_coefficients": [fraction_record(x) for x in ideal],
                    "native_residual_coefficients": [fraction_record(x) for x in native]}
                save("EXACT_" + name + "_" + str(g) + "_" + arm, record)
                progress["exact_group_arms_completed"] += 1
            budget()
    if layer_pins(q0) != parent_pins or {n: {k: array_pin(v) for k, v in fl[n].items()} for n in LAYERS} != float_pins:
        raise ValueError("original arrays changed")
    progress["all_original_arrays_unchanged"] = True
    census = {"native_rtn_calls_started": 1, "native_rtn_calls_returned": 1,
        "stored_apply_calls_started": 1, "stored_apply_calls_returned": 1,
        "conv_helper_calls_started": 1, "conv_helper_calls_returned": 1,
        "fc_helper_calls_started": 1, "fc_helper_calls_returned": 1,
        "native_dequant_calls_started": 4, "native_dequant_calls_returned": 4,
        "exact_group_arms_completed": 8840, "exact_residual_coefficients_completed": 162240}
    if any(progress[k] != v for k, v in census.items()):
        raise ValueError("fixed complete source-derived census")
    progress["groups_implied_by_completed_native_helpers"] = {"conv": 2200, "fc": 10}
    progress["native_internal_iteration_or_primitive_counts_measured"] = False
    budget()
    progress["status"] = "COMPLETE_WEIGHT_ONLY_AUDIT"
    return {"status": progress["status"], "census": dict(progress),
        "accuracy_measured": False, "model_forwards": 0, "dataset_reads": 0,
        "new_writer_calls": 0, "training": 0,
        "scope": "Original source-native arrays plus exact post-audit; no empirical classifier or Hepta/NDU claim."}
