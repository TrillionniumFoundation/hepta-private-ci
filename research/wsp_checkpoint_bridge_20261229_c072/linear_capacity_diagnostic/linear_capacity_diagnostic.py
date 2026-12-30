"""One unconstrained, historical-seen-set linear capacity diagnostic.
The old deployment norm limits remain hard gates. No optimizer training.
"""
import argparse
import ast
import hashlib
import json
import math
from pathlib import Path
import resource
import struct
import sys
import time


def need(value, code):
    if not value:
        raise ValueError(code)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def ranges(raw):
    n = struct.unpack("<Q", raw[:8])[0]
    need(0 < n <= 65536 and n+8 <= len(raw), "BOUNDED_ADAPTER_HEADER")
    header = json.loads(raw[8:8+n])
    result, cursor = {}, 0
    for name, value in sorted(header.items(), key=lambda pair: pair[1]["data_offsets"][0]):
        lo, hi = value["data_offsets"]
        need(value["dtype"] == "F32" and lo == cursor and hi-lo == math.prod(value["shape"])*4, "F32_ADAPTER_LAYOUT")
        result[name] = (8+n+lo, 8+n+hi, value["shape"])
        cursor = hi
    need(8+n+cursor == len(raw), "COMPLETE_ADAPTER_PAYLOAD")
    return result


def cgroup_memory():
    result = {}
    for line in Path("/proc/self/cgroup").read_text().splitlines():
        if line.startswith("0::"):
            root = Path("/sys/fs/cgroup")/line[3:].lstrip("/")
            for name in ("memory.max", "memory.peak", "memory.events"):
                result[name] = (root/name).read_text().strip()
    return result


def public_numbers(value):
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, dict):
        return {k: public_numbers(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [public_numbers(v) for v in value]
    return value


def run(args):
    started, cpu_started = time.perf_counter(), time.process_time()
    args.output.mkdir(parents=True, exist_ok=False)
    protocol_raw = args.protocol.read_bytes()
    need(sha(protocol_raw) == args.protocol_sha256, "PREDECLARED_PROTOCOL_SHA")
    protocol = json.loads(protocol_raw)
    need(sha(Path(__file__).read_bytes()) == protocol["source_sha256"], "EXECUTED_SOURCE_SHA")
    need(cgroup_memory().get("memory.max") == str(protocol["memory_limit_bytes"]), "ONE_GIB_CGROUP")
    import numpy as np
    import torch
    from torch import nn
    from torch.nn import functional as F
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    need(not torch.cuda.is_initialized(), "CPU_ONLY_BEFORE_EXECUTION")
    need(str(torch.__version__) == protocol["expected_torch_version"], "TORCH_VERSION_PIN")
    pins = protocol["pins"]
    hashes = {"protocol": sha(protocol_raw), "executed_source": sha(Path(__file__).read_bytes())}
    counts = {}

    def read_bound(path, role, expected=None, maximum=2**20):
        path = Path(path)
        before = path.stat()
        need(before.st_size <= maximum, "BOUNDED_READ_"+role)
        raw = path.read_bytes()
        after = path.stat()
        need((before.st_ino, before.st_size, before.st_mtime_ns) == (after.st_ino, after.st_size, after.st_mtime_ns), "STABLE_READ_"+role)
        if expected is not None:
            need(sha(raw) == expected, "PINNED_SHA_"+role)
        hashes[role], counts[role] = sha(raw), len(raw)
        return raw

    def tensor(raw, shape):
        return torch.frombuffer(bytearray(raw), dtype=torch.float32).clone().reshape(shape)

    worker = args.learning_root/"wsp-feature-capture-20261205-30796-v1/capture-v1/worker"
    features = json.loads(read_bound(worker/"FEATURES.json", "feature_manifest", pins["feature_manifest"]))
    job = json.loads(read_bound(worker.parent/"ORIGINAL_JOB.json", "original_job", pins["original_job"]))
    inputs = json.loads(read_bound(args.learning_root/"wsp-readout-head-20261205-30796-v1/inputs/CPU_INPUTS.json", "cpu_inputs", pins["cpu_inputs"]))
    binding = json.loads(read_bound(args.binding_audit, "binding_audit", pins["binding_audit"]))
    native = json.loads(read_bound(args.native_validation, "native_validation", pins["native_validation"]))
    need(binding["status"] == "PASS_BINDING_ONLY" and all(x["passed"] for x in binding["checks"]), "BINDING_PASS_REQUIRED")
    need(native["status"] == "PASS_DECLARED_CPU_CACHE_VALIDATION", "PREVIOUS_NATIVE_CACHE_PASS_REQUIRED")
    child_path = Path(job["output_directory"])/"adapter.safetensors"
    child_raw = read_bound(child_path, "child_adapter", pins["child_adapter"], 65536)
    child_manifest = json.loads(read_bound(child_path.with_name("candidate.json"), "child_manifest", pins["child_manifest"]))
    parent_raw = read_bound(args.parent_artifact, "parent_adapter", pins["parent_adapter"], 65536)
    need(child_manifest["adapter_sha256"] == sha(child_raw), "MANIFEST_ADAPTER_BINDING")
    for role in ("feature_manifest", "original_job", "cpu_inputs", "child_adapter", "child_manifest", "parent_adapter"):
        need(hashes[role] == binding["hashes"][role] == native["input_sha256"][role], "SAME_VERIFIED_INPUTS_"+role)
    child_ranges, parent_ranges = ranges(child_raw), ranges(parent_raw)
    need(set(parent_ranges) == {"model.scorer.1.A", "model.scorer.1.B", "model.scorer.3.A", "model.scorer.3.B"}, "HISTORICAL_PARENT_NO_ACT_ADAPTER")
    lo, hi, shape = child_ranges["model.scorer.3.A"]
    blo, bhi, bshape = child_ranges["model.scorer.3.B"]
    need(shape == [1, 768] and bshape == [1, 1], "ORIGINAL_A3_B3_SUPPORT")

    def captured(entry, role):
        raw = read_bound(worker/Path(entry["path"]).name, role, entry["sha256"], 4*2**20)
        need(entry["dtype"] == "torch.float32" and len(raw) == entry["bytes"] == math.prod(entry["shape"])*4, "FINITE_F32_CAPTURE_LAYOUT")
        value = tensor(raw, entry["shape"])
        need(bool(torch.isfinite(value).all()), "FINITE_CAPTURE")
        return value

    spec = features["child_scorer_tensors"]
    base = captured(spec["3.base.weight"], "base_head_weight")
    bias = captured(spec["3.base.bias"], "base_head_bias")
    current_a, fixed_b = tensor(child_raw[lo:hi], shape), tensor(child_raw[blo:bhi], bshape)
    need(torch.equal(current_a, captured(spec["3.A"], "child_A3_capture")) and torch.equal(fixed_b, captured(spec["3.B"], "child_B3_capture")), "ACTUAL_CAPTURE_HEAD_FACTORS")
    need(abs(float(fixed_b.item())) > 1e-12, "NONZERO_FIXED_B3")
    child_w1 = captured(spec["scorer.1.effective_f32"], "child_effective_W1")
    parent_w1 = captured(features["parent_scorer_tensors"]["scorer.1.effective_f32"], "parent_effective_W1")
    parent_w3 = captured(features["parent_scorer_tensors"]["scorer.3.effective_f32"], "parent_effective_W3")
    child_w3 = captured(spec["scorer.3.effective_f32"], "child_effective_W3")
    rows, targets = features["rows"], inputs["targets"]
    need(len(rows) == len(targets) == 32, "EXACT_32_ALREADY_SEEN_ROWS")
    need(all(r["training_row_id"] == t["training_row_id"] and r["price_input_id"] == t["price_input_id"] for r, t in zip(rows, targets)), "IDENTICAL_ROW_LABEL_ORDER")
    y = torch.tensor([t["target_class"] for t in targets], dtype=torch.long)
    need(bool(((0 <= y) & (y < 7)).all()), "ORIGINAL_SEVEN_CLASS_LABELS")
    h = torch.cat([captured(r["child_scorer_3_input"], "row_%02d_h3" % i) for i, r in enumerate(rows)])
    captured_logits = torch.cat([captured(r["child_logits"], "row_%02d_logits" % i) for i, r in enumerate(rows)])
    need(list(h.shape) == [32, 7, 768] and list(captured_logits.shape) == [32, 7], "CAPTURE_SHAPES")
    for i, row in enumerate(rows):
        entry = row["marker_mask"]
        mask_raw = read_bound(worker/Path(entry["path"]).name, "row_%02d_mask" % i, entry["sha256"], 64)
        need(entry["dtype"] == "torch.bool" and entry["shape"] == [1, 7] and mask_raw == bytes([1])*7, "ALL_SEVEN_MASKS_TRUE")
    base_manifest = json.loads(read_bound(Path(job["base_directory"])/"base-manifest.json", "base_manifest", pins["base_manifest"]))
    need(base_manifest["files"]["model.safetensors"]["sha256"] == binding["base_model_digest_from_92_arm_verified_read"], "PREVIOUS_BASE_DIGEST")
    with (Path(job["base_directory"])/"model.safetensors").open("rb") as handle:
        n = struct.unpack("<Q", handle.read(8))[0]
        need(0 < n <= 2**20, "BOUNDED_BASE_HEADER")
        entry = json.loads(handle.read(n))["act_head.2.weight"]
        need(entry["dtype"] == "F16" and entry["shape"] == [2, 256] and entry["data_offsets"][1]-entry["data_offsets"][0] == 1024, "TINY_ACT_NORM_ONLY")
        handle.seek(8+n+entry["data_offsets"][0]); act_raw = handle.read(1024)
    need(sha(act_raw) == binding["hashes"]["base_tensor_act_head.2.weight"], "ACT_NORM_BASE_PIN")
    hashes["base_ACT_payload"] = sha(act_raw)
    act_parent = torch.frombuffer(bytearray(act_raw), dtype=torch.float16).clone().float().reshape(2, 256)
    act_child = act_parent.clone()
    al, ah, ashape = child_ranges["model.act_head.2.A"]; bl, bh, bshape = child_ranges["model.act_head.2.B"]
    need(ashape == [1, 64] and bshape == [2, 1], "FIXED_ACT_SUPPORT")
    act_child[:, :64] += tensor(child_raw[bl:bh], bshape) @ tensor(child_raw[al:ah], ashape)
    model_raw = read_bound(args.model_source, "deployed_model_source", pins["deployed_model_source"])
    nodes = [v for v in ast.parse(model_raw.decode()).body if isinstance(v, ast.ClassDef) and v.name == "RowLoRALinear"]
    need(len(nodes) == 1, "ONE_PINNED_ROW_LORA_CLASS")
    namespace = {"torch": torch, "nn": nn, "F": F, "ContractError": ValueError}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "<pinned-RowLoRALinear-only>", "exec"), namespace)
    frozen_linear = nn.Linear(768, 1, bias=True, dtype=torch.float32, device="cpu")
    with torch.no_grad():
        frozen_linear.weight.copy_(base); frozen_linear.bias.copy_(bias)
    head = namespace["RowLoRALinear"](frozen_linear, [0], 1, 20261008).eval().requires_grad_(False)

    def forward(a):
        with torch.no_grad():
            head.A.copy_(a); head.B.copy_(fixed_b)
        with torch.inference_mode():
            return torch.cat([head(h[i:i+1]).squeeze(-1).float() for i in range(32)], dim=0)

    def metrics(logits):
        z = torch.as_tensor(logits, dtype=torch.float64)
        if not bool(torch.isfinite(z).all()):
            return None
        p = F.softmax(z, dim=1)
        return {"n": 32, "hits": int((z.argmax(1) == y).sum()), "accuracy": float((z.argmax(1) == y).double().mean()),
                "ce": float(F.cross_entropy(z, y)), "brier": float(((p-F.one_hot(y, 7).double())**2).sum(1).mean())}

    baseline = forward(current_a)
    baseline_error = float((baseline.double()-captured_logits.double()).abs().max())
    baseline_matches = int((baseline.argmax(1) == captured_logits.argmax(1)).sum())
    baseline_pass = baseline_error <= protocol["baseline_logit_absolute_tolerance"] and baseline_matches == 32
    h64 = h.double().numpy()
    hc = h64-h64.mean(axis=1, keepdims=True)
    x = hc.reshape(224, 768)
    a64, b64 = current_a.double().numpy().reshape(-1), float(fixed_b.item())
    base64, bias64 = base.double().numpy().reshape(-1), float(bias.item())
    baseline64 = h64@base64+bias64+(h64@a64)*b64
    target = np.eye(7, dtype=np.float64)[y.numpy()]-1.0/7.0
    rhs = (target-(baseline64-baseline64.mean(axis=1, keepdims=True))).reshape(-1)
    fit_start = time.perf_counter()
    u, singular, vh = np.linalg.svd(x, full_matrices=False)
    rcond = max(x.shape)*np.finfo(np.float64).eps
    cutoff = float(rcond*singular[0]) if len(singular) else 0.0
    retained = singular > cutoff
    rank = int(retained.sum())
    delta = vh[retained].T @ ((u[:, retained].T @ rhs)/singular[retained]) if rank else np.zeros(768)
    fit_seconds = time.perf_counter()-fit_start
    residual = x@delta-rhs
    continuous = baseline64+h64@delta
    centered_continuous = continuous-continuous.mean(axis=1, keepdims=True)
    continuous_max_target_error = float(np.max(np.abs(centered_continuous-target)))
    raw_a = np.asarray(a64+delta/b64, dtype=np.float32).reshape(1, 768).tobytes()
    candidate_raw = child_raw[:lo]+raw_a+child_raw[hi:]
    need(candidate_raw[:lo] == child_raw[:lo] and candidate_raw[hi:] == child_raw[hi:] and ranges(candidate_raw) == child_ranges, "ONLY_A3_BYTES_EDITED")
    inverse_raw = candidate_raw[:lo]+child_raw[lo:hi]+candidate_raw[hi:]
    need(inverse_raw == child_raw, "INVERSE_FULL_ADAPTER_IDENTITY")
    (args.output/"private_artifacts").mkdir()
    artifact_path = args.output/"private_artifacts/UNCONSTRAINED_DIAGNOSTIC_ONLY.safetensors"
    with artifact_path.open("xb") as handle:
        handle.write(candidate_raw)
    saved_raw = artifact_path.read_bytes()
    need(saved_raw == candidate_raw, "EXACT_ISOLATED_ARTIFACT_WRITEBACK")
    candidate_a = tensor(saved_raw[lo:hi], [1, 768])
    actual_logits = forward(candidate_a)
    with torch.inference_mode():
        candidate_w3 = head.full_effective_weight().clone()
    finite = bool(torch.isfinite(candidate_a).all() and torch.isfinite(actual_logits).all() and torch.isfinite(candidate_w3).all())
    layer_norms, numerator, denominator = {}, 0.0, 0.0
    for name, actual, parent in (("scorer.1", child_w1, parent_w1), ("scorer.3", candidate_w3, parent_w3), ("act_head.2", act_child, act_parent)):
        num, den = float((actual.double()-parent.double()).square().sum()), float(parent.double().square().sum())
        need(den > 0, "NONZERO_ORIGINAL_PARENT_NORM")
        rel = math.sqrt(num/den)
        layer_norms[name] = {"delta_squared": num, "parent_squared": den, "relative_l2": rel,
                             "passed": math.isfinite(rel) and rel <= protocol["per_layer_relative_l2_limit"]}
        numerator += num; denominator += den
    global_relative = math.sqrt(numerator/denominator)
    within_budget = math.isfinite(global_relative) and global_relative <= protocol["global_relative_l2_limit"] and all(v["passed"] for v in layer_norms.values())
    centered_actual = actual_logits.double()-actual_logits.double().mean(1, keepdim=True)
    f32_delta_error = float((centered_actual-torch.from_numpy(centered_continuous)).abs().max())
    restored_logits = forward(current_a)
    rollback_pass = torch.equal(restored_logits, baseline)
    need(sha(child_path.read_bytes()) == sha(child_raw) and sha(args.parent_artifact.read_bytes()) == sha(parent_raw), "ORIGINAL_CHECKPOINTS_UNCHANGED")
    need(not torch.cuda.is_initialized(), "CPU_ONLY_AFTER_EXECUTION")
    memory = cgroup_memory()
    events = dict(line.split() for line in memory["memory.events"].splitlines())
    memory_pass = int(memory["memory.peak"]) <= protocol["memory_limit_bytes"] and int(events["oom"]) == int(events["oom_kill"]) == 0
    result = {"schema": "hepta.fixed-h3-unconstrained-linear-capacity-diagnostic.v1",
              "execution_status": "COMPLETE" if baseline_pass and rollback_pass and memory_pass else "FAIL_RETAINED",
              "candidate_status": "REJECTED_NONFINITE" if not finite else "REJECTED_ORIGINAL_PARENT_BUDGET" if not within_budget else "ISOLATED_DIAGNOSTIC_ONLY_WITHIN_BUDGET",
              "candidate_sha256": sha(candidate_raw), "inverse_full_sha256": sha(inverse_raw), "baseline_native_replay_pass": baseline_pass,
              "baseline_max_abs_logit_error": baseline_error, "baseline_argmax_matches": baseline_matches, "inverse_native_logits_bit_identity": rollback_pass,
              "baseline_Torch_F32_raw_metrics": metrics(baseline), "continuous_F64_raw_metrics": metrics(continuous), "actual_Torch_F32_raw_metrics": metrics(actual_logits),
              "matrix_shape": list(x.shape), "centered_row_space_structural_max_rank": 192, "retained_numerical_rank": rank,
              "svd_calls": 1, "svd_rcond": rcond, "svd_absolute_cutoff": cutoff, "largest_singular_value": float(singular[0]),
              "smallest_retained_singular_value": float(singular[retained][-1]) if rank else None,
              "largest_discarded_singular_value": float(singular[~retained][0]) if (~retained).any() else None,
              "retained_condition_number": float(singular[0]/singular[retained][-1]) if rank else None,
              "retained_rank_below_min_dimension": rank < min(x.shape),
              "computed_full_spectrum_condition_estimate": float(singular[0]/singular[-1]) if singular[-1] > 0 else None,
              "condition_number_scope": "Retained numerical spectrum; exact arithmetic centering has 32 row dependencies, distinct from the computed F64 near-zero spectrum",
              "minimum_norm_definition": "Minimum L2 effective-weight CHANGE delta from current child in retained F64 SVD subspace, not minimum absolute weights or minimum classification flip cost",
              "F64_delta_l2": float(np.linalg.norm(delta)), "F64_rhs_l2": float(np.linalg.norm(rhs)),
              "F64_least_squares_residual_l2": float(np.linalg.norm(residual)), "F64_least_squares_residual_max_abs": float(np.max(np.abs(residual))),
              "F64_relative_residual": float(np.linalg.norm(residual)/max(np.linalg.norm(rhs), 1e-300)),
              "F64_centered_target_max_abs_error": continuous_max_target_error,
              "F64_centered_target_fit_within_predeclared_tolerance": continuous_max_target_error <= protocol["continuous_centered_target_tolerance"],
              "F64_stationarity_relative": float(np.linalg.norm(x.T@residual)/max(np.linalg.norm(x.T@rhs), 1e-300)),
              "F64_retained_rowspace_delta_residual_l2": float(np.linalg.norm(delta-vh[retained].T@(vh[retained]@delta))) if rank else 0.0,
              "F32_centered_logit_max_error_vs_continuous": f32_delta_error,
              "F32_numerical_stability_diagnostic_pass": finite and f32_delta_error <= protocol["F32_centered_logit_vs_continuous_tolerance"],
              "actual_merged_F32_change_error_vs_continuous_delta_l2": float(np.linalg.norm(candidate_w3.double().numpy().reshape(-1)-child_w3.double().numpy().reshape(-1)-delta)),
              "actual_finite": finite, "original_parent_budget": {"layers": layer_norms, "global_relative_l2": global_relative, "within_profile": within_budget},
              "head_budget_excess_factor": layer_norms["scorer.3"]["relative_l2"]/protocol["per_layer_relative_l2_limit"],
              "global_budget_excess_factor": global_relative/protocol["global_relative_l2_limit"],
              "support": {"edited_factor": "model.scorer.3.A", "factor_shape": [1, 768], "effective_rows": [0], "B3_and_all_other_bytes_fixed": True},
              "protected_rows_requested": False, "all_rows_historical_TRAIN_and_selection_exposed": True,
              "new_observations": 0, "optimizer_training_steps": 0, "new_isolated_diagnostic_candidates": 1, "encoder_forwards": 0, "ACT_forwards": 0,
              "cached_h3_head_only_row_forwards": 96, "GPU_calls": 0, "production_writes": 0, "NDU_or_return_evaluated": False,
              "minimum_necessary_budget_to_correct_labels_proved": False, "holdout_improvement_claimed": False,
              "input_sha256": hashes, "input_bytes": counts, "numpy_version": np.__version__, "torch_version": str(torch.__version__),
              "cgroup": memory, "memory_gate_passed": memory_pass, "process_peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
              "SVD_fit_wall_seconds": fit_seconds, "total_wall_seconds_including_import": time.perf_counter()-started,
              "total_cpu_seconds_including_import": time.process_time()-cpu_started}
    data = (json.dumps(public_numbers(result), sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()
    with (args.output/"RESULT.public.json").open("xb") as handle:
        handle.write(data)
    sys.stdout.buffer.write(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("learning-root", "protocol", "binding-audit", "native-validation", "parent-artifact", "model-source", "output"):
        parser.add_argument("--"+name, type=Path, required=True)
    parser.add_argument("--protocol-sha256", required=True)
    run(parser.parse_args())
