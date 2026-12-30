"""Read-only Torch CPU validation of six pinned cached PRICE configurations.
No encoder, trainer, GPU, refit, candidate selection, or production mutation.
Only the deployed RowLoRALinear class AST is executed from its pinned source.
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


def sha(value):
    return hashlib.sha256(value).hexdigest()


def cgroup_memory():
    result = {}
    for line in Path("/proc/self/cgroup").read_text().splitlines():
        if line.startswith("0::"):
            root = Path("/sys/fs/cgroup") / line[3:].lstrip("/")
            for name in ("memory.max", "memory.peak", "memory.events"):
                result[name] = (root/name).read_text().strip()
    return result


def ranges(raw):
    need(len(raw) >= 8, "SAFETENSORS_HEADER_REQUIRED")
    n = struct.unpack("<Q", raw[:8])[0]
    need(0 < n <= 65536 and 8+n <= len(raw), "SMALL_ADAPTER_HEADER_BOUND")
    header = json.loads(raw[8:8+n])
    out, cursor = {}, 0
    for name, item in sorted(header.items(), key=lambda pair: pair[1]["data_offsets"][0]):
        lo, hi = item["data_offsets"]
        need(item["dtype"] == "F32" and lo == cursor and hi-lo == 4*math.prod(item["shape"]), "CONTIGUOUS_F32_ADAPTER_LAYOUT")
        out[name] = (8+n+lo, 8+n+hi, item["shape"])
        cursor = hi
    need(8+n+cursor == len(raw), "COMPLETE_ADAPTER_BYTES")
    return out


def run(args):
    started, cpu_started = time.perf_counter(), time.process_time()
    args.output.mkdir(parents=True, exist_ok=False)
    protocol_raw = args.protocol.read_bytes()
    need(sha(protocol_raw) == args.protocol_sha256, "FROZEN_PROTOCOL_SHA")
    protocol = json.loads(protocol_raw)
    need(sha(Path(__file__).read_bytes()) == protocol["source_sha256"], "FROZEN_EXECUTED_SOURCE_SHA")
    need(cgroup_memory().get("memory.max") == str(protocol["memory_limit_bytes"]), "EXACT_ONE_GIB_CGROUP")
    import torch
    from torch import nn
    from torch.nn import functional as F
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.manual_seed(0)  # Initializer values are all overwritten before forwards.
    need(not torch.cuda.is_initialized(), "CUDA_ALREADY_INITIALIZED")
    need(str(torch.__version__) == protocol["expected_torch_version"], "EXISTING_TORCH_VERSION_PIN")
    hashes = {"protocol": sha(protocol_raw), "executed_source": sha(Path(__file__).read_bytes())}
    lengths = {}

    def read_bound(path, role, expected=None, maximum=2**20):
        path = Path(path)
        before = path.stat()
        need(before.st_size <= maximum, "BOUNDED_READ_"+role)
        data = path.read_bytes()
        after = path.stat()
        need((before.st_ino, before.st_size, before.st_mtime_ns) == (after.st_ino, after.st_size, after.st_mtime_ns), "STABLE_READ_"+role)
        digest = sha(data)
        if expected is not None:
            need(digest == expected, "PINNED_SHA_"+role)
        hashes[role], lengths[role] = digest, len(data)
        return data

    def tensor_bytes(value):
        return value.detach().cpu().contiguous().view(torch.uint8).numpy().tobytes()

    def from_f32(data, shape):
        value = torch.frombuffer(bytearray(data), dtype=torch.float32).clone().reshape(shape)
        need(bool(torch.isfinite(value).all()), "FINITE_PARAMETER_OR_CAPTURE")
        return value

    root = args.learning_root
    cap = root/"wsp-feature-capture-20261205-30796-v1/capture-v1"
    worker = cap/"worker"
    pin = protocol["pins"]
    binding = json.loads(read_bound(args.binding_audit, "binding_audit", pin["binding_audit"]))
    need(binding["status"] == "PASS_BINDING_ONLY" and all(c["passed"] for c in binding["checks"]), "PREVIOUS_BINDING_AUDIT_PASS_REQUIRED")
    feature_raw = read_bound(worker/"FEATURES.json", "feature_manifest", pin["feature_manifest"])
    features = json.loads(feature_raw)
    job = json.loads(read_bound(cap/"ORIGINAL_JOB.json", "original_job", pin["original_job"]))
    inputs = json.loads(read_bound(root/"wsp-readout-head-20261205-30796-v1/inputs/CPU_INPUTS.json", "cpu_inputs", pin["cpu_inputs"]))
    child_path = Path(job["output_directory"])/"adapter.safetensors"
    child_raw = read_bound(child_path, "child_adapter", pin["child_adapter"], 65536)
    manifest = json.loads(read_bound(child_path.with_name("candidate.json"), "child_manifest", pin["child_manifest"]))
    parent_raw = read_bound(args.parent_artifact, "parent_adapter", pin["parent_adapter"], 65536)
    need(manifest["adapter_sha256"] == sha(child_raw), "MANIFEST_CHILD_BINDING")
    for role in ("child_adapter", "parent_adapter", "child_manifest", "cpu_inputs", "original_job", "feature_manifest"):
        need(binding["hashes"][role] == hashes[role], "AUDIT_IDENTITY_MATCH_"+role)
    original_result_raw = read_bound(args.full_parent_dir/"RESULT.public.json", "original_24_result", pin["original_24_result"])
    original_result = json.loads(original_result_raw)
    need(original_result["binding_audit_sha256"] == hashes["binding_audit"], "ORIGINAL_RESULT_AUDIT_BINDING")
    need(original_result["input_hashes"]["candidate_adapter"] == sha(child_raw) and original_result["input_hashes"]["feature_manifest"] == sha(feature_raw), "ORIGINAL_RESULT_INPUT_BINDING")
    model_raw = read_bound(args.model_source, "deployed_model_source", pin["deployed_model_source"])
    nodes = [node for node in ast.parse(model_raw.decode()).body if isinstance(node, ast.ClassDef) and node.name == "RowLoRALinear"]
    need(len(nodes) == 1, "EXACT_DEPLOYED_ROW_LORA_CLASS")
    namespace = {"torch": torch, "nn": nn, "F": F, "ContractError": ValueError}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "<pinned-RowLoRALinear-only>", "exec"), namespace)
    RowLoRALinear = namespace["RowLoRALinear"]
    hashes["executed_RowLoRALinear_AST"] = sha(ast.dump(nodes[0], include_attributes=False).encode())
    common_paths = list(Path(sys.prefix).glob("lib/python*/site-packages/laya/common.py"))
    need(len(common_paths) == 1, "ONE_INSTALLED_LAYA_COMMON_SOURCE")
    common_raw = read_bound(common_paths[0], "installed_laya_common")
    common_blob = hashlib.sha1(b"blob "+str(len(common_raw)).encode()+b"\0"+common_raw).hexdigest()
    need(common_blob == protocol["installed_laya_common_git_blob"], "DEPLOYED_LAYA_COMMON_BLOB")
    need("self.scorer = nn.Sequential(nn.LayerNorm(d), nn.Linear(d, d), nn.GELU(), nn.Linear(d, 1))" in common_raw.decode(), "INSTALLED_EXACT_SCORER_SEQUENCE")
    selected = manifest["profile"]["targets"]["scorer.1"]["rows"]
    need(selected == [0, 1, 2, 3] and manifest["profile"]["targets"]["scorer.3"]["rows"] == [0], "DECLARED_EFFECTIVE_SUPPORT")

    def captured(entry, role):
        data = read_bound(worker/Path(entry["path"]).name, role, entry["sha256"], 4*2**20)
        need(len(data) == entry["bytes"] and len(data) == math.prod(entry["shape"])*(1 if entry["dtype"] == "torch.bool" else 4), "CAPTURE_BYTE_SHAPE")
        if entry["dtype"] == "torch.bool":
            return torch.frombuffer(bytearray(data), dtype=torch.bool).clone().reshape(entry["shape"])
        need(entry["dtype"] == "torch.float32", "CAPTURE_DTYPE")
        return from_f32(data, entry["shape"])

    capture_params = {}
    for which in ("parent", "child"):
        spec = features[which+"_scorer_tensors"]
        capture_params[which] = {name: captured(spec[name], which+"_tensor_"+name) for name in
            ("1.A", "1.B", "3.A", "3.B", "1.base.weight", "1.base.bias", "3.base.weight", "3.base.bias", "scorer.1.effective_f32", "scorer.3.effective_f32")}
    child_ranges, parent_ranges = ranges(child_raw), ranges(parent_raw)
    expected_shapes = {"model.scorer.1.A": [2, 768], "model.scorer.1.B": [4, 2], "model.scorer.3.A": [1, 768],
                       "model.scorer.3.B": [1, 1], "model.act_head.2.A": [1, 64], "model.act_head.2.B": [2, 1]}
    need({k: v[2] for k, v in child_ranges.items()} == expected_shapes, "CHILD_EXACT_FACTOR_SUPPORT")
    need(set(parent_ranges) == set(expected_shapes)-{"model.act_head.2.A", "model.act_head.2.B"}, "PARENT_NO_ACT_ADAPTER")
    factors = {}
    for which, raw, spec in (("parent", parent_raw, parent_ranges), ("child", child_raw, child_ranges)):
        factors[which] = {name: from_f32(raw[lo:hi], shape) for name, (lo, hi, shape) in spec.items()}
        for short in ("1.A", "1.B", "3.A", "3.B"):
            need(torch.equal(factors[which]["model.scorer."+short], capture_params[which][short]), "CAPTURE_FACTOR_IDENTITY")
    for name in ("1.base.weight", "1.base.bias", "3.base.weight", "3.base.bias"):
        need(torch.equal(capture_params["parent"][name], capture_params["child"][name]), "SHARED_FROZEN_SCORER_BASE")
    rows, targets = features["rows"], inputs["targets"]
    need(len(rows) == len(targets) == 32, "EXACT_32_HISTORICAL_ROWS")
    need(all(row["training_row_id"] == target["training_row_id"] and row["price_input_id"] == target["price_input_id"] for row, target in zip(rows, targets)), "ROW_AND_PRICE_IDENTITY_ORDER")
    y = torch.tensor([target["target_class"] for target in targets], dtype=torch.long)
    need(bool(((0 <= y) & (y < 7)).all()), "SEVEN_CLASS_TARGETS")
    receipts = {row["training_row_id"]: row for row in manifest["final_price_raw_forward_receipts"]}
    anchors = [receipts[row["training_row_id"]]["anchor_ms"] for row in targets]
    need(len(set(anchors)) == 32, "UNIQUE_HISTORICAL_ANCHORS")
    protected_rows = sorted(range(32), key=lambda i: anchors[i])[:4]
    x, masks, reference_h3, reference_logits = [], [], {"parent": [], "child": []}, {"parent": [], "child": []}
    for i, row in enumerate(rows):
        mask = captured(row["marker_mask"], "row_%02d_marker_mask" % i)
        need(list(mask.shape) == [1, 7] and bool(mask.all()), "SEVEN_ACTIVE_MARKERS")
        masks.append(mask)
        xx = captured(row["scorer_1_input_after_frozen_layernorm"], "row_%02d_h1" % i)
        need(list(xx.shape) == [1, 7, 768], "CACHED_POST_LAYERNORM_SHAPE")
        x.append(xx)
        for which in ("parent", "child"):
            reference_h3[which].append(captured(row[which+"_scorer_3_input"], "row_%02d_%s_h3" % (i, which)))
            reference_logits[which].append(captured(row[which+"_logits"], "row_%02d_%s_logits" % (i, which)))
    reference_h3 = {k: torch.cat(v, dim=0) for k, v in reference_h3.items()}
    reference_logits = {k: torch.cat(v, dim=0) for k, v in reference_logits.items()}
    need(all(list(v.shape) == [32, 7, 768] for v in reference_h3.values()), "CAPTURED_H3_SHAPE")
    need(all(list(v.shape) == [32, 7] for v in reference_logits.values()), "CAPTURED_LOGIT_SHAPE")
    base_directory = Path(job["base_directory"])
    base_manifest = json.loads(read_bound(base_directory/"base-manifest.json", "base_manifest", pin["base_manifest"]))
    need(base_manifest["files"]["model.safetensors"]["sha256"] == binding["base_model_digest_from_92_arm_verified_read"], "PREVIOUS_FULL_BASE_DIGEST_BINDING")
    base_file = base_directory/"model.safetensors"
    before_base = base_file.stat()
    with base_file.open("rb") as handle:
        header_len = struct.unpack("<Q", handle.read(8))[0]
        need(0 < header_len <= 2**20, "BOUNDED_BASE_HEADER")
        header_raw = handle.read(header_len)
        item = json.loads(header_raw)["act_head.2.weight"]
        need(item["dtype"] == "F16" and item["shape"] == [2, 256] and item["data_offsets"][1]-item["data_offsets"][0] == 1024, "TINY_ACT_BASE_TENSOR_ONLY")
        handle.seek(8+header_len+item["data_offsets"][0])
        act_raw = handle.read(1024)
    after_base = base_file.stat()
    need((before_base.st_ino, before_base.st_size, before_base.st_mtime_ns) == (after_base.st_ino, after_base.st_size, after_base.st_mtime_ns), "STABLE_TINY_BASE_READ")
    need(sha(act_raw) == binding["hashes"]["base_tensor_act_head.2.weight"], "AUDITED_ACT_BASE_BYTES")
    hashes["base_header"], hashes["base_tensor_act_head.2.weight"] = sha(header_raw), sha(act_raw)
    lengths["base_header"], lengths["base_tensor_act_head.2.weight"] = len(header_raw), len(act_raw)
    act_parent = torch.frombuffer(bytearray(act_raw), dtype=torch.float16).clone().float().reshape(2, 256)
    act_child = act_parent.clone()
    act_child[:, :64] += factors["child"]["model.act_head.2.B"] @ factors["child"]["model.act_head.2.A"]
    immutable_paths = [(child_path, sha(child_raw)), (args.parent_artifact, sha(parent_raw)), (worker/"FEATURES.json", sha(feature_raw)), (args.full_parent_dir/"RESULT.public.json", sha(original_result_raw))]

    def layers(fac):
        out = []
        for index, num, nout, target_rows, rank in ((0, "1", 768, selected, 2), (1, "3", 1, [0], 1)):
            base = nn.Linear(768, nout, bias=True, dtype=torch.float32, device="cpu")
            with torch.no_grad():
                base.weight.copy_(capture_params["child"][num+".base.weight"])
                base.bias.copy_(capture_params["child"][num+".base.bias"])
            layer = RowLoRALinear(base, target_rows, rank, 20261007+index)
            with torch.no_grad():
                layer.A.copy_(fac["model.scorer."+num+".A"])
                layer.B.copy_(fac["model.scorer."+num+".B"])
            layer.eval().requires_grad_(False)
            out.append(layer)
        return out

    full_row_forwards, head_row_forwards = 0, 0

    def replay(pair, cached_h3=None):
        nonlocal full_row_forwards, head_row_forwards
        hs, zs = [], []
        with torch.inference_mode():
            for i, value in enumerate(x):
                if cached_h3 is None:
                    h = F.gelu(pair[0](value), approximate="none")
                    full_row_forwards += 1
                else:
                    h = cached_h3[i:i+1]
                    head_row_forwards += 1
                z = pair[1](h).squeeze(-1).float().masked_fill(~masks[i], -1e4)
                hs.append(h)
                zs.append(z)
        return torch.cat(hs, dim=0), torch.cat(zs, dim=0)

    def metrics(logits):
        value = logits.double()
        probability = F.softmax(value, dim=1)
        hot = F.one_hot(y, num_classes=7).double()
        prediction = value.argmax(1)
        return {"n": 32, "hits": int((prediction == y).sum()), "accuracy": float((prediction == y).double().mean()),
                "ce": float(F.cross_entropy(value, y)), "brier": float(((probability-hot)**2).sum(1).mean()),
                "prediction_counts": torch.bincount(prediction, minlength=7).tolist(),
                "probability_and_loss_dtype": "torch.float64_from_CPU_float32_logits"}

    def maximum(a, b):
        return float((a.double()-b.double()).abs().max())

    def norm_report(current, reference):
        num, den, per_layer = 0.0, 0.0, {}
        for name in ("scorer.1", "scorer.3", "act_head.2"):
            n = float((current[name].double()-reference[name].double()).square().sum())
            d = float(reference[name].double().square().sum())
            need(d > 0, "NONZERO_HISTORICAL_PARENT_NORM")
            relative = math.sqrt(n/d)
            per_layer[name] = {"delta_squared": n, "parent_squared": d, "relative_l2": relative,
                               "passed": math.isfinite(relative) and relative <= protocol["per_layer_relative_l2_limit"]}
            num += n
            den += d
        value = math.sqrt(num/den)
        return {"layers": per_layer, "global_relative_l2": value,
                "within_profile": math.isfinite(value) and value <= protocol["global_relative_l2_limit"] and all(v["passed"] for v in per_layer.values())}

    def effective(pair, act):
        with torch.inference_mode():
            return {"scorer.1": pair[0].full_effective_weight().clone(),
                    "scorer.3": pair[1].full_effective_weight().clone(), "act_head.2": act}

    capture_parent = {"scorer.1": capture_params["parent"]["scorer.1.effective_f32"],
                      "scorer.3": capture_params["parent"]["scorer.3.effective_f32"], "act_head.2": act_parent}
    baseline, baseline_state = {}, {}
    compute_started = time.perf_counter()
    for which in ("parent", "child"):
        tick = time.perf_counter()
        pair = layers(factors[which])
        h3, logits = replay(pair)
        _, head_logits = replay(pair, reference_h3[which])
        weights = effective(pair, act_parent if which == "parent" else act_child)
        if which == "parent":
            cpu_parent = weights
        h3_error, logit_error = maximum(h3, reference_h3[which]), maximum(logits, reference_logits[which])
        matches = int((logits.argmax(1) == reference_logits[which].argmax(1)).sum())
        finite = bool(torch.isfinite(h3).all() and torch.isfinite(logits).all())
        passed = finite and h3_error <= protocol["baseline_h3_absolute_tolerance"] and logit_error <= protocol["baseline_logit_absolute_tolerance"] and matches == 32
        baseline[which] = {"status": "PASS" if passed else "FAIL_BASELINE_NUMERICS", "finite": finite,
                           "max_abs_h3_error_vs_original_capture": h3_error, "max_abs_logit_error_vs_original_capture": logit_error,
                           "argmax_matches_original_capture": matches, "max_abs_head_only_error_vs_original_capture": maximum(head_logits, reference_logits[which]),
                           "raw_metrics_torch_full_cached_PRICE": metrics(logits), "raw_metrics_original_captured_logits": metrics(reference_logits[which]),
                           "h3_sha256": sha(tensor_bytes(h3)), "logits_sha256": sha(tensor_bytes(logits)),
                           "effective_max_abs_error_vs_capture": {name: maximum(weights[name], capture_params[which][name+".effective_f32"]) for name in ("scorer.1", "scorer.3")},
                           "norms_vs_historical_capture_parent": norm_report(weights, capture_parent), "norms_vs_Torch_CPU_parent": norm_report(weights, cpu_parent),
                           "wall_seconds": time.perf_counter()-tick}
        baseline_state[which] = (h3, logits, weights)

    records = []
    lo, hi, shape = child_ranges["model.scorer.3.A"]
    child_h3, child_logits, child_weights = baseline_state["child"]
    child_centered = child_logits.double()-child_logits.double().mean(1, keepdim=True)
    candidates = protocol["preselected_candidates"]
    need(len(candidates) == 4, "EXACT_PRESELECTED_FOUR_CANDIDATES")
    for spec in candidates:
        tick = time.perf_counter()
        original_records = [row for row in original_result["records"] if row["method"] == spec["method"] and row["protection"] == spec["protection"] and row["seed"] == spec["seed"]]
        need(len(original_records) == 1 and original_records[0]["candidate_sha256"] == spec["sha256"], "PRESELECTED_ORIGINAL_RECORD")
        original_record = original_records[0]
        candidate_path = args.full_parent_dir/"private_artifacts"/spec["filename"]
        raw = read_bound(candidate_path, "candidate_"+spec["id"], spec["sha256"], 65536)
        need(ranges(raw) == child_ranges and raw[:lo] == child_raw[:lo] and raw[hi:] == child_raw[hi:], "ONLY_ORIGINAL_A3_BYTES_DIFFER")
        inverse_raw = raw[:lo]+child_raw[lo:hi]+raw[hi:]
        need(inverse_raw == child_raw and sha(inverse_raw) == pin["child_adapter"], "INVERSE_ORIGINAL_ADAPTER_IDENTITY")
        immutable_paths.append((candidate_path, sha(raw)))
        fac = dict(factors["child"])
        fac["model.scorer.3.A"] = from_f32(raw[lo:hi], shape)
        pair = layers(fac)
        h3, logits = replay(pair)
        _, head_only_logits = replay(pair, reference_h3["child"])
        weights = effective(pair, act_child)
        norms_capture, norms_cpu = norm_report(weights, capture_parent), norm_report(weights, cpu_parent)
        same_h3 = torch.equal(h3, child_h3)
        finite = bool(torch.isfinite(h3).all() and torch.isfinite(logits).all() and all(torch.isfinite(value).all() for value in weights.values()))
        actual_metrics, head_metrics = metrics(logits), metrics(head_only_logits)
        centered = logits.double()-logits.double().mean(1, keepdim=True)
        protection_delta = float((centered-child_centered)[protected_rows].abs().max())
        protection_pass = spec["protection"] == "unprotected" or protection_delta <= protocol["protected_absolute_centered_logit_tolerance"]
        metric_error = {name: actual_metrics[name]-original_record["metrics"][name] for name in ("ce", "brier")}
        metric_pass = all(abs(v) <= protocol["old_result_metric_absolute_tolerance"] for v in metric_error.values())
        with torch.no_grad():
            pair[1].A.copy_(factors["child"]["model.scorer.3.A"])
        restored_h3, restored_logits = replay(pair)
        inverse_forward = torch.equal(restored_h3, child_h3) and torch.equal(restored_logits, child_logits)
        norm_pass = norms_capture["within_profile"] and norms_cpu["within_profile"]
        gates = {"finite": finite, "upstream_h3_bit_equal_current_child": same_h3, "both_parent_reference_budget_checks": norm_pass,
                 "protected_centered_logits": protection_pass, "old_raw_metric_replay_tolerance": metric_pass,
                 "inverse_full_cached_PRICE_bit_identity": inverse_forward}
        records.append({"id": spec["id"], "method": spec["method"], "protection": spec["protection"], "seed": spec["seed"],
                        "candidate_sha256": sha(raw), "inverse_full_sha256": sha(inverse_raw),
                        "status": "PASS_ISOLATED_CPU_CACHE_VALIDATION" if all(gates.values()) else "FAIL_RETAINED_NO_RETRY",
                        "gates": gates, "failed_gates": [name for name, value in gates.items() if not value],
                        "raw_metrics_torch_full_cached_PRICE": actual_metrics, "raw_metrics_torch_original_h3_head_only": head_metrics,
                        "original_NumPy_captured_h3_metrics": original_record["metrics"], "metric_delta_vs_original_NumPy": metric_error,
                        "max_abs_full_vs_original_h3_head_only_logit_difference": maximum(logits, head_only_logits),
                        "protected_max_centered_logit_delta_vs_Torch_child": protection_delta,
                        "norms_vs_historical_capture_parent": norms_capture, "norms_vs_Torch_CPU_parent": norms_cpu,
                        "effective_changed_coordinates_vs_child": int((weights["scorer.3"] != child_weights["scorer.3"]).sum()),
                        "h3_sha256": sha(tensor_bytes(h3)), "logits_sha256": sha(tensor_bytes(logits)),
                        "inverse_logits_sha256": sha(tensor_bytes(restored_logits)),
                        "support": {"modified_factor": "model.scorer.3.A", "factor_shape": [1, 768], "effective_rows": [0],
                                    "fixed_scorer1_factors_and_ACT_bytes": True, "all_other_adapter_bytes_identical": True},
                        "wall_seconds_with_norms_and_inverse_replay": time.perf_counter()-tick})
    immutable_ok = all(sha(path.read_bytes()) == digest for path, digest in immutable_paths)
    need(immutable_ok, "ORIGINAL_INPUT_MUTATION_DETECTED")
    need(not torch.cuda.is_initialized(), "CUDA_INITIALIZED_DURING_CPU_VALIDATION")
    cgroup = cgroup_memory()
    events = dict(line.split() for line in cgroup["memory.events"].splitlines())
    memory_pass = (cgroup["memory.max"] == str(protocol["memory_limit_bytes"]) and int(cgroup["memory.peak"]) <= protocol["memory_limit_bytes"] and int(events["oom"]) == int(events["oom_kill"]) == 0)
    baseline_pass = all(item["status"] == "PASS" and item["norms_vs_historical_capture_parent"]["within_profile"] and item["norms_vs_Torch_CPU_parent"]["within_profile"] for item in baseline.values())
    passed = sum(row["status"] == "PASS_ISOLATED_CPU_CACHE_VALIDATION" for row in records)
    result = {"schema": "hepta.actual-laya-native-cached-price-validation.v1",
              "status": "PASS_DECLARED_CPU_CACHE_VALIDATION" if baseline_pass and passed == 4 and memory_pass else "FAIL_RETAINED_NO_RETRY",
              "baseline": baseline, "candidate_records": records, "candidate_passes": passed, "candidate_failures": 4-passed,
              "input_sha256": hashes, "input_bytes": lengths, "predeclared_protocol_sha256": sha(protocol_raw),
              "torch_version": str(torch.__version__), "torch_build_hip_version": torch.version.hip, "installed_laya_common_git_blob": common_blob,
              "operator_authority": "Pinned deployed RowLoRALinear class AST; torch F.linear/index_add; torch F.gelu approximate=none",
              "row_execution_shape": [1, 7, 768], "protected_historical_row_indices": protected_rows,
              "cached_full_PRICE_row_forwards": full_row_forwards, "original_h3_head_only_row_forwards": head_row_forwards,
              "configuration_count": 6, "in_memory_inverse_replay_configuration_count": 4,
              "all_rows_previously_TRAIN_measurement_calibration_selection_exposed": True,
              "new_observations": 0, "new_fitting_steps": 0, "new_candidates_created": 0,
              "GPU_calls": 0, "cuda_initialized": False, "full_encoder_forwards": 0, "ACT_forwards": 0,
              "NDU_or_return_evaluated": False, "original_GPU_bit_identity_claimed": False,
              "native_F32_all_possible_edits_reachability_proved": False, "production_writes": 0,
              "candidate_files_unchanged": immutable_ok, "full_base_checkpoint_loaded": False,
              "full_base_payload_bytes_read": 1024, "base_header_bytes_read": len(header_raw),
              "process_peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
              "memory_gate_passed": memory_pass, "cgroup": cgroup, "threads": torch.get_num_threads(),
              "compute_wall_seconds": time.perf_counter()-compute_started, "total_wall_seconds_including_import": time.perf_counter()-started,
              "total_cpu_seconds_including_import": time.process_time()-cpu_started}
    data = (json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()
    with (args.output/"RESULT.public.json").open("xb") as handle:
        handle.write(data)
    sys.stdout.buffer.write(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("learning-root", "protocol", "binding-audit", "parent-artifact", "full-parent-dir", "model-source", "output"):
        parser.add_argument("--"+name, type=Path, required=True)
    parser.add_argument("--protocol-sha256", required=True)
    run(parser.parse_args())
