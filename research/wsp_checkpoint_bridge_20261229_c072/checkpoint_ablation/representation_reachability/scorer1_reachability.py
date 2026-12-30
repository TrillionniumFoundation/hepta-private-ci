"""Replay frozen PRICE caches and bound parent-referenced adapter reachability.
No weight mutation, encoder execution, ACT evaluation or holdout claim.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import struct
import time


def need(value, message):
    if not value:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text())


def write_json(path, value):
    with Path(path).open("x") as handle:
        json.dump(value, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")


def stable_hash(path):
    path = Path(path)
    before = path.stat()
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(1 << 20):
            digest.update(chunk)
    after = path.stat()
    need((before.st_ino, before.st_size, before.st_mtime_ns) ==
         (after.st_ino, after.st_size, after.st_mtime_ns), "SOURCE_CHANGED_DURING_HASH")
    return digest.hexdigest()


def parse_tensor_ranges(raw):
    need(len(raw) >= 8, "HEADER_REQUIRED")
    length = struct.unpack("<Q", raw[:8])[0]
    need(0 < length <= 65536 and length + 8 <= len(raw), "HEADER_BOUND")
    header = json.loads(raw[8:8 + length])
    ranges = {}
    cursor = 0
    for name, item in sorted(header.items(), key=lambda x: x[1]["data_offsets"][0]):
        lo, hi = item["data_offsets"]
        need(item["dtype"] == "F32" and lo == cursor and
             hi - lo == math.prod(item["shape"]) * 4, "F32_CONTIGUOUS_LAYOUT")
        ranges[name] = (8 + length + lo, 8 + length + hi, item["shape"])
        cursor = hi
    need(cursor + 8 + length == len(raw), "COMPLETE_PAYLOAD")
    return ranges


def run(args):
    import numpy as np
    started = time.perf_counter()
    cpu_started = time.process_time()
    root = args.learning_root
    output = args.output
    output.mkdir(parents=True, exist_ok=False)
    cap = root / "wsp-feature-capture-20261205-30796-v1/capture-v1"
    worker = cap / "worker"
    inputs_path = root / "wsp-readout-head-20261205-30796-v1/inputs/CPU_INPUTS.json"
    inputs = read_json(inputs_path)
    features_raw = (worker / "FEATURES.json").read_bytes()
    need(sha(features_raw) == inputs["captured_features"]["sha256"], "FEATURE_MANIFEST_HASH")
    features = json.loads(features_raw)
    job = read_json(cap / "ORIGINAL_JOB.json")
    original = Path(job["output_directory"]) / "adapter.safetensors"
    raw = original.read_bytes()
    need(sha(raw) == "94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0", "LATEST_CHILD_IDENTITY")
    manifest_raw = original.with_name("candidate.json").read_bytes()
    manifest = json.loads(manifest_raw)
    need(sha(manifest_raw) == "4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9", "CANDIDATE_MANIFEST_IDENTITY")
    need(manifest["adapter_sha256"] == sha(raw), "MANIFEST_ADAPTER_BINDING")
    ranges = parse_tensor_ranges(raw)
    binding = read_json(args.binding_audit)
    need(binding["status"] == "PASS_BINDING_ONLY", "SUPPLEMENTAL_BINDING_AUDIT_REQUIRED")
    need(all(item["passed"] for item in binding["checks"]), "AUDIT_CHECKS_PASSED")
    need(binding["hashes"]["child_adapter"] == sha(raw) and binding["hashes"]["feature_manifest"] == sha(features_raw), "AUDIT_INPUTS_MATCH")
    need(binding["hashes"]["child_manifest"] == sha(manifest_raw) and
         binding["hashes"]["cpu_inputs"] == sha(inputs_path.read_bytes()) and
         binding["hashes"]["original_job"] == sha((cap/"ORIGINAL_JOB.json").read_bytes()), "AUDIT_IDENTITY_CHAIN")
    target_name = "model.scorer.3.A"
    lo, hi, shape = ranges[target_name]
    need(shape == [1, 768], "READOUT_SHAPE")
    hashes = {"candidate_manifest": sha(manifest_raw), "candidate_adapter": sha(raw),
              "feature_manifest": sha(features_raw), "cpu_inputs": sha(inputs_path.read_bytes())}

    def captured(entry):
        path = worker / Path(entry["path"]).name
        value = path.read_bytes()
        need(len(value) == entry["bytes"] and sha(value) == entry["sha256"], "CAPTURE_BYTES_CHANGED")
        hashes[path.name] = sha(value)
        array = np.frombuffer(value, dtype="<f4").copy().reshape(entry["shape"])
        need(np.isfinite(array).all(), "FINITE_CAPTURE")
        return array

    tensors = features["child_scorer_tensors"]
    a = captured(tensors["3.A"]).reshape(-1)
    b = captured(tensors["3.B"]).reshape(())
    base = captured(tensors["3.base.weight"]).reshape(-1)
    bias = captured(tensors["3.base.bias"]).reshape(())
    captured_effective = captured(tensors["scorer.3.effective_f32"]).reshape(-1)
    need(raw[lo:hi] == a.tobytes(), "ACTUAL_ADAPTER_A_CAPTURE_MATCH")
    blo, bhi, _ = ranges["model.scorer.3.B"]
    need(raw[blo:bhi] == b.tobytes() and abs(float(b)) > 1e-12, "ACTUAL_NONZERO_B_CAPTURE_MATCH")
    h = np.concatenate([captured(r["child_scorer_3_input"]) for r in features["rows"]], axis=0)
    captured_logits = np.concatenate([captured(r["child_logits"]) for r in features["rows"]], axis=0)
    need(h.shape == (32, 7, 768) and captured_logits.shape == (32, 7), "FIXED_CAPTURE_SHAPES")
    targets = inputs["targets"]
    need(all(row["training_row_id"] == target["training_row_id"] for row, target in zip(features["rows"], targets)), "ROW_ID_ORDER")
    y = np.array([x["target_class"] for x in targets], dtype=np.int64)
    need(np.all((0 <= y) & (y < 7)), "CLASS_INDEX")
    receipt_by_id = {r["training_row_id"]: r for r in manifest["final_price_raw_forward_receipts"]}
    anchors = np.array([receipt_by_id[r["training_row_id"]]["anchor_ms"] for r in targets])
    chronological = np.argsort(anchors, kind="stable")
    need(len(set(anchors.tolist())) == 32, "UNIQUE_ANCHORS")
    base_manifest = read_json(Path(job["base_directory"]) / "base-manifest.json")
    base_file = Path(job["base_directory"]) / "model.safetensors"
    base_sha = binding["base_model_digest_from_92_arm_verified_read"]
    need(base_sha == base_manifest["files"]["model.safetensors"]["sha256"], "BASE_CHECKPOINT_SHA")
    hashes["base_model"] = base_sha
    need(binding["base_model_digest_from_92_arm_verified_read"] == base_sha, "AUDIT_BASE_MODEL_MATCH")

    def forward(new_a):
        # Keep the two linear branches separate; do not silently replace LoRA
        # by a merged dot product. This is still a NumPy CPU replay.
        first = np.matmul(h, base) + bias
        second = np.matmul(h, new_a) * b
        return np.asarray(first + second, dtype=np.float32)

    baseline = forward(a)
    max_error = float(np.max(np.abs(baseline.astype(float) - captured_logits.astype(float))))
    need(max_error <= 2e-5, "CPU_BASELINE_ERROR_EXCEEDS_DECLARED_TOLERANCE")
    need(np.array_equal(baseline.argmax(1), captured_logits.argmax(1)), "CPU_BASELINE_ARGMAX_MISMATCH")
    w = np.asarray(base + b * a, dtype=np.float32)
    need(np.array_equal(w, captured_effective), "CAPTURED_EFFECTIVE_WEIGHT_MATCH")
    # The production norm limits refer to the historical parent, not to the
    # already-trained child. Budget the remaining head displacement inside
    # that original ball; a new ball around the child would loosen the gate.
    parent_tensors = features["parent_scorer_tensors"]
    parent_w = captured(parent_tensors["scorer.3.effective_f32"]).reshape(-1).astype(float)
    parent_w1 = captured(parent_tensors["scorer.1.effective_f32"]).astype(float)
    child_w1 = captured(tensors["scorer.1.effective_f32"]).astype(float)
    with base_file.open("rb") as handle:
        n = struct.unpack("<Q", handle.read(8))[0]
        base_header = json.loads(handle.read(n))
        entry = base_header["act_head.2.weight"]
        need(entry["dtype"] == "F16" and entry["shape"] == [2, 256], "ACT_BASE_SHAPE")
        handle.seek(8 + n + entry["data_offsets"][0])
        act_bytes = handle.read(1024)
        need(sha(act_bytes) == binding["hashes"]["base_tensor_act_head.2.weight"], "AUDITED_ACT_BASE_BYTES")
        act_base = np.frombuffer(act_bytes, dtype="<f2").astype(np.float32).reshape(2, 256)
    alo, ahi, ashape = ranges["model.act_head.2.A"]
    clo, chi, cshape = ranges["model.act_head.2.B"]
    act_a = np.frombuffer(raw[alo:ahi], dtype="<f4").reshape(ashape)
    act_b = np.frombuffer(raw[clo:chi], dtype="<f4").reshape(cshape)
    act_child = act_base.copy()
    act_child[:, :64] += act_b @ act_a
    fixed_displacement_squared = float(np.sum((child_w1 - parent_w1) ** 2) +
                                       np.sum((act_child.astype(float) - act_base.astype(float)) ** 2))
    parent_global_squared = float(np.sum(parent_w1 ** 2) + np.sum(parent_w ** 2) +
                                  np.sum(act_base.astype(float) ** 2))
    global_squared_limit = 0.0025 ** 2 * parent_global_squared
    need(global_squared_limit >= fixed_displacement_squared, "FIXED_LAYERS_OVER_GLOBAL_BUDGET")
    head_profile_radius = 0.005 * float(np.linalg.norm(parent_w))
    head_global_radius = math.sqrt(global_squared_limit - fixed_displacement_squared)
    original_head_radius = min(head_profile_radius, head_global_radius)
    already_used = float(np.linalg.norm(w.astype(float) - parent_w))
    need(already_used < original_head_radius, "NO_REMAINING_PARENT_REFERENCED_HEAD_BUDGET")
    full_radius = original_head_radius - already_used
    radius = 0.99 * full_radius
    h64 = h.astype(np.float64)
    hc = h64 - h64.mean(axis=1, keepdims=True)
    original_centered = baseline.astype(float) - baseline.astype(float).mean(axis=1, keepdims=True)
    desired = np.eye(7, dtype=float)[y] - 1.0 / 7.0
    residual = desired - original_centered
    declared_raw = args.protocol.read_bytes()
    need(sha(declared_raw) == "c72ca4abe0a5ab8f142535375b2c4dccc31265133aa590a35d85a0f066fa118b", "DECLARED_PROTOCOL_PIN")
    protocol = json.loads(declared_raw)
    write_json(output/"PROTOCOL.public.json", protocol)
    hashes["declared_protocol"] = sha(declared_raw)
    hashes["executed_source"] = stable_hash(Path(__file__))
    x = np.concatenate([captured(row["scorer_1_input_after_frozen_layernorm"]) for row in features["rows"]], axis=0)
    need(x.shape == (32, 7, 768), "H1_SHAPE")
    x64 = x.astype(float)
    selected = np.array(manifest["profile"]["targets"]["scorer.1"]["rows"], dtype=int)
    need(len(selected) == len(set(selected.tolist())) == 4 and np.all((0 <= selected) & (selected < 768)), "FOUR_BOUND_ROWS")
    weight1 = captured(tensors["1.base.weight"])
    bias1 = captured(tensors["1.base.bias"])
    factors = {}
    for name, spec in (("child", tensors), ("parent", parent_tensors)):
        factors[name] = {k: captured(spec[k]) for k in ("1.A", "1.B", "3.A", "3.B")}

    def gelu64(value):
        values = np.asarray(value, dtype=np.float64)
        erf = np.fromiter((math.erf(float(v)/math.sqrt(2)) for v in values.reshape(-1)), dtype=np.float64, count=values.size).reshape(values.shape)
        return 0.5*values*(1+erf)

    base_pre = np.asarray(np.matmul(x, weight1.T)+bias1, dtype=np.float32)
    baseline_checks = {}
    actual_h3 = {}
    reconstructed_h3 = {}
    for name, spec in (("child", tensors), ("parent", parent_tensors)):
        fac = factors[name]
        pre = base_pre.copy()
        pre[..., selected] += np.matmul(np.matmul(x, fac["1.A"].T), fac["1.B"].T)
        reconstructed_h3[name] = np.asarray(gelu64(pre), dtype=np.float32)
        hh = reconstructed_h3[name]
        logits = np.asarray(np.matmul(hh, base)+bias+np.matmul(hh, fac["3.A"].reshape(-1))*fac["3.B"].reshape(()), dtype=np.float32)
        actual_h3[name] = np.concatenate([captured(row[name+"_scorer_3_input"]) for row in features["rows"]], axis=0)
        actual_logits = np.concatenate([captured(row[name+"_logits"]) for row in features["rows"]], axis=0)
        h3_error = float(np.max(np.abs(hh.astype(float)-actual_h3[name].astype(float))))
        logit_error = float(np.max(np.abs(logits.astype(float)-actual_logits.astype(float))))
        argmax_matches = int(np.sum(logits.argmax(1) == actual_logits.argmax(1)))
        baseline_checks[name] = {"max_abs_h3_error": h3_error, "max_abs_logit_error": logit_error,
                                 "argmax_matches": argmax_matches, "captured_h3_shape": list(hh.shape),
                                 "passed": h3_error <= protocol["baseline_h3_absolute_tolerance"] and
                                 logit_error <= protocol["baseline_logit_absolute_tolerance"] and argmax_matches == 32}
    baseline_pass = all(row["passed"] for row in baseline_checks.values())
    result = {"schema": "hepta.actual-laya-scorer1-reachability.result.v1", "baseline": baseline_checks,
              "baseline_passed": baseline_pass, "input_hashes": hashes,
              "selected_W1_rows": selected.tolist(), "full_base_checkpoint_rehashed_this_run": False,
              "base_read_scope": "Previously verified full-base digest; only audited ACT base tensor bytes reread",
              "CPU_linear_scope": "Nested F32 branches, complete scorer.1->GELU->scorer.3",
              "GELU_scope": "F64 math.erf then F32 cast; observed replay tolerance, not native bit identity",
              "all_rows_historical_TRAIN_and_selection_exposed": True,
              "new_observations": 0, "full_model_forwards": 0, "encoder_forwards": 0, "GPU_calls": 0,
              "weights_edited": False, "ACT_evaluated": False, "NDU_or_return_improvement_proved": False,
              "native_F32_reachability_bound_proved": False}
    if not baseline_pass:
        result["status"] = "REJECTED_BASELINE_REPLAY"
        result["wall_seconds"] = time.perf_counter()-started
        write_json(output/"RESULT.public.json", result)
        print(json.dumps({"status": result["status"], "baseline": baseline_checks}))
        return
    changed_rows = np.flatnonzero(np.any(child_w1 != parent_w1, axis=1))
    need(set(changed_rows.tolist()) <= set(selected.tolist()), "W1_CHANGED_SUPPORT_BOUND")
    parent_pre_real = np.matmul(x64, parent_w1.T)+bias1.astype(float)
    parent_h3_real = gelu64(parent_pre_real)
    act_spend = float(np.sum((act_child.astype(float)-act_base.astype(float))**2))
    joint_global_squared = global_squared_limit-act_spend
    need(joint_global_squared > 0, "FIXED_ACT_EXHAUSTS_GLOBAL_BUDGET")
    head_child_spend = float(np.sum((w.astype(float)-parent_w)**2))
    need(joint_global_squared >= head_child_spend, "FIXED_CHILD_HEAD_EXHAUSTS_GLOBAL_BUDGET")
    radius1_layer = 0.005*float(np.linalg.norm(parent_w1))
    radius1_joint = min(radius1_layer, math.sqrt(joint_global_squared))
    radius3_joint = min(head_profile_radius, math.sqrt(joint_global_squared))
    radius1_head_fixed = min(radius1_layer, math.sqrt(joint_global_squared-head_child_spend))
    l1 = protocol["gelu_global_lipschitz"]
    l2 = protocol["gelu_derivative_global_lipschitz"]
    child_head_selected_norm = float(np.linalg.norm(w[selected].astype(float)))
    parent_head_selected_norm = float(np.linalg.norm(parent_w[selected]))
    predictions = baseline.argmax(1)
    rows = []
    for i in range(32):
        j, true = int(predictions[i]), int(y[i])
        if j == true:
            continue
        xj, xy = x64[i,j], x64[i,true]
        nxj, nxy = float(np.linalg.norm(xj)), float(np.linalg.norm(xy))
        difference = float(np.linalg.norm(xj-xy))
        pre_difference = float(np.max(np.abs(parent_pre_real[i,j,selected]-parent_pre_real[i,true,selected])))
        triangle_coefficient = l1*(nxj+nxy)
        cancellation_coefficient = l1*difference+l2*pre_difference*min(nxj,nxy)
        chosen_coefficient = min(triangle_coefficient,cancellation_coefficient)
        parent_h_difference = parent_h3_real[i,j]-parent_h3_real[i,true]
        native_h_difference = actual_h3["child"][i,j].astype(float)-actual_h3["child"][i,true].astype(float)
        head_margin = float(native_h_difference @ parent_w)
        head_bound = original_head_radius*float(np.linalg.norm(native_h_difference))
        w1_margin = float(parent_h_difference @ w.astype(float))
        w1_bound = child_head_selected_norm*radius1_head_fixed*chosen_coefficient
        joint_margin = float(parent_h_difference @ parent_w)
        joint_bound = ((parent_head_selected_norm+radius3_joint)*radius1_joint*chosen_coefficient+
                       radius3_joint*float(np.linalg.norm(parent_h_difference)))
        joint_triangle_bound = ((parent_head_selected_norm+radius3_joint)*radius1_joint*triangle_coefficient+
                                radius3_joint*float(np.linalg.norm(parent_h_difference)))
        cases = {"head_only": (head_margin,head_bound), "W1_only_child_head_fixed": (w1_margin,w1_bound),
                 "joint_W1_and_head": (joint_margin,joint_bound),
                 "joint_triangle_without_cancellation_refinement": (joint_margin,joint_triangle_bound)}
        row = {"row_index": i, "pair_coefficient_triangle": triangle_coefficient,
               "pair_coefficient_cancellation": cancellation_coefficient, "cases": {}}
        for name,(margin,bound) in cases.items():
            row["cases"][name] = {"reference_margin": margin, "absolute_change_upper_bound": bound,
                                  "margin_minus_bound": margin-bound, "excluded_in_real_arithmetic": margin > bound,
                                  "margin_to_bound_ratio": margin/bound if bound else None}
        rows.append(row)
    summaries = {}
    for name in rows[0]["cases"]:
        cases = [row["cases"][name] for row in rows]
        summaries[name] = {"wrong_rows": len(cases), "excluded_wrong_rows": sum(c["excluded_in_real_arithmetic"] for c in cases),
                           "not_excluded_wrong_rows": sum(not c["excluded_in_real_arithmetic"] for c in cases),
                           "minimum_margin_minus_bound": min(c["margin_minus_bound"] for c in cases),
                           "minimum_margin_to_bound_ratio": min(c["margin_to_bound_ratio"] for c in cases if c["margin_to_bound_ratio"] is not None)}
    result.update(status="PASS_BASELINE_AND_REAL_ARITHMETIC_BOUND", summaries=summaries, per_wrong_row=rows,
                  radii={"W1_layer":radius1_layer,"W1_joint_outer":radius1_joint,"head_joint_outer":radius3_joint,
                         "W1_with_child_head_fixed":radius1_head_fixed,"head_with_child_W1_fixed":original_head_radius},
                  head_norm_selected={"parent":parent_head_selected_norm,"child":child_head_selected_norm},
                  joint_radii_scope="Outer envelope of the true coupled global ball; simultaneous saturation not claimed feasible",
                  baseline_parent_ideal_merged_vs_captured_h3_max_abs=float(np.max(np.abs(parent_h3_real-actual_h3["parent"].astype(float)))),
                  gelu_constants={"L1":l1,"L2":l2,"derivative_extremum":0.5*(1+math.erf(1))+math.exp(-1)/math.sqrt(math.pi),
                                  "second_derivative_abs_max":math.sqrt(2/math.pi)},
                  proof_scope="Real-arithmetic ideal merged-weight model with exact erf GELU; F64 bound evaluation, no directed-rounding or native-F32 proof",
                  original_checkpoint_unchanged=original.read_bytes()==raw,
                  original_feature_manifest_unchanged=(worker/"FEATURES.json").read_bytes()==features_raw,
                  wall_seconds=time.perf_counter()-started,cpu_seconds=time.process_time()-cpu_started)
    result["conditional_next_step"] = ("No additional training for classification repair in these bounded PRICE adapters" if summaries["joint_W1_and_head"]["not_excluded_wrong_rows"]==0
                                       else "Some wrong rows remain unexcluded; do not equate bound slack with attainability")
    need(result["original_checkpoint_unchanged"] and result["original_feature_manifest_unchanged"], "INPUT_MUTATION")
    write_json(output/"RESULT.public.json",result)
    print(json.dumps({"status":result["status"],"baseline":baseline_checks,"summaries":summaries,
                      "radii":result["radii"],"wall_seconds":result["wall_seconds"],"cpu_seconds":result["cpu_seconds"]}))


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--learning-root",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--binding-audit",type=Path,required=True)
    parser.add_argument("--protocol",type=Path,required=True)
    run(parser.parse_args())
