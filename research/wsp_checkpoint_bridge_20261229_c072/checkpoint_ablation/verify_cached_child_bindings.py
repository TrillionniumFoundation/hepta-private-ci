"""Supplemental read-only binding audit of the already executed 92-arm replay.

This audit does not rerun model evaluation, apply edits, or create an unseen set.
It verifies byte identities and label conventions independently of the original
experiment's partial preflight. The public output contains hashes and aggregates.
"""
import argparse
import ast
import hashlib
import importlib
import json
import math
from pathlib import Path
import struct
import sys
import time


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read_json(path):
    return json.loads(path.read_text())


def run(args):
    import numpy as np
    sys.dont_write_bytecode = True
    checks = []
    hashes = {}

    def check(name, condition, **details):
        checks.append({"name": name, "passed": bool(condition), **details})

    def pinned(path, name, expected=None):
        before = path.stat()
        raw = path.read_bytes()
        after = path.stat()
        value = digest(raw)
        hashes[name] = value
        check(name + "_stable_read", (before.st_ino, before.st_size, before.st_mtime_ns) ==
              (after.st_ino, after.st_size, after.st_mtime_ns))
        if expected is not None:
            check(name + "_sha256", value == expected)
        return raw

    def tensors(raw):
        n = struct.unpack("<Q", raw[:8])[0]
        header = json.loads(raw[8:8+n])
        return {name: {"dtype": e["dtype"], "shape": e["shape"],
                       "raw": raw[8+n+e["data_offsets"][0]:8+n+e["data_offsets"][1]]}
                for name, e in header.items() if name != "__metadata__"}

    root = args.learning_root
    cap = root / "wsp-feature-capture-20261205-30796-v1/capture-v1"
    worker = cap / "worker"
    inp_raw = pinned(root / "wsp-readout-head-20261205-30796-v1/inputs/CPU_INPUTS.json", "cpu_inputs")
    inp = json.loads(inp_raw)
    cap_result_raw = pinned(cap / "RESULT.json", "capture_receipt")
    cap_result = json.loads(cap_result_raw)
    job_raw = pinned(cap / "ORIGINAL_JOB.json", "original_job", cap_result["job_sha256"])
    job = json.loads(job_raw)
    feature_raw = pinned(worker / "FEATURES.json", "feature_manifest", inp["captured_features"]["sha256"])
    feature = json.loads(feature_raw)
    worker_raw = pinned(worker / "WORKER_RESULT.json", "capture_worker_receipt", inp["captured_worker_result"]["sha256"])
    check("feature_capture_receipt_hash", digest(feature_raw) == cap_result["capture_result_sha256"])
    check("worker_capture_receipt_hash", digest(worker_raw) == cap_result["worker_result_sha256"])
    child_path = Path(job["output_directory"])
    parent_path = Path(job["parent_directory"])
    child_manifest_raw = pinned(child_path / "candidate.json", "child_manifest", inp["original_candidate"]["sha256"])
    child = json.loads(child_manifest_raw)
    child_raw = pinned(child_path / "adapter.safetensors", "child_adapter", child["adapter_sha256"])
    parent_manifest_raw = pinned(parent_path / "candidate.json", "parent_manifest", job["parent_manifest_sha256"])
    parent = json.loads(parent_manifest_raw)
    parent_raw = pinned(parent_path / "adapter.safetensors", "parent_adapter", parent["adapter_sha256"])
    current = tensors(child_raw)
    historical = tensors(parent_raw)
    check("child_id_chain", child["candidate_id"] == inp["historical_child_id"])
    check("parent_id_chain", parent["candidate_id"] == inp["parent_id"] == child["parent_id"] == job["parent_id"])
    check("capture_job_directory_binding", child_path.parent.name == cap_result["job_id"])
    check("job_parent_manifest_chain", child["training_lineage"]["parent_manifest_sha256"] == digest(parent_manifest_raw))
    base_directory = Path(job["base_directory"])
    base_manifest_raw = pinned(base_directory / "base-manifest.json", "base_manifest")
    base_manifest = json.loads(base_manifest_raw)
    base_identity = digest(json.dumps(base_manifest, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode())
    check("child_parent_base_id", child["base_id"] == parent["base_id"] == base_identity)
    check("child_parent_base_revision", child["base_revision"] == parent["base_revision"] == base_manifest["revision"])
    check("actual_child_four_scorer_two_action_tensors", set(current) ==
          {"model.scorer.1.A", "model.scorer.1.B", "model.scorer.3.A", "model.scorer.3.B", "model.act_head.2.A", "model.act_head.2.B"})
    check("actual_parent_four_scorer_no_action_adapter", set(historical) ==
          {"model.scorer.1.A", "model.scorer.1.B", "model.scorer.3.A", "model.scorer.3.B"})
    captured = {}

    def capture(entry, name):
        raw = pinned(worker / Path(entry["path"]).name, name, entry["sha256"])
        check(name + "_size", len(raw) == entry["bytes"])
        return np.frombuffer(raw, dtype="<f4").reshape(entry["shape"])

    for kind, actual in (("child", current), ("parent", historical)):
        spec = feature[kind + "_scorer_tensors"]
        captured[kind] = {}
        for name, entry in spec.items():
            value = capture(entry, kind + "_" + name)
            captured[kind][name] = value
            if name in ("1.A", "1.B", "3.A", "3.B"):
                recorded = actual["model.scorer." + name]
                check(kind + "_actual_vs_capture_" + name,
                      recorded["dtype"] == "F32" and recorded["shape"] == entry["shape"] and
                      recorded["raw"] == value.tobytes())

    with (base_directory / "model.safetensors").open("rb") as handle:
        length = struct.unpack("<Q", handle.read(8))[0]
        header = json.loads(handle.read(length))

        def base_tensor(name):
            entry = header[name]
            lo, hi = entry["data_offsets"]
            handle.seek(8 + length + lo)
            raw = handle.read(hi-lo)
            hashes["base_tensor_" + name] = digest(raw)
            dtype = {"F16": "<f2", "F32": "<f4"}[entry["dtype"]]
            return np.frombuffer(raw, dtype=dtype).astype(np.float32).reshape(entry["shape"])

        for name, actual_name in (("0.weight", "scorer.0.weight"), ("0.bias", "scorer.0.bias"),
                                 ("1.base.weight", "scorer.1.weight"), ("1.base.bias", "scorer.1.bias"),
                                 ("3.base.weight", "scorer.3.weight"), ("3.base.bias", "scorer.3.bias")):
            value = base_tensor(actual_name)
            for kind in ("parent", "child"):
                check(kind + "_captured_frozen_base_" + name, np.array_equal(value, captured[kind][name]))
        act_parent = base_tensor("act_head.2.weight")
    act_child = act_parent.copy()
    act_a = np.frombuffer(current["model.act_head.2.A"]["raw"], dtype="<f4").reshape(1, 64)
    act_b = np.frombuffer(current["model.act_head.2.B"]["raw"], dtype="<f4").reshape(2, 1)
    act_child[:, :64] += act_b @ act_a
    norms = {}
    sums = [0.0, 0.0]
    for name, pw, cw in (("scorer.1", captured["parent"]["scorer.1.effective_f32"], captured["child"]["scorer.1.effective_f32"]),
                         ("scorer.3", captured["parent"]["scorer.3.effective_f32"], captured["child"]["scorer.3.effective_f32"]),
                         ("act_head.2", act_parent, act_child)):
        a, b = pw.astype(float), cw.astype(float)
        numerator, denominator = float(np.sum((b-a)**2)), float(np.sum(a*a))
        norms[name] = math.sqrt(numerator / denominator)
        sums[0] += numerator
        sums[1] += denominator
        check("original_child_per_layer_gate_" + name, norms[name] <= 0.005, relative_l2=norms[name], limit=0.005)
    norms["global"] = math.sqrt(sums[0]/sums[1])
    check("original_child_global_gate", norms["global"] <= 0.0025, relative_l2=norms["global"], limit=0.0025)
    check("declared_profile_limits", child["profile"]["per_layer_relative_limit"] == 0.005 and child["profile"]["global_relative_limit"] == 0.0025)
    source = Path(job["runtime_directory"]) / "learn/laya_cell/dataset.py"
    source_raw = pinned(source, "dataset_source", job["runtime_sha256"]["learn/laya_cell/dataset.py"])
    model_source = Path(job["runtime_directory"]) / "learn/laya_cell/model.py"
    pinned(model_source, "model_source", job["runtime_sha256"]["learn/laya_cell/model.py"])
    data_raw = pinned(Path(job["dataset"]), "original_dataset", job["dataset_sha256"])
    data = json.loads(data_raw)
    sys.path.insert(0, str(source.parent.parent))
    module = importlib.import_module("laya_cell.dataset")
    rows, exclusions = module.rows_for_training(data, job["window"])
    question = module.question(300)
    check("choice_index_order", list(question["crit"]) == [str(i) for i in range(7)] and
          list(question["crit"].values()) == list(module.BIN_TEXT))
    check("ascending_return_bin_edges", tuple(module.BIN_EDGES_BPS) == (-10.0, -3.0, -1.0, 1.0, 3.0, 10.0))
    by_anchor = {}
    for row in rows:
        if row["horizon_sec"] == 300:
            by_anchor.setdefault(row["anchor_ms"], []).append(row)
    receipts = {r["training_row_id"]: r for r in child["final_price_raw_forward_receipts"]}
    target_ids = [r["training_row_id"] for r in inp["targets"]]
    check("target_row_count_and_unique", len(target_ids) == len(set(target_ids)) == len(feature["rows"]) == 32)
    check("job_training_rows_match", set(job["training_row_ids"]) == set(target_ids))
    applied_ids = {rid for step in child["steps"] if step["applied"] for rid in step["training_row_ids"]}
    check("actual_PRICE_gradient_row_set_match", applied_ids == set(target_ids))
    label_matches = []
    forward_errors = []
    mask_checks = []
    for index, (target, row) in enumerate(zip(inp["targets"], feature["rows"])):
        receipt = receipts[target["training_row_id"]]
        matching = by_anchor.get(receipt["anchor_ms"], [])
        label_matches.append(len(matching) == 1 and matching[0]["target_class"] ==
                             receipt["target_class"] == target["target_class"])
        check("row_identity_" + str(index), target["index"] == row["index"] == index and
              target["training_row_id"] == row["training_row_id"] and
              target["price_input_id"] == row["price_input_id"] == receipt["price_input_id"])
        logits = capture(row["child_logits"], "child_logits_" + str(index)).astype(float).reshape(7)
        logits -= logits.max()
        probabilities = np.exp(logits); probabilities /= probabilities.sum()
        forward_errors.append(float(np.max(np.abs(probabilities-np.array(receipt["raw_probs"])))))
        h3 = capture(row["child_scorer_3_input"], "child_h3_" + str(index))
        check("child_h3_shape_" + str(index), h3.shape == (1, 7, 768))
        mask_entry = row["marker_mask"]
        mask_raw = pinned(worker / Path(mask_entry["path"]).name, "marker_mask_" + str(index), mask_entry["sha256"])
        mask_dtype = {"bool": "?", "BOOL": "?", "torch.bool": "?", "F32": "<f4", "float32": "<f4", "I64": "<i8", "int64": "<i8"}.get(mask_entry["dtype"])
        if mask_dtype:
            mask = np.frombuffer(mask_raw, dtype=mask_dtype)
            mask_checks.append(mask.size == 7 and bool(mask.all()))
        else:
            mask_checks.append(False)
    check("all_CPU_receipt_regenerated_dataset_labels_equal", all(label_matches), rows=len(label_matches))
    check("capture_logits_vs_saved_raw_forward_probability", max(forward_errors) <= 2e-5,
          max_absolute_error=max(forward_errors), tolerance=2e-5)
    check("all_capture_seven_option_masks", all(mask_checks), rows=len(mask_checks))
    # Static source provenance is deliberately not described as a new tokenizer
    # or native whole-model forward check.
    common = sorted(base_directory.rglob("common.py"))
    common_sources = []
    for path in common:
        raw = path.read_bytes()
        if b"def build_sequence" in raw:
            common_sources.append({"filename": path.name, "sha256": digest(raw)})
    result = {"schema": "hepta.actual-laya-supplemental-binding-audit.v1",
              "status": "PASS_BINDING_ONLY" if all(c["passed"] for c in checks) else "FAIL_BINDING_CHECK",
              "performed_after_92_arm_experiment": True, "time_unix_ms": int(time.time()*1000),
              "checks": checks, "hashes": hashes, "norms": norms,
              "known_label_convention": {"class_indices": list(range(7)), "edges_bps": list(module.BIN_EDGES_BPS),
                                         "ascending_return_bins": True, "selected_horizon_seconds": 300},
              "original_capture_full_forwards": cap_result["full_model_forwards"],
              "original_capture_child_validation_indices": cap_result["child_validation_indices"],
              "base_model_digest_from_92_arm_verified_read": base_manifest["files"]["model.safetensors"]["sha256"],
              "common_sources": common_sources,
              "new_native_full_model_forwards": 0, "new_training_steps": 0,
              "labels_already_TRAIN_and_selection_exposed": True,
              "unseen_quality_or_NDU_return_verified": False,
              "tokenizer_options_reexecuted": False,
              "source_mutations": False}
    with args.output.open("x") as handle:
        json.dump(result, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")
    print(json.dumps({"status": result["status"], "checks": len(checks),
                      "failed": [c for c in checks if not c["passed"]],
                      "norms": norms, "raw_probability_max_error": max(forward_errors),
                      "output_sha256": digest(args.output.read_bytes())}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--learning-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    run(parser.parse_args())
