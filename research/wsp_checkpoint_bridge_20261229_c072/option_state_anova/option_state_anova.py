"""Fixed option-index means versus row-dependent variation: read-only diagnosis.
No parameter candidate, model forward, fitting or target-directed selection.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import resource
import struct
import time

PROTOCOL_SHA256 = "d8e9876dceae63fc012b9cd81dd67adc2d65823d2a02385443a05f35d7e1d962"
PINS = {
    "original_job": "22f165d29acf615af26acf361d8b1dbaaa26e6644db443cb1a17ebf04648a1d7",
    "features": "a05a2d95e7f34f256c503294752fb96dfd943d5974cdb6d84b6452730dc50a1e",
    "cpu_inputs": "b7ef0f463da2d21df42fa0a89a97872f18949afa93450029d8aeb34a9714e5ff",
    "child_adapter": "94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0",
    "child_manifest": "4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9",
    "parent_adapter": "52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73",
    "binding_audit": "688753e95cc142c765ec938c3de264e3a4fcbba3d410a6421332a31ec15420ab",
    "budget_receipt": "f939099bf7e882f8dad97663f9b7393a3eb9d27b929e6508e6712bfeb0b42629",
}

def need(value, name):
    if not value:
        raise ValueError(name)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def write_json(path, value):
    with Path(path).open("x") as handle:
        json.dump(value, handle, sort_keys=True, indent=2, allow_nan=False)
        handle.write("\n")

def tensor_ranges(raw):
    n = struct.unpack("<Q", raw[:8])[0]
    need(0 < n < 65536 and 8+n < len(raw), "ADAPTER_HEADER_BOUND")
    header = json.loads(raw[8:8+n])
    ranges, cursor = {}, 0
    for name, item in sorted(header.items(), key=lambda x: x[1]["data_offsets"][0]):
        lo, hi = item["data_offsets"]
        need(item["dtype"] == "F32" and lo == cursor and hi-lo == math.prod(item["shape"])*4, "F32_CONTIGUOUS_ADAPTER")
        ranges[name] = (8+n+lo, 8+n+hi, item["shape"])
        cursor = hi
    need(cursor+8+n == len(raw), "COMPLETE_ADAPTER")
    return ranges

def run(args):
    import numpy as np
    started, cpu_started = time.perf_counter(), time.process_time()
    protocol_raw = args.protocol.read_bytes()
    need(sha(protocol_raw) == PROTOCOL_SHA256, "DECLARED_PROTOCOL_PIN")
    protocol = json.loads(protocol_raw)
    hashes = {"protocol": sha(protocol_raw), "executed_source": sha(Path(__file__).read_bytes())}
    checked = []
    def pinned(path, key, expected=None):
        path = Path(path)
        stat0 = path.stat()
        need(stat0.st_size <= 4*1024*1024, "SMALL_PINNED_FILE_ONLY")
        raw = path.read_bytes()
        stat1 = path.stat()
        need((stat0.st_ino, stat0.st_size, stat0.st_mtime_ns) == (stat1.st_ino, stat1.st_size, stat1.st_mtime_ns), "FILE_STABLE_DURING_READ")
        expected = expected or PINS[key]
        need(sha(raw) == expected, "PINNED_SHA_"+key)
        hashes[key] = expected
        checked.append((path, expected))
        return raw
    root = args.learning_root
    cap = root/"wsp-feature-capture-20261205-30796-v1/capture-v1"
    worker = cap/"worker"
    job = json.loads(pinned(cap/"ORIGINAL_JOB.json", "original_job"))
    features = json.loads(pinned(worker/"FEATURES.json", "features"))
    inputs = json.loads(pinned(root/"wsp-readout-head-20261205-30796-v1/inputs/CPU_INPUTS.json", "cpu_inputs"))
    child_path = Path(job["output_directory"])/"adapter.safetensors"
    child_raw = pinned(child_path, "child_adapter")
    parent_raw = pinned(root/"laya-candidates/resume-real-v3/adapter.safetensors", "parent_adapter")
    manifest = json.loads(pinned(child_path.with_name("candidate.json"), "child_manifest"))
    audit = json.loads(pinned(args.binding_audit, "binding_audit"))
    budget = json.loads(pinned(args.budget_receipt, "budget_receipt"))
    need(audit["status"] == "PASS_BINDING_ONLY" and all(x["passed"] for x in audit["checks"]), "ORIGINAL_AUDIT_PASS")
    for old, new in (("child_adapter", "child_adapter"), ("parent_adapter", "parent_adapter"), ("child_manifest", "child_manifest"), ("feature_manifest", "features"), ("cpu_inputs", "cpu_inputs"), ("original_job", "original_job")):
        need(audit["hashes"][old] == hashes[new], "AUDIT_IDENTITY_"+old)
    need(budget["status"] == "PASS_READ_ONLY_BOUND_EVALUATION" and budget["memory_gate_passed"] and budget["pinned_inputs_unchanged"], "BUDGET_RECEIPT_PASS")
    for key in ("original_job", "features", "cpu_inputs", "child_adapter", "parent_adapter", "child_manifest", "binding_audit"):
        need(budget["input_sha256"][key] == hashes[key], "BUDGET_IDENTITY_"+key)
    need(manifest["adapter_sha256"] == hashes["child_adapter"] and inputs["captured_features"]["sha256"] == hashes["features"], "MANIFEST_IDENTITY_CHAIN")
    need(len(features["rows"]) == len(inputs["targets"]) == 32, "ORIGINAL_FIXED_32_ROWS")
    for row, target in zip(features["rows"], inputs["targets"]):
        need(row["training_row_id"] == target["training_row_id"] and row["price_input_id"] == target["price_input_id"], "ORIGINAL_ROW_PRICE_ORDER")
    labels = np.asarray([x["target_class"] for x in inputs["targets"]], dtype=np.int64)
    need(np.all((0 <= labels) & (labels < 7)), "SEVEN_ORIGINAL_CLASSES")
    def captured(entry):
        name = Path(entry["path"]).name
        raw = pinned(worker/name, "capture_"+name, entry["sha256"])
        need(len(raw) == entry["bytes"] and entry["dtype"] == "torch.float32", "CAPTURE_BYTES_DTYPE")
        array = np.frombuffer(raw, dtype="<f4").reshape(entry["shape"]).copy()
        need(np.isfinite(array).all(), "FINITE_CAPTURE")
        return array
    heads, caches, original_logits = {}, {}, {}
    for name, raw in (("parent", parent_raw), ("child", child_raw)):
        ranges = tensor_ranges(raw)
        spec = features[name+"_scorer_tensors"]
        fac = {key: captured(spec[key]) for key in ("3.A", "3.B")}
        for key, value in fac.items():
            lo, hi, shape = ranges["model.scorer."+key]
            need(shape == list(value.shape) and raw[lo:hi] == value.tobytes(), "HEAD_RAW_FACTOR_IDENTITY_"+name)
        base = captured(spec["3.base.weight"])
        effective = captured(spec["scorer.3.effective_f32"])
        need(np.array_equal(np.asarray(base+fac["3.B"]@fac["3.A"], dtype=np.float32), effective), "HEAD_EFFECTIVE_RECONSTRUCTION")
        heads[name] = effective.reshape(-1).astype(np.float64)
        caches[name] = np.concatenate([captured(row[name+"_scorer_3_input"]) for row in features["rows"]], axis=0).astype(np.float64)
        original_logits[name] = np.concatenate([captured(row[name+"_logits"]) for row in features["rows"]], axis=0).astype(np.float64)
        need(heads[name].shape == (768,) and caches[name].shape == (32, 7, 768) and original_logits[name].shape == (32, 7), "ORIGINAL_CAPTURE_SHAPES")
    def energy_decomposition(values):
        mean = values.mean(axis=0)
        dynamic = values-mean[None, ...]
        total = float(np.sum(values**2))
        fixed = float(values.shape[0]*np.sum(mean**2))
        varying = float(np.sum(dynamic**2))
        cross = float(2*np.sum(dynamic*mean[None, ...]))
        residual = total-fixed-varying
        need(total > 0 and all(math.isfinite(v) for v in (total, fixed, varying, cross, residual)), "FINITE_NONZERO_ENERGY")
        passed = (abs(residual) <= protocol["ANOVA_relative_tolerance"]*max(total, 1.0) and
                  abs(cross) <= protocol["ANOVA_relative_tolerance"]*max(total, 1.0))
        summary = {"total_energy": total, "fixed_option_mean_energy": fixed, "row_dependent_residual_energy": varying,
                   "fixed_option_mean_fraction": fixed/total, "row_dependent_residual_fraction": varying/total,
                   "ANOVA_identity_absolute_residual": residual, "cross_term": cross,
                   "max_abs_residual_across_rows_mean": float(np.max(np.abs(dynamic.mean(axis=0)))), "identity_passed": passed}
        return summary, mean, dynamic
    centered, means, dynamics, feature_records = {}, {}, {}, {}
    for name, values in caches.items():
        centered[name] = values-values.mean(axis=1, keepdims=True)
        record, mean, dynamic = energy_decomposition(centered[name])
        record["shape"] = list(values.shape)
        record["max_abs_candidate_mean_after_centering"] = float(np.max(np.abs(centered[name].mean(axis=1))))
        feature_records[name] = record
        means[name], dynamics[name] = mean, dynamic
    logit_records = {}
    for feature_name, head_name in (("child", "child"), ("child", "parent"), ("parent", "parent")):
        name = feature_name+"_h3__"+head_name+"_head"
        logits = centered[feature_name] @ heads[head_name]
        summary, mean, dynamic = energy_decomposition(logits)
        predicted = logits.argmax(axis=1)
        mean_argmax = int(mean.argmax())
        summary.update({"fixed_option_mean_centered_logits": mean.tolist(), "fixed_mean_argmax": mean_argmax,
                        "prediction_counts": np.bincount(predicted, minlength=7).tolist(),
                        "prediction_agrees_with_fixed_mean_argmax_rows": int(np.sum(predicted == mean_argmax)),
                        "row_dependent_residual_argmax_counts": np.bincount(dynamic.argmax(axis=1), minlength=7).tolist(),
                        "residual_argmax_has_no_label_quality_evaluation": True,
                        "scope": "same fixed child h3; parent head is a head-swap diagnostic" if feature_name != head_name else "same historical captured h3 and matching effective head"})
        if feature_name == head_name:
            original_centered = original_logits[feature_name]-original_logits[feature_name].mean(axis=1, keepdims=True)
            err = float(np.max(np.abs(logits-original_centered)))
            match = int(np.sum(predicted == original_logits[feature_name].argmax(axis=1)))
            summary["original_capture_comparison"] = {"centered_logits_max_abs_error": err, "argmax_matches": match,
                                                       "passed": err <= protocol["captured_centered_logit_tolerance"] and match == 32}
        logit_records[name] = summary
    # Labels never enter means, covariance, head directions, SVD or thresholds.
    original_classification = {"target_counts": np.bincount(labels, minlength=7).tolist()}
    for name in ("parent", "child"):
        prediction = original_logits[name].argmax(axis=1)
        original_classification[name] = {"captured_prediction_counts": np.bincount(prediction, minlength=7).tolist(),
                                         "original_captured_hits": int(np.sum(prediction == labels)), "n": 32}
    # Six fixed orthonormal Helmert contrasts enforce the <=6 structural rank.
    contrast = np.zeros((6, 7), dtype=np.float64)
    for i in range(1, 7):
        contrast[i-1, :i] = 1.0/math.sqrt(i*(i+1))
        contrast[i-1, i] = -i/math.sqrt(i*(i+1))
    need(np.max(np.abs(contrast @ contrast.T-np.eye(6))) <= 1e-14 and np.max(np.abs(contrast.sum(axis=1))) <= 1e-14, "FIXED_ORTHONORMAL_CONTRASTS")
    matrix = contrast @ means["child"]
    svd_start = time.perf_counter()
    _, singular, vh = np.linalg.svd(matrix, full_matrices=False)
    svd_seconds = time.perf_counter()-svd_start
    relative_cutoff = max(matrix.shape)*np.finfo(np.float64).eps
    cutoff = relative_cutoff*float(singular[0]) if singular.size else 0.0
    retained = singular > cutoff
    basis = vh[retained]
    coefficients = basis @ heads["parent"]
    distance = float(np.linalg.norm(coefficients))
    # Compute distance and target residuals, never a proposed head array.
    # No classifier after the projection is constructed, run or scored.
    residual_contrast = matrix @ heads["parent"]-(matrix @ basis.T) @ coefficients
    residual_mean = means["child"] @ heads["parent"]-(means["child"] @ basis.T) @ coefficients
    annihilation_pass = float(np.max(np.abs(residual_mean))) <= protocol["mean_annihilation_absolute_tolerance"]
    terms = budget["squared_budget_terms"]
    need(budget["child_parent_difference_rows"] == budget["fixed_child_difference_rows_outside_new_support"] and
         not set(budget["child_parent_difference_rows"]) & set(budget["selected_rows_in_decreasing_parent_head_absolute_order"]), "FIXED_W1_COST_IS_COMPLETE_CHILD_COST")
    parent_head_sq = float(np.sum(heads["parent"]**2))
    need(abs(parent_head_sq-terms["parent_head"]) <= 1e-12, "PARENT_HEAD_BUDGET_REFERENCE")
    parent_total_sq = terms["parent_W1"]+terms["parent_head"]+terms["parent_ACT"]
    fixed_cost = terms["fixed_child_W1_difference_outside_S"]+terms["fixed_child_ACT_difference"]
    head_radius = protocol["original_per_layer_relative_limit"]*math.sqrt(parent_head_sq)
    global_head_radius = math.sqrt(protocol["original_global_relative_limit"]**2*parent_total_sq-fixed_cost)
    admissible_radius = min(head_radius, global_head_radius)
    cost = {"scope": "One fixed child-h3 empirical-mean annihilation target, minimum parent-head L2 distance in retained contrast row space; not minimum classification change cost",
            "matrix_shape": list(matrix.shape), "structural_rank_upper_bound": 6, "singular_values": singular.tolist(),
            "relative_SVD_cutoff": relative_cutoff, "absolute_SVD_cutoff": cutoff, "retained_rank": int(np.sum(retained)),
            "retained_condition_number": float(singular[retained][0]/singular[retained][-1]) if np.any(retained) else None,
            "minimum_parent_head_distance_in_retained_contrasts": distance,
            "remaining_contrast_max_abs": float(np.max(np.abs(residual_contrast))),
            "remaining_full_mean_max_abs": float(np.max(np.abs(residual_mean))), "full_mean_annihilation_numeric_gate_passed": annihilation_pass,
            "head_layer_radius": head_radius, "head_global_radius_with_current_child_W1_and_ACT_fixed": global_head_radius,
            "minimum_of_original_layer_global_radii": admissible_radius,
            "distance_to_original_admissible_radius_ratio": distance/admissible_radius,
            "head_relative_distance_lower_bound": distance/math.sqrt(parent_head_sq),
            "global_relative_distance_lower_bound_with_fixed_child_upstream": math.sqrt((distance**2+fixed_cost)/parent_total_sq),
            "minimum_distance_exceeds_original_head_ball": distance > admissible_radius,
            "new_parameter_array_constructed": False, "candidate_created": False, "projected_classifier_evaluated": False,
            "SVD_seconds": svd_seconds}
    identities_passed = all(x["identity_passed"] for x in feature_records.values()) and all(x["identity_passed"] for x in logit_records.values())
    baselines_passed = all(x.get("original_capture_comparison", {"passed": True})["passed"] for x in logit_records.values())
    unchanged = all(sha(path.read_bytes()) == expected for path, expected in checked)
    need(unchanged, "PINNED_INPUTS_UNCHANGED_AT_END")
    cgroup = {}
    for line in Path("/proc/self/cgroup").read_text().splitlines():
        if line.startswith("0::"):
            croot = Path("/sys/fs/cgroup")/line[3:].lstrip("/")
            for name in ("memory.max", "memory.peak", "memory.events"):
                cgroup[name] = (croot/name).read_text().strip()
    events = dict(line.split() for line in cgroup["memory.events"].splitlines())
    memory_passed = (int(cgroup["memory.max"]) == protocol["memory_max_bytes"] and int(cgroup["memory.peak"]) <= protocol["memory_max_bytes"] and int(events["oom"]) == int(events["oom_kill"]) == 0)
    result = {
        "schema": "hepta.fixed-option-row-variation-anova.v1",
        "status": "PASS_FIXED_DIAGNOSTIC" if identities_passed and baselines_passed and annihilation_pass and memory_passed else "FAIL_RETAINED_NO_RETRY",
        "input_sha256": hashes, "feature_decompositions": feature_records, "logit_decompositions": logit_records,
        "original_classification_counts": original_classification, "fixed_mean_annihilation_cost": cost,
        "all_ANOVA_identities_passed": identities_passed, "matching_capture_baselines_passed": baselines_passed,
        "memory_gate_passed": memory_passed, "pinned_inputs_unchanged": unchanged,
        "causal_interpretation": "The empirical fixed option-index mean includes average state, text, position and interactions. The row-dependent remainder is not identified as pure causal state signal.",
        "mean_removal_is_proved_to_improve_model": False, "encoder_failure_proved": False,
        "quality_of_mean_only_or_residual_only_classifiers_evaluated": False,
        "all_rows_historical_TRAIN_and_selection_exposed": True, "new_observations": 0,
        "candidate_count": 0, "parameter_arrays_created_by_projection": 0, "parameter_files_written": 0,
        "model_forwards": 0, "encoder_forwards": 0, "ACT_forwards": 0, "GPU_calls": 0,
        "gradient_steps": 0, "fitting_steps": 0, "production_writes": 0,
        "native_F32_projected_parameter_validation": False,
        "wall_seconds_after_NumPy_import": time.perf_counter()-started, "cpu_seconds_after_NumPy_import": time.process_time()-cpu_started,
        "process_peak_RSS_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024, "cgroup": cgroup,
    }
    write_json(args.output/"RESULT.public.json", result)
    print(json.dumps(result, sort_keys=True, allow_nan=False))

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("learning-root", "output", "protocol", "binding-audit", "budget-receipt"):
        parser.add_argument("--"+name, type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    try:
        run(args)
    except Exception as exc:
        failure = {"schema": "hepta.fixed-option-row-variation-anova.failure.v1", "status": "REJECTED_FIXED_PROTOCOL_EXECUTION",
                   "error_type": type(exc).__name__, "error": str(exc), "candidate_count": 0, "fitting_steps": 0}
        if not (args.output/"RESULT.public.json").exists():
            write_json(args.output/"RESULT.public.json", failure)
        print(json.dumps(failure, sort_keys=True))
        raise
