"""One fixed, after-only geometric diagnostic; no model, optimizer or edits."""
from pathlib import Path
from fractions import Fraction
import ast
import hashlib
import json
import os
import resource
import signal
import struct
import sys
import time

HERE = Path(__file__).resolve().parent
START, CPU = time.monotonic(), time.process_time()
F = 1 << 149


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def wire(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2,
                       allow_nan=False) + "\n").encode()


def rational(n, d=1):
    q = Fraction(n, d)
    return {"numerator": str(q.numerator), "denominator": str(q.denominator),
            "display": float(q)}


def integers(raw, count):
    assert len(raw) == count * 4
    result = []
    for (word,) in struct.iter_unpack("<I", raw):
        exponent, mantissa = (word >> 23) & 255, word & ((1 << 23) - 1)
        assert exponent != 255, "nonfinite original F32 word"
        magnitude = mantissa if exponent == 0 else ((1 << 23) + mantissa) << (exponent - 1)
        result.append(-magnitude if word >> 31 else magnitude)
    return result


def expired(*unused):
    raise TimeoutError("fixed ten-second local diagnostic limit")


def run(protocol_hash):
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CPU, (4, 5))
    resource.setrlimit(resource.RLIMIT_AS, (128 * 1024**2,) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (1024**2,) * 2)
    resource.setrlimit(resource.RLIMIT_NOFILE, (64,) * 2)
    if hasattr(os, "sched_getaffinity"):
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    os.nice(max(0, 15 - os.nice(0)))
    signal.signal(signal.SIGALRM, expired)
    signal.alarm(10)
    protocol_raw = (HERE / "PROTOCOL_FROZEN.json").read_bytes()
    assert pin(protocol_raw)["sha256"] == protocol_hash
    protocol = json.loads(protocol_raw)
    assert pin(Path(__file__).read_bytes()) == protocol["source"]
    assert pin(Path(sys.executable).resolve().read_bytes()) == protocol["python"]
    assert protocol["supports"] == [64, 256]
    assert protocol["ordinals"] == list(range(32, 72))
    inputs = {name: (HERE / "inputs" / name).read_bytes() for name in protocol["inputs"]}
    assert sum(map(len, inputs.values())) <= 1024**2
    for name, raw in inputs.items():
        assert pin(raw) == protocol["inputs"][name], name
    assert inputs["base_act_head_2.f32le"] == inputs["parent_act_head_2.f32le"]
    profile_nodes = [n for n in ast.parse(inputs["model_source.py"]).body
                     if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "PROFILE" for t in n.targets)]
    assert len(profile_nodes) == 1
    profile = ast.literal_eval(profile_nodes[0].value)
    scale = Fraction.from_float(profile["per_layer_relative_limit"])
    assert (scale.numerator, scale.denominator) == (5764607523034235, 1152921504606846976)
    assert rational(scale.numerator, scale.denominator) == protocol["relative_radius_exact"]
    started = json.loads(inputs["capture_started.json"])
    manifest = json.loads(inputs["capture_manifest.json"])
    head = json.loads(inputs["head_manifest.json"])
    assert manifest["status"] == "CAPTURE_COMPLETE_NOT_REPAIR"
    assert manifest["complete_row_receipts"] == 72
    records = {r["name"]: r for r in manifest["records"]}
    assert len(records) == 937
    assert started["binding"]["adapter_sha256"] == pin(inputs["current_adapter.safetensors"])["sha256"]
    assert started["binding"]["base_id"] == head["base_id"]
    assert head["act_head_2_editable_columns"] == 64 and head["act_head_2_snapshot_columns"] == 256
    rows = json.loads(inputs["ACT40_rows.private.json"])
    assert len(rows) == 40 and [r["ordinal"] for r in rows] == protocol["ordinals"]
    frames, offset = inputs["ACT40_original_receipts.frames"], 0
    for index, row in enumerate(rows):
        size = int.from_bytes(frames[offset:offset+4], "little")
        receipt = frames[offset+4:offset+4+size]
        offset += 4 + size
        assert len(receipt) == size and pin(receipt) == row["receipt"]
        r = json.loads(receipt)
        assert r["index"] == row["ordinal"] and r["kind"] == "ACT"
        assert r["batch_rows"] == 1 and r["forward_mode"] == "EVAL_NO_GRAD"
        assert type(r["parent_correct"]) is bool and r["parent_correct"] == row["parent_correct"]
        assert row["target"] == (0 if r["parent_correct"] else 1)
        assert row["group"] == "ACT_protection40"
        assert r["input_id"] == row["input_id"] and r["row_id"] == row["row_id"]
        assert started["binding"]["ordered_rows"][row["ordinal"]] == {k: r[k] for k in ("input_id", "kind", "row_id")}
        original = records[f'{row["ordinal"]:03d}_receipt.json']
        assert row["receipt"] == {k: original[k] for k in ("bytes", "sha256")}
        for key, file_name, row_size in (("act2_input", "ACT40_hidden256.f32le", 1024),
                                         ("action_logits", "ACT40_logits2.f32le", 8)):
            raw = inputs[file_name][index*row_size:(index+1)*row_size]
            assert pin(raw) == row[key] == {k: r["tensors"][key][k] for k in ("bytes", "sha256")}
    assert offset == len(frames)
    weights = integers(inputs["parent_act_head_2.f32le"], 512)
    biases = integers(inputs["bias_act_head_2.f32le"], 2)
    hidden = integers(inputs["ACT40_hidden256.f32le"], 10240)
    captured = integers(inputs["ACT40_logits2.f32le"], 80)
    norm_numerator = sum(w*w for w in weights)
    assert norm_numerator > 0
    radius_squared = Fraction(scale.numerator**2 * norm_numerator,
                              scale.denominator**2 * F**2)
    comparison_rows = []
    for index, row in enumerate(rows):
        z = hidden[index*256:(index+1)*256]
        target = row["target"]
        # The center is the original actual parent effective weight, not the
        # current adapter. Upstream z is the retained latest-adapter hidden.
        margin = (biases[target] - biases[1-target]) * F
        margin += sum((weights[target*256+j] - weights[(1-target)*256+j])*z[j] for j in range(256))
        anchor_class = target if (margin > 0 or (margin == 0 and target == 0)) else 1-target
        live0, live1 = captured[2*index:2*index+2]
        captured_class = 0 if live0 >= live1 else 1
        entry = {"ordinal": row["ordinal"], "target": target,
                 "anchor_real_class_at_saved_hidden": anchor_class,
                 "captured_original_action_class": captured_class,
                 "anchor_target_margin": rational(margin, F**2),
                 "captured_original_target_margin": rational((live0-live1) if target == 0 else (live1-live0), F),
                 "supports": {}}
        for support in protocol["supports"]:
            feature_squared = sum(v*v for v in z[:support])
            lhs = scale.denominator**2 * margin**2
            rhs = 2 * scale.numerator**2 * norm_numerator * feature_squared
            strict_separation = margin < 0 and lhs > rhs
            exact_boundary = margin < 0 and lhs == rhs
            invariant_wrong_tie = margin == 0 and target == 1 and feature_squared == 0
            if strict_separation:
                status = "STRICTLY_NEGATIVE_FOR_EVERY_IDEAL_CANDIDATE_IN_BALL"
            elif invariant_wrong_tie or (exact_boundary and target == 1):
                status = "FIRST_INDEX_TIE_RULE_PREVENTS_TARGET"
            elif anchor_class == target:
                status = "ANCHOR_ALREADY_CORRECT_IN_REAL_ARITHMETIC"
            else:
                status = "SINGLE_ROW_RADIUS_NOT_EXCLUDED_JOINT_FEASIBILITY_UNKNOWN"
            required_ratio = None
            if margin < 0 and feature_squared > 0:
                required_ratio = rational(margin**2, 2*feature_squared*norm_numerator)
            entry["supports"][str(support)] = {
                "feature_norm_squared": rational(feature_squared, F**2),
                "maximum_margin_improvement_squared": rational(rhs, scale.denominator**2 * F**4),
                "negative_margin_squared_minus_bound_squared": rational(lhs-rhs, scale.denominator**2 * F**4),
                "minimum_relative_radius_squared_to_reach_zero": required_ratio,
                "zero_feature": feature_squared == 0,
                "strict_negative_separation": strict_separation,
                "exact_boundary_at_zero": exact_boundary,
                "status": status,
                "ideal_single_row_classification_impossible": strict_separation or invariant_wrong_tie or (exact_boundary and target == 1)}
        comparison_rows.append(entry)
    counts = {"rows": 40,
              "target_ACT0": sum(r["target"] == 0 for r in comparison_rows),
              "target_ESCALATE1": sum(r["target"] == 1 for r in comparison_rows),
              "anchor_real_correct": sum(r["anchor_real_class_at_saved_hidden"] == r["target"] for r in comparison_rows),
              "captured_original_correct": sum(r["captured_original_action_class"] == r["target"] for r in comparison_rows),
              "anchor_captured_class_disagreement": sum(r["anchor_real_class_at_saved_hidden"] != r["captured_original_action_class"] for r in comparison_rows)}
    for support in protocol["supports"]:
        counts[f"support{support}"] = {
            "strict_negative_separation": sum(r["supports"][str(support)]["strict_negative_separation"] for r in comparison_rows),
            "ideal_single_row_impossible": sum(r["supports"][str(support)]["ideal_single_row_classification_impossible"] for r in comparison_rows),
            "captured_wrong_and_ideal_single_row_impossible": sum(r["captured_original_action_class"] != r["target"] and r["supports"][str(support)]["ideal_single_row_classification_impossible"] for r in comparison_rows)}
    for name, identity in protocol["inputs"].items():
        assert pin((HERE / "inputs" / name).read_bytes()) == identity
    out = HERE / "actual_radius_v1"
    out.mkdir(mode=0o700, exist_ok=False)
    rows_raw = wire({"schema": "wsp.ACT40.exact-radius-row-witness.v1", "rows": comparison_rows})
    assert len(rows_raw) < 1024**2
    with (out / "PER_ROW.json").open("xb") as stream:
        stream.write(rows_raw); stream.flush(); os.fsync(stream.fileno())
    result = {"schema": "wsp.ACT40.exact-radius-diagnostic.v1", "status": "COMPLETED",
              "protocol": pin(protocol_raw), "source": protocol["source"],
              "input_files": protocol["inputs"], "input_bytes_unchanged": True,
              "capture_current_adapter_sha256": started["binding"]["adapter_sha256"],
              "parent_anchor_equals_base_bytes": True, "counts": counts,
              "parent_full_2_by_256_norm_squared": rational(norm_numerator, F**2),
              "relative_radius_exact": protocol["relative_radius_exact"],
              "layer_radius_squared": rational(radius_squared.numerator, radius_squared.denominator),
              "row_witness": pin(rows_raw),
              "decision_arithmetic": "Exact integers and rationals from finite F32 words; displays only use floating point.",
              "center_and_scope": "Original parent/base effective ACT2 weight; latest saved hidden is fixed; no current-anchor substitution.",
              "support256_is_relaxation_only": True,
              "other_global_and_protection_constraints_relaxed": True,
              "calls": {"new_model_forward": 0, "optimizer": 0, "gradient": 0,
                        "new_candidate": 0, "parameter_write": 0, "GPU": 0,
                        "F32_words_decoded": 10834, "exact_margin_dot_terms": 10240,
                        "single_row_support_checks": 80},
              "machine_F32_impossibility_claimed": False,
              "joint_feasibility_claimed": False, "new_holdout_claimed": False,
              "trading_permission_or_market_quality_claimed": False,
              "measurement_through_before_result_serialization": {
                  "CPU_seconds": time.process_time()-CPU, "wall_seconds": time.monotonic()-START,
                  "peak_RSS_KiB": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}}
    raw = wire(result)
    with (out / "RESULT.json").open("xb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    assert (out / "RESULT.json").read_bytes() == raw and (out / "PER_ROW.json").read_bytes() == rows_raw
    assert time.process_time()-CPU < 4 and time.monotonic()-START < 10
    print(json.dumps({"complete": True, "result": pin(raw), "row_witness": pin(rows_raw),
                      "counts": counts, "CPU_seconds_through_readback": time.process_time()-CPU,
                      "wall_seconds_through_readback": time.monotonic()-START}), flush=True)
    signal.alarm(0)


if __name__ == "__main__":
    assert len(sys.argv) == 2
    run(sys.argv[1])
