"""Read-only weighted full-layer reachability in a real merged-weight model.
No weight candidate, optimization, encoder, ACT or native-F32 proof.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import resource
import struct
import time

PROTOCOL_SHA256 = "a53692233dca74da7845da05c45e1cd9d863e88bffdcde38b56122e1d7e653be"
PINS = {
    "full_layer_v1_result": "180f1e9a33b459d9f6685304cf19dabcc21ed090846dcef79cb615460873aa96",
    "original_job": "22f165d29acf615af26acf361d8b1dbaaa26e6644db443cb1a17ebf04648a1d7",
    "features": "a05a2d95e7f34f256c503294752fb96dfd943d5974cdb6d84b6452730dc50a1e",
    "cpu_inputs": "b7ef0f463da2d21df42fa0a89a97872f18949afa93450029d8aeb34a9714e5ff",
    "child_adapter": "94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0",
    "child_manifest": "4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9",
    "parent_adapter": "52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73",
    "binding_audit": "688753e95cc142c765ec938c3de264e3a4fcbba3d410a6421332a31ec15420ab",
    "base_manifest": "3e5ec6c86be1cfa0bad3835467a7dd4b06f59f76dc956e920a3fcd2de6428701",
}

def need(value, name):
    if not value:
        raise ValueError(name)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def write_json(path, value):
    with Path(path).open("x") as handle:
        json.dump(value, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")

def tensor_ranges(raw):
    n = struct.unpack("<Q", raw[:8])[0]
    need(0 < n < 65536 and 8+n <= len(raw), "ADAPTER_HEADER_BOUND")
    header = json.loads(raw[8:8+n])
    ranges, cursor = {}, 0
    for name, entry in sorted(header.items(), key=lambda item: item[1]["data_offsets"][0]):
        lo, hi = entry["data_offsets"]
        need(entry["dtype"] == "F32" and lo == cursor and hi-lo == math.prod(entry["shape"])*4, "ADAPTER_F32_CONTIGUOUS")
        ranges[name] = (8+n+lo, 8+n+hi, entry["shape"])
        cursor = hi
    need(8+n+cursor == len(raw), "ADAPTER_COMPLETE")
    return ranges

def run(args):
    import numpy as np
    started, cpu_started = time.perf_counter(), time.process_time()
    protocol_raw = args.protocol.read_bytes()
    need(sha(protocol_raw) == PROTOCOL_SHA256, "DECLARED_PROTOCOL_PIN")
    protocol = json.loads(protocol_raw)
    hashes = {"protocol": sha(protocol_raw), "executed_source": sha(Path(__file__).read_bytes())}
    checked_files = []
    def pinned(path, key, digest=None, limit=4*1024*1024):
        path = Path(path)
        stat0 = path.stat()
        need(stat0.st_size <= limit, "PINNED_FILE_SIZE_LIMIT")
        raw = path.read_bytes()
        stat1 = path.stat()
        need((stat0.st_ino, stat0.st_size, stat0.st_mtime_ns) == (stat1.st_ino, stat1.st_size, stat1.st_mtime_ns), "FILE_CHANGED_DURING_READ")
        digest = digest or PINS[key]
        need(sha(raw) == digest, "PINNED_FILE_DIGEST_"+key)
        hashes[key] = digest
        checked_files.append((path, digest))
        return raw
    cap = args.learning_root / "wsp-feature-capture-20261205-30796-v1/capture-v1"
    v1 = json.loads(pinned(args.v1_result, "full_layer_v1_result"))
    need(v1["status"] == "PASS_READ_ONLY_BOUND_EVALUATION" and v1["pinned_inputs_unchanged"] and v1["memory_gate_passed"], "PRIOR_FULL_LAYER_V1_PASS")
    worker = cap / "worker"
    job = json.loads(pinned(cap/"ORIGINAL_JOB.json", "original_job"))
    features = json.loads(pinned(worker/"FEATURES.json", "features"))
    inputs = json.loads(pinned(args.learning_root/"wsp-readout-head-20261205-30796-v1/inputs/CPU_INPUTS.json", "cpu_inputs"))
    child_path = Path(job["output_directory"])/"adapter.safetensors"
    child_raw = pinned(child_path, "child_adapter")
    manifest = json.loads(pinned(child_path.with_name("candidate.json"), "child_manifest"))
    parent_raw = pinned(args.learning_root/"laya-candidates/resume-real-v3/adapter.safetensors", "parent_adapter")
    audit = json.loads(pinned(args.binding_audit, "binding_audit"))
    need(audit["status"] == "PASS_BINDING_ONLY" and all(c["passed"] for c in audit["checks"]), "ORIGINAL_BINDING_AUDIT_PASS")
    for audit_key, pin_key in (("child_adapter", "child_adapter"), ("child_manifest", "child_manifest"), ("feature_manifest", "features"), ("cpu_inputs", "cpu_inputs"), ("original_job", "original_job")):
        need(audit["hashes"][audit_key] == hashes[pin_key], "AUDIT_IDENTITY_"+audit_key)
    need(manifest["adapter_sha256"] == hashes["child_adapter"], "CHILD_MANIFEST_BINDING")
    need(inputs["captured_features"]["sha256"] == hashes["features"], "TARGET_FEATURE_BINDING")
    original_support = np.asarray(manifest["profile"]["targets"]["scorer.1"]["rows"], dtype=np.int64)
    need(original_support.tolist() == [0, 1, 2, 3], "ORIGINAL_FOUR_ROW_PROFILE")
    ranges = {"child": tensor_ranges(child_raw), "parent": tensor_ranges(parent_raw)}
    raw_by_name = {"child": child_raw, "parent": parent_raw}
    def captured(entry):
        name = Path(entry["path"]).name
        value = pinned(worker/name, "capture_"+name, entry["sha256"])
        need(len(value) == entry["bytes"] and entry["dtype"] == "torch.float32", "CAPTURE_BYTES_DTYPE")
        array = np.frombuffer(value, dtype="<f4").copy().reshape(entry["shape"])
        need(np.isfinite(array).all(), "FINITE_CAPTURE")
        return array
    specs = {name: features[name+"_scorer_tensors"] for name in ("parent", "child")}
    weights, factors, base_weights, reconstruct = {}, {}, {}, {}
    for name, spec in specs.items():
        factors[name] = {key: captured(spec[key]) for key in ("1.A", "1.B", "3.A", "3.B")}
        for key, value in factors[name].items():
            lo, hi, shape = ranges[name]["model.scorer."+key]
            need(shape == list(value.shape) and raw_by_name[name][lo:hi] == value.tobytes(), "RAW_CAPTURE_FACTOR_BINDING_"+name+key)
        need(factors[name]["1.A"].shape == (2, 768) and factors[name]["1.B"].shape == (4, 2), "ORIGINAL_RANK2_PROFILE")
        base_weights[name] = {key: captured(spec[key]) for key in ("1.base.weight", "1.base.bias", "3.base.weight", "3.base.bias")}
        w1 = captured(spec["scorer.1.effective_f32"]).astype(np.float64)
        w3 = captured(spec["scorer.3.effective_f32"]).reshape(-1).astype(np.float64)
        need(w1.shape == (768, 768) and w3.shape == (768,), "EFFECTIVE_WEIGHT_SHAPES")
        weights[name] = (w1, w3)
        merge1 = base_weights[name]["1.base.weight"].copy()
        merge1[original_support] += factors[name]["1.B"] @ factors[name]["1.A"]
        merge3 = np.asarray(base_weights[name]["3.base.weight"]+factors[name]["3.B"] @ factors[name]["3.A"], dtype=np.float32).reshape(-1)
        outside = np.ones(768, dtype=bool)
        outside[original_support] = False
        need(np.array_equal(w1[outside], base_weights[name]["1.base.weight"].astype(float)[outside]), "PARENT_AND_CHILD_PRESERVE_NONADAPTER_ROWS")
        errors = {"W1_max_abs": float(np.max(np.abs(merge1.astype(float)-w1))), "head_max_abs": float(np.max(np.abs(merge3.astype(float)-w3)))}
        need(max(errors.values()) <= protocol["effective_reconstruction_absolute_tolerance"], "EFFECTIVE_REFERENCE_RECONSTRUCTION")
        reconstruct[name] = errors
    need(all(np.array_equal(base_weights["parent"][k], base_weights["child"][k]) for k in base_weights["parent"]), "FROZEN_SHARED_BASE_AND_BIASES")
    wp1, wp3 = weights["parent"]
    wc1, wc3 = weights["child"]
    # Full-layer outer relaxation; no data-dependent support selection.
    selected = np.arange(768, dtype=np.int64)
    selected_mask = np.zeros(768, dtype=bool)
    selected_mask[selected] = True
    e = wc1-wp1
    eout = e.copy()
    eout[selected] = 0.0
    reference1 = wp1+eout
    need(np.array_equal(reference1[~selected_mask], wc1[~selected_mask]) and np.array_equal(reference1[selected], wp1[selected]), "REFERENCE_PRESERVES_FULL_PARENT_AND_FIXED_CHILD")
    child_inside = e.copy()
    child_inside[~selected_mask] = 0.0
    need(np.array_equal(reference1+child_inside, wc1), "CURRENT_CHILD_IN_DEFINED_SUPPORT_FAMILY")
    base_manifest = json.loads(pinned(Path(job["base_directory"])/"base-manifest.json", "base_manifest"))
    base_digest = audit["base_model_digest_from_92_arm_verified_read"]
    need(base_manifest["files"]["model.safetensors"]["sha256"] == base_digest, "PREVIOUS_FULL_BASE_DIGEST")
    hashes["base_model_previously_verified_full_digest"] = base_digest
    base_file = Path(job["base_directory"])/"model.safetensors"
    stat0 = base_file.stat()
    with base_file.open("rb") as handle:
        n = struct.unpack("<Q", handle.read(8))[0]
        need(0 < n <= 1048576, "BOUNDED_BASE_HEADER")
        header = json.loads(handle.read(n))
        entry = header["act_head.2.weight"]
        need(entry["dtype"] == "F16" and entry["shape"] == [2, 256] and entry["data_offsets"][1]-entry["data_offsets"][0] == 1024, "ACT_BASE_TENSOR_SHAPE")
        handle.seek(8+n+entry["data_offsets"][0])
        act_bytes = handle.read(1024)
    stat1 = base_file.stat()
    need((stat0.st_ino, stat0.st_size, stat0.st_mtime_ns) == (stat1.st_ino, stat1.st_size, stat1.st_mtime_ns), "BASE_CHANGED_DURING_SCOPED_READ")
    need(sha(act_bytes) == audit["hashes"]["base_tensor_act_head.2.weight"], "AUDITED_ACT_BYTES")
    hashes["base_ACT_tensor"] = sha(act_bytes)
    need(not any("act_head" in name for name in ranges["parent"]), "PARENT_ACT_HAS_NO_ADAPTER")
    act_base = np.frombuffer(act_bytes, dtype="<f2").astype(np.float32).reshape(2, 256)
    act_values = {}
    for suffix in ("A", "B"):
        lo, hi, shape = ranges["child"]["model.act_head.2."+suffix]
        act_values[suffix] = np.frombuffer(child_raw[lo:hi], dtype="<f4").reshape(shape)
    need(act_values["A"].shape == (1, 64) and act_values["B"].shape == (2, 1), "FIXED_ACT_ADAPTER_SHAPE")
    act_child = act_base.copy()
    act_child[:, :64] += act_values["B"] @ act_values["A"]
    p1sq, p3sq, pasq = float(np.sum(wp1**2)), float(np.sum(wp3**2)), float(np.sum(act_base.astype(float)**2))
    eoutsq, e1sq, e3sq = float(np.sum(eout**2)), float(np.sum(e**2)), float(np.sum((wc3-wp3)**2))
    actsq = float(np.sum((act_child.astype(float)-act_base.astype(float))**2))
    layer, glob = protocol["original_per_layer_relative_limit"], protocol["original_global_relative_limit"]
    global_sq = glob**2*(p1sq+p3sq+pasq)
    remaining_global_sq = global_sq-actsq-eoutsq
    remaining_layer1_sq = layer**2*p1sq-eoutsq
    need(remaining_global_sq > 0 and remaining_layer1_sq > 0, "POSITIVE_REMAINING_BUDGET_FOR_THIS_INPUT")
    r1 = math.sqrt(min(remaining_layer1_sq, remaining_global_sq))
    r3 = math.sqrt(min(layer**2*p3sq, remaining_global_sq))
    child_budget = {"W1_relative": math.sqrt(e1sq/p1sq), "head_relative": math.sqrt(e3sq/p3sq), "ACT_relative": math.sqrt(actsq/pasq), "global_relative": math.sqrt((e1sq+e3sq+actsq)/(p1sq+p3sq+pasq))}
    child_feasible = (child_budget["W1_relative"] <= layer and child_budget["head_relative"] <= layer and child_budget["ACT_relative"] <= layer and child_budget["global_relative"] <= glob)
    need(child_feasible, "ORIGINAL_CHILD_ALL_LAYER_GLOBAL_BUDGETS")
    need(abs(e1sq-eoutsq-float(np.sum(child_inside**2))) <= 1e-15, "ORTHOGONAL_ROW_BUDGET_DECOMPOSITION")
    x = np.concatenate([captured(row["scorer_1_input_after_frozen_layernorm"]) for row in features["rows"]], axis=0).astype(np.float64)
    captured_h3, captured_logits = {}, {}
    for name in ("parent", "child"):
        captured_h3[name] = np.concatenate([captured(row[name+"_scorer_3_input"]) for row in features["rows"]], axis=0).astype(float)
        captured_logits[name] = np.concatenate([captured(row[name+"_logits"]) for row in features["rows"]], axis=0).astype(float)
    need(x.shape == (32, 7, 768) and all(v.shape == (32, 7) for v in captured_logits.values()), "FIXED_32_SEVEN_WAY_CAPTURE")
    need(len(inputs["targets"]) == len(features["rows"]) == 32, "EXACT_FIXED_ROW_COUNT")
    for row, target in zip(features["rows"], inputs["targets"]):
        need(row["training_row_id"] == target["training_row_id"] and row["price_input_id"] == target["price_input_id"], "ORIGINAL_ROW_AND_PRICE_INPUT_ORDER")
    labels = np.asarray([row["target_class"] for row in inputs["targets"]], dtype=np.int64)
    need(np.all((labels >= 0) & (labels < 7)), "ORIGINAL_SEVEN_WAY_LABELS")
    bias1 = base_weights["parent"]["1.base.bias"].astype(float)
    bias3 = float(base_weights["parent"]["3.base.bias"].reshape(()))
    def gelu64(value):
        value = np.asarray(value, dtype=np.float64)
        erf = np.fromiter((math.erf(float(v)/math.sqrt(2)) for v in value.reshape(-1)), dtype=np.float64, count=value.size).reshape(value.shape)
        return 0.5*value*(1.0+erf)
    baselines = {}
    for name, (w1, w3) in weights.items():
        h = gelu64(x @ w1.T+bias1)
        z = h @ w3+bias3
        h_error = float(np.max(np.abs(h-captured_h3[name])))
        z_error = float(np.max(np.abs(z-captured_logits[name])))
        matches = int(np.sum(z.argmax(1) == captured_logits[name].argmax(1)))
        baselines[name] = {"merged_real_F64_h3_max_abs_error": h_error, "merged_real_F64_logit_max_abs_error": z_error, "captured_argmax_matches": matches,
                           "passed": h_error <= protocol["baseline_h3_absolute_tolerance"] and z_error <= protocol["baseline_logits_absolute_tolerance"] and matches == 32}
    need(all(row["passed"] for row in baselines.values()), "MERGED_REAL_BASELINE_QUALIFICATION")
    reference_pre = x @ reference1.T+bias1
    reference_h = gelu64(reference_pre)
    predictions = captured_logits["child"].argmax(1)
    wrong = np.flatnonzero(predictions != labels)
    need(len(wrong) == 31, "ORIGINAL_31_WRONG_PAIRS")
    v1_rows = {row["row_index"]: row for row in v1["per_wrong_row"]}
    need(len(v1_rows) == 31 and set(v1_rows) == set(wrong.tolist()), "EXACT_V1_WRONG_ROWS")
    need(v1["selected_rows"] == selected.tolist(), "EXACT_V1_ALL_ROW_SUPPORT")
    for key, value in v1["input_sha256"].items():
        if key not in ("protocol", "executed_source"):
            need(hashes[key] == value, "V1_INPUT_IDENTITY_"+key)
    l1, l2 = protocol["GELU_L1"], protocol["GELU_L2"]
    parent_selected_norm = float(np.linalg.norm(wp3[selected]))
    results = []
    for i in wrong:
        j, y = int(predictions[i]), int(labels[i])
        xj, xy = x[i, j], x[i, y]
        nj, ny = float(np.linalg.norm(xj)), float(np.linalg.norm(xy))
        dx = float(np.linalg.norm(xj-xy))
        pre_difference = reference_pre[i, j, selected]-reference_pre[i, y, selected]
        da = float(np.max(np.abs(pre_difference)))
        weighted_da = float(np.linalg.norm(wp3[selected]*pre_difference))
        triangle = l1*(nj+ny)
        paired = l1*dx+l2*da*min(nj, ny)
        cu = min(triangle, paired)
        cw = min(parent_selected_norm*triangle,
                 l1*parent_selected_norm*dx+l2*weighted_da*min(nj, ny))
        hdiff = reference_h[i, j]-reference_h[i, y]
        margin = float(hdiff @ wp3)
        head_term = r3*float(np.linalg.norm(hdiff))
        cases = {}
        for name, w1_term in (("v1_pair_cancellation", parent_selected_norm*r1*cu),
                             ("weighted_pair_cancellation", r1*cw)):
            # The changing-head cross term needs the unweighted norm bound.
            cross_term = r3*r1*cu
            upper = w1_term+head_term+cross_term
            need(all(math.isfinite(v) for v in (margin, upper)) and upper >= 0, "FINITE_BOUND")
            cases[name] = {"reference_wrong_minus_true_margin": margin, "absolute_change_upper_bound": upper,
                           "W1_term": w1_term, "head_term": head_term, "cross_term": cross_term,
                           "remaining_margin_lower_bound": margin-upper, "margin_to_upper_bound_ratio": margin/upper if upper > 0 else None,
                           "excluded_in_real_arithmetic": bool(margin > upper)}
        original_case = v1_rows[int(i)]["cases"]["pair_cancellation"]
        reproduced = cases["v1_pair_cancellation"]
        margin_error = abs(reproduced["reference_wrong_minus_true_margin"]-original_case["reference_wrong_minus_true_margin"])
        bound_error = abs(reproduced["absolute_change_upper_bound"]-original_case["absolute_change_upper_bound"])
        tol = protocol["v1_reproduction_relative_tolerance"]
        need(margin_error <= tol*max(1.0, abs(original_case["reference_wrong_minus_true_margin"])) and
             bound_error <= tol*max(1.0, abs(original_case["absolute_change_upper_bound"])) and
             reproduced["excluded_in_real_arithmetic"] == original_case["excluded_in_real_arithmetic"], "V1_ROW_BOUND_REPRODUCTION")
        need(cases["weighted_pair_cancellation"]["absolute_change_upper_bound"] <=
             reproduced["absolute_change_upper_bound"]+protocol["monotonic_bound_relative_tolerance"]*max(1.0, reproduced["absolute_change_upper_bound"]), "WEIGHTED_BOUND_NOT_GREATER_THAN_V1")
        results.append({"row_index": int(i), "triangle_coefficient": triangle, "pair_cancellation_coefficient": paired,
                        "unweighted_da_infinity_norm": da, "weighted_da_norm": weighted_da, "Cu": cu, "Cw": cw,
                        "original_v1_margin_abs_difference": margin_error, "original_v1_bound_abs_difference": bound_error, "cases": cases})
    summaries = {}
    for name in ("v1_pair_cancellation", "weighted_pair_cancellation"):
        cases = [row["cases"][name] for row in results]
        summaries[name] = {"wrong_rows": len(cases), "excluded_wrong_rows": sum(c["excluded_in_real_arithmetic"] for c in cases),
                           "not_excluded_wrong_rows": sum(not c["excluded_in_real_arithmetic"] for c in cases),
                           "minimum_remaining_margin_lower_bound": min(c["remaining_margin_lower_bound"] for c in cases),
                           "minimum_margin_to_upper_bound_ratio": min(c["margin_to_upper_bound_ratio"] for c in cases if c["margin_to_upper_bound_ratio"] is not None)}
    unchanged = all(sha(path.read_bytes()) == digest for path, digest in checked_files)
    need(unchanged, "PINNED_INPUTS_UNCHANGED_AT_END")
    cgroup = {}
    for line in Path("/proc/self/cgroup").read_text().splitlines():
        if line.startswith("0::"):
            cgroup_root = Path("/sys/fs/cgroup")/line[3:].lstrip("/")
            for name in ("memory.max", "memory.peak", "memory.events"):
                cgroup[name] = (cgroup_root/name).read_text().strip()
    memory_events = dict(line.split() for line in cgroup["memory.events"].splitlines())
    memory_limit = protocol["execution"]["memory_max_bytes"]
    memory_passed = (int(cgroup["memory.max"]) == memory_limit and int(cgroup["memory.peak"]) <= memory_limit and
                     int(memory_events["oom"]) == int(memory_events["oom_kill"]) == 0)
    result = {
        "schema": "hepta.full-layer-weighted-real-reachability.v2",
        "status": "PASS_READ_ONLY_WEIGHTED_BOUND_EVALUATION" if memory_passed else "FAIL_RESOURCE_GATE_RETAINED",
        "input_sha256": hashes, "selection_rule": protocol["selection_rule"],
        "selected_rows": selected.tolist(), "original_profile_rows": original_support.tolist(),
        "parent_nonbase_rows": np.flatnonzero(np.any(wp1 != base_weights["parent"]["1.base.weight"].astype(float), axis=1)).tolist(),
        "child_parent_difference_rows": np.flatnonzero(np.any(e != 0, axis=1)).tolist(),
        "fixed_child_difference_rows_outside_new_support": np.flatnonzero(np.any(eout != 0, axis=1)).tolist(),
        "reference_preserves_child_outside_S_and_parent_inside_S": True, "current_child_in_family_and_original_budget": child_feasible,
        "captured_F32_effective_reference_reconstruction": reconstruct, "baseline_merged_real_comparison": baselines,
        "original_child_relative_budgets": child_budget,
        "squared_budget_terms": {"parent_W1": p1sq, "parent_head": p3sq, "parent_ACT": pasq,
                                  "fixed_child_W1_difference_outside_S": eoutsq, "fixed_child_ACT_difference": actsq,
                                  "original_global_limit": global_sq, "remaining_global": remaining_global_sq, "remaining_W1_layer": remaining_layer1_sq},
        "outer_envelope_radii": {"W1_supported_D": r1, "head_delta_from_parent": r3}, "parent_head_selected_norm": parent_selected_norm,
        "all_row_identity_checks_passed": True, "summaries": summaries, "per_wrong_row": results,
        "prior_full_layer_v1_verified": True, "weighted_bound_not_greater_than_v1_all_rows": True,
        "maximum_original_v1_margin_abs_difference": max(row["original_v1_margin_abs_difference"] for row in results),
        "maximum_original_v1_bound_abs_difference": max(row["original_v1_bound_abs_difference"] for row in results),
        "candidate_count": 0, "fitting_steps": 0, "gradient_steps": 0, "encoder_forwards": 0, "ACT_forwards": 0, "GPU_calls": 0,
        "production_writes": 0, "new_observations": 0, "all_rows_historical_TRAIN_and_selection_exposed": True,
        "weight_artifact_created": False, "support_family_production_approval_claimed": False,
        "scope": "Exact-erf real-arithmetic merged model, fixed captured post-LayerNorm inputs, F64 evaluation; no native F32 uniform-roundoff proof",
        "radius_scope": "Outer rectangle of original coupled parent global ball after fixed outside-S and ACT spends; simultaneous saturation not claimed feasible",
        "rank_scope": "Arbitrary full-layer Frobenius perturbations relax support and rank2; upper bound only, not a reachable adapter construction",
        "unexcluded_means_reachable": False, "full_base_model_rehashed_or_loaded": False,
        "base_read_scope": "Header and audited 1024-byte ACT tensor only; original full digest bound through prior audit", "pinned_inputs_unchanged": unchanged,
        "wall_seconds": time.perf_counter()-started, "cpu_seconds": time.process_time()-cpu_started,
        "process_peak_RSS_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024, "cgroup": cgroup, "memory_gate_passed": memory_passed,
    }
    write_json(args.output/"RESULT.public.json", result)
    print(json.dumps(result, sort_keys=True, allow_nan=False))

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--learning-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--binding-audit", type=Path, required=True)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--v1-result", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    try:
        run(args)
    except Exception as exc:
        failure = {"schema": "hepta.full-layer-weighted-real-reachability.failure.v2", "status": "REJECTED_FIXED_PROTOCOL_EXECUTION", "error_type": type(exc).__name__, "error": str(exc), "candidate_count": 0, "fitting_steps": 0}
        if not (args.output/"RESULT.public.json").exists():
            write_json(args.output/"RESULT.public.json", failure)
        print(json.dumps(failure, sort_keys=True))
        raise
