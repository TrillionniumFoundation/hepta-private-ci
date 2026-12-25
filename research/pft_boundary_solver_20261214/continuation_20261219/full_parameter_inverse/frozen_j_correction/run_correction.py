"""Admitted CPU execution for bounded frozen-J correction in inference mode."""

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import sys
import time
import traceback
import types

HERE = Path(__file__).resolve().parent


def require(condition, message):
    if not condition:
        raise ValueError(message)


def regular(path):
    path = Path(path)
    require(path.is_absolute() and path.is_file(), "absolute regular file required")
    require(not any(item.is_symlink() for item in (path, *path.parents)), "symlink component rejected")
    return path.resolve()


def sha(path):
    with regular(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_new(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def load_verified(name, path, expected):
    require(name not in sys.modules, "unexpected module already imported: " + name)
    path = regular(path)
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == expected, "source changed before compile: " + name)
    module = types.ModuleType(name)
    module.__file__ = str(path)
    sys.modules[name] = module
    exec(compile(raw, str(path), "exec"), module.__dict__)
    return module


def artifact(path, relative_to=None):
    path = regular(path)
    return {"filename": str(path.relative_to(relative_to)) if relative_to else str(path),
            "sha256": sha(path), "file_bytes": path.stat().st_size}


def source_admission(args):
    output = Path(args.out)
    require(output.is_absolute() and output.is_dir() and
            sorted(x.name for x in output.iterdir()) == ["SOURCE_ADMISSION.json"],
            "new launcher-created admission-only output required")
    receipt_path = output / "SOURCE_ADMISSION.json"
    require(sha(receipt_path) == args.admission_receipt_sha256, "external admission SHA mismatch")
    raw = regular(HERE / "SOURCE_FREEZE.json").read_bytes()
    require(hashlib.sha256(raw).hexdigest() == args.source_manifest_sha256, "source manifest changed")
    manifest = json.loads(raw)
    launcher = load_verified("pft_correction_launcher", HERE / "launch_correction.py",
                             manifest["files"]["launch_correction.py"])
    checked = launcher.verify_bundle(HERE, args.source_manifest_sha256)
    require(checked == json.loads(receipt_path.read_text()) and
            checked["verification_before_ml_interpreter_start"] is True, "source receipt changed")
    return manifest, checked


def admit_reference(root, protocol, math_module):
    import numpy as np
    root = Path(root)
    result_path = regular(root / protocol["parent_result_filename"])
    require(result_path.stat().st_size <= 8 * 1024**2 and
            sha(result_path) == protocol["reference_result_sha256"], "original result SHA/size differs")
    raw = result_path.read_bytes()
    reference = json.loads(raw)
    require(reference["complete"] is True and reference["parent_parameters_and_buffers_restored"] is True and
            reference["source_manifest_sha256"] == protocol["reference_source_freeze_sha256"],
            "original complete restored experiment required")
    experiment = reference["experiment"]
    parent_record = experiment["parent_artifact"]
    parent_name = PurePosixPath(parent_record["filename"])
    require(not parent_name.is_absolute() and len(parent_name.parts) == 1,
            "original parent artifact filename invalid")
    parent_path = regular(root / str(parent_name))
    require(parent_path.stat().st_size == parent_record["file_bytes"] and
            sha(parent_path) == parent_record["sha256"], "original parent artifact differs")
    blocks, records, paths = {}, [], set()
    for item in experiment["jacobian_artifacts"]:
        name = PurePosixPath(item["filename"])
        require(not name.is_absolute() and len(name.parts) == 2 and name.parts[0] == "JACOBIAN_BLOCKS"
                and name.suffix == ".npy" and ".." not in name.parts, "Jacobian artifact path invalid")
        path = regular(root / str(name))
        require(item["name"] not in blocks and path not in paths, "duplicate Jacobian name/path")
        require(path.stat().st_size == item["file_bytes"] and sha(path) == item["sha256"],
                "Jacobian file SHA/size differs: " + item["name"])
        array = np.load(path, allow_pickle=False, mmap_mode="r")
        require(array.dtype == np.dtype("float64") and list(array.shape) == item["shape"] and
                array.shape[0] == 2 and math_module.array_sha(array) == item["array_sha256"],
                "Jacobian dtype/shape/array identity differs: " + item["name"])
        blocks[item["name"]] = array
        paths.add(path)
        records.append({"name": item["name"], **artifact(path), "dtype": str(array.dtype),
                        "shape": list(array.shape), "array_sha256": item["array_sha256"]})
    total = sum(value.nbytes for value in blocks.values())
    require(total == experiment["F64_jacobian_bytes"] and len(blocks) ==
            experiment["state_identity"]["canonical_parameter_tensors"], "complete Jacobian coverage differs")
    return raw, reference, blocks, parent_path, {"reference_result": artifact(result_path),
        "parent_observations": artifact(parent_path), "jacobian_files": records,
        "parameter_blocks": len(blocks), "F64_array_bytes": total,
        "full_array_and_file_identities_checked_before_model_load": True}


def recheck_reference(admission):
    for item in [admission["reference_result"], admission["parent_observations"], *admission["jacobian_files"]]:
        path = Path(item["filename"])
        require(path.stat().st_size == item["file_bytes"] and sha(path) == item["sha256"],
                "original artifact changed during correction: " + str(path))


def validate_counts(correction, protocol):
    ordinary, counters = correction["ordinary_totals"], correction["counts"]
    require(0 <= ordinary["calls_completed"] <= ordinary["calls_started"] <=
            protocol["maximum_ordinary_forward_calls"] and
            ordinary["prompts_started"] == 2 * ordinary["calls_started"] and
            ordinary["input_token_visits_started"] == 256 * ordinary["calls_started"],
            "ordinary observation budget differs")
    require(counters["new_reverse_autograd_calls"] == counters["new_jvp_calls"] == 0,
            "new derivative work is forbidden")
    for stem in ("section_linear_solves", "candidate_installations"):
        require(0 <= counters[stem + "_completed"] <= counters[stem + "_started"] <=
                protocol["maximum_candidate_installations"], "section/installation budget differs")
    require(correction["protocol_completed"] is True and
            list(correction["arms"]) == protocol["old_inverse_arm_names"],
            "all three fixed arms must terminate")
    evaluated = 0
    for arm in correction["arms"].values():
        require(1 <= len(arm["points"]) <= protocol["maximum_points_per_arm"],
                "per-arm point budget differs")
        point_completed = sum(point["model_forward_completed"] for point in arm["points"])
        require(point_completed == arm["evaluated_points"], "completed point count differs")
        evaluated += point_completed
        require(arm["solved"] is (arm["status"] == "solved") and arm["parent_restored"] is True,
                "arm success/restoration semantics differ")
        if arm["solved"]:
            final = arm["points"][-1]
            require(final["residual_l2"] <= protocol["success_absolute_l2_residual"] and
                    final["satisfies_fixed_threshold"] is True, "solved arm lacks actual residual")
    require(ordinary["calls_completed"] == 2 + evaluated, "parent controls/point completions differ")
    all_solved = all(arm["solved"] for arm in correction["arms"].values())
    require(correction["all_targets_solved"] is all_solved and
            correction["complete"] is (all_solved and correction["parent_parameters_and_buffers_restored"]),
            "protocol completion must not imply target success")
    return {"ordinary": ordinary, "section_and_installation": {
            key: value for key, value in counters.items() if key != "forward_stages"},
            "evaluated_candidate_points": evaluated, "parent_controls": 2,
            "loader_probes_reported_separately": True}


def compact_correction(correction):
    arms = {}
    selected = ("index", "label", "status", "section_z", "section_norm", "maximum_section_norm",
                "dual_coefficients", "residual_l2", "threshold", "actual_log_probs",
                "target_minus_actual", "satisfies_fixed_threshold", "duplicate_of",
                "installed_parameter_buffer_sha256", "parent_restored", "model_forward_attempted",
                "restored_parameter_buffer_sha256",
                "model_forward_completed", "error_type", "error", "reason",
                "first_inference_difference_from_original")
    for name, arm in correction["arms"].items():
        points = []
        for point in arm["points"]:
            item = {key: point[key] for key in selected if key in point}
            for key in ("installation_details_artifact",):
                if key in point:
                    item[key] = {**point[key], "filename": "correction/" + point[key]["filename"]}
            if "observation" in point:
                saved = point["observation"]["artifact"]
                item["observation_artifact"] = {**saved, "filename": "correction/" + saved["filename"]}
            points.append(item)
        arms[name] = {key: arm[key] for key in
                      ("name", "epsilon", "target_log_probs", "status", "solved",
                       "evaluated_points", "parent_restored", "wall_seconds", "cpu_seconds")}
        arms[name]["points"] = points
    return {"status": correction["status"], "protocol_completed": correction["protocol_completed"],
            "all_targets_solved": correction["all_targets_solved"], "arms": arms,
            "parent_before_log_probs": correction["parent_before"]["log_probs"],
            "parent_after_log_probs": correction["parent_after"]["log_probs"],
            "parent_control_exact_repeat": correction["parent_control_exact_repeat"],
            "RN32_contraction_proved": False}



def execute(args):
    wall, cpu = time.perf_counter(), time.process_time()
    output, identity = Path(args.out), None
    stage, modules, loader_counts = "source_admission", {}, {"calls_started": 0, "calls_completed": 0}
    core_output = output / "correction"
    try:
        manifest, receipt = source_admission(args)
        pins = manifest["files"]
        # The stdlib launcher and this child checked every source before
        # compiling helpers that import NumPy or Torch.
        protocol = json.loads((HERE / "PROTOCOL.json").read_text())
        require(sha(HERE.parent / "SOURCE_FREEZE.json") == protocol["reference_source_freeze_sha256"] and
                sha(HERE.parent / "PROTOCOL.json") == protocol["original_protocol_sha256"],
                "original full-parameter registration differs")
        for name, relative in (("inverse_math", "../inverse_math.py"),
                               ("parameter_identity", "../parameter_identity.py"),
                               ("full_parameter_probe", "../full_parameter_probe.py"),
                               ("frozen_j_math", "frozen_j_math.py"),
                               ("pft_correction_core", "correction_core.py"),
                               ("pft_correction_forward", "../../calibration_forward/calibration_forward.py"),
                               ("pft_correction_support", "../run_full_parameter.py")):
            modules[name] = load_verified(name, HERE / relative, pins[relative])
        forward, support = modules["pft_correction_forward"], modules["pft_correction_support"]
        forward_root = HERE.parent.parent / "calibration_forward"
        forward_protocol = json.loads((forward_root / "PROTOCOL.json").read_text())
        original_protocol = json.loads((HERE.parent / "PROTOCOL.json").read_text())
        for key in ("model_sha256", "config_sha256", "input_manifest_sha256",
                    "calibration_splits", "original_worker_sha256"):
            require(protocol[key] == forward_protocol[key] == original_protocol[key],
                    "input or worker pin changed: " + key)
        identities = {str(HERE / "SOURCE_FREEZE.json"): {"sha256": args.source_manifest_sha256,
                       "bytes": (HERE / "SOURCE_FREEZE.json").stat().st_size}}
        identities.update({item["path"]: {"sha256": item["sha256"], "bytes": item["bytes"]}
                           for item in receipt["files"].values()})
        runtime = forward.load_pinned_runtime(types.SimpleNamespace(
            source_manifest=str(forward_root / "SOURCE_FREEZE.json"),
            source_manifest_sha256=protocol["forward_source_manifest_sha256"]), forward_protocol, identities)
        write_new(output / "STARTED.json", {"protocol_id": protocol["id"], "complete": False,
            "source_manifest_sha256": args.source_manifest_sha256,
            "reference_result_sha256": protocol["reference_result_sha256"],
            "source_checked_before_ml_import": True, "automatic_retry": False})
        stage = "original_result_and_Jacobian_admission"
        raw, reference, blocks, parent_path, reference_admission = admit_reference(
            args.reference_run, protocol, modules["inverse_math"])
        write_new(output / "JACOBIAN_ADMISSION.json", reference_admission)
        stage = "original_input_admission"
        forward.admit(args.model, protocol["model_sha256"], identities)
        forward.admit(args.config, protocol["config_sha256"], identities)
        panels = forward.load_calibration_inputs(args.inputs, forward_protocol, identities)
        import numpy as np
        with np.load(parent_path, allow_pickle=False) as original_parent:
            rows = np.asarray(protocol["observation_rows"], dtype=np.int64)
            require(np.array_equal(original_parent["observation_contexts"],
                                    panels["adaptation_calibration"]["contexts"][rows]) and
                    np.array_equal(original_parent["observation_labels"],
                                    panels["adaptation_calibration"]["labels"][rows]),
                    "original two observations do not match the pinned input rows")
        write_new(output / "INPUT_AND_SOURCE_ADMISSION.json", identities)
        require(all(os.environ.get(name) == "4" for name in
                    ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS")) and
                os.environ.get("HF_HUB_OFFLINE") == "1" and os.environ.get("TRANSFORMERS_OFFLINE") == "1",
                "fixed pre-start CPU/offline environment required")
        import torch
        require(str(torch.__version__) == protocol["required_torch"] and
                torch.version.cuda is None and torch.version.hip is None, "qualified CPU Torch required")
        stage = "original_parent_loader"
        runtime.set_threads()
        loader_counts["calls_started"] += 1
        model, model_meta = runtime.load_model(types.SimpleNamespace(model=args.model, config=args.config))
        loader_counts["calls_completed"] += 1
        loader_counts["actual_internal_probes"] = model_meta["canonical_last_readout_parity"]
        require(model_meta["parent_parameter_sha256"] == reference["model"]["parent_parameter_sha256"],
                "full parent parameter SHA differs from original run")
        identity = modules["parameter_identity"].FullParameterIdentity(model)
        require(identity.check_parent() and identity.parent_sha ==
                reference["experiment"]["state_identity"]["full_parameter_buffer_sha256"],
                "full parent parameter/buffer initial state differs")
        write_new(output / "PARENT_STATE_STARTED.json", identity.metadata())
        stage = "registered_frozen_J_correction"
        correction = modules["pft_correction_core"].run_correction(model, identity, blocks, parent_path, raw,
            protocol, modules["full_parameter_probe"], modules["inverse_math"], core_output)
        counts = validate_counts(correction, protocol)
        stage = "final_state_and_input_recheck"
        require(identity.check_parent() and runtime.parameter_sha(model) == model_meta["parent_parameter_sha256"],
                "final full parent state differs")
        for path, item in identities.items():
            require(sha(Path(path)) == item["sha256"], "input/source changed during run: " + path)
        recheck_reference(reference_admission)
        final_state = {"verified": True, "full_parameter_buffer_sha256": identity.parent_sha,
                       "full_parameter_sha256": runtime.parameter_sha(model),
                       "restorations": len(identity.restorations)}
        write_new(output / "PARENT_STATE_FINISHED.json", final_state)
        result = {"schema": "pft.frozen-j-correction.execution-result.v1", "protocol_id": protocol["id"],
            "complete": correction["complete"] is True and correction["parent_parameters_and_buffers_restored"] is True,
            "protocol_completed": correction["protocol_completed"],
            "all_targets_solved": correction["all_targets_solved"],
            "parent_parameters_and_buffers_restored": True, "initial_parent_state_verified": True,
            "source_manifest_sha256": args.source_manifest_sha256,
            "reference_result_sha256": protocol["reference_result_sha256"],
            "external_source_admission_sha256": args.admission_receipt_sha256,
            "correction_result_artifact": artifact(core_output / "CORRECTION_RESULT.json", output),
            "jacobian_admission_artifact": artifact(output / "JACOBIAN_ADMISSION.json", output),
            "input_source_admission_artifact": artifact(output / "INPUT_AND_SOURCE_ADMISSION.json", output),
            "jacobian_parameter_blocks": len(blocks),
            "jacobian_F64_array_bytes": reference_admission["F64_array_bytes"],
            "counts": counts, "loader": loader_counts, "summary": compact_correction(correction),
            "parent_state": final_state, "model": model_meta,
            "cost": {"wall_seconds": time.perf_counter() - wall, "cpu_seconds": time.process_time() - cpu,
                     "peak_rss": support.peak_rss(),
                     "scope": "complete ML checks, loader, old J reads, correction and restoration; launcher/outer costs separate"},
            "automatic_retry": False, "original_reference_data_modified": False,
            "final_data_loaded": False, "new_training_or_quality_claim": False,
            "kernel_change_or_curvature_bound_inferred_without_measurement": False}
        write_new(output / "FROZEN_J_CORRECTION_RESULT.json", result)
        return result
    except Exception as error:
        restoration = {"attempted": identity is not None, "verified": False}
        if identity is not None:
            try:
                identity.restore("correction_harness_exception")
                restoration.update(verified=identity.check_parent(), full_parameter_buffer_sha256=identity.parent_sha)
            except Exception as restore_error:
                restoration["error"] = repr(restore_error)
        core_record = core_output / "CORRECTION_RESULT.json"
        write_new(output / "FAILED.json", {"complete": False, "stage": stage,
            "error_type": type(error).__name__, "error": str(error), "traceback": traceback.format_exc(),
            "restoration": restoration, "loader_counts": loader_counts,
            "core_result_artifact": artifact(core_record, output) if core_record.is_file() else None,
            "wall_seconds": time.perf_counter() - wall, "cpu_seconds": time.process_time() - cpu,
            "automatic_retry": False})
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    for name in ("model", "config", "inputs", "reference-run", "source-manifest-sha256",
                 "admission-receipt-sha256", "out"):
        parser.add_argument("--" + name, required=True)
    result = execute(parser.parse_args())
    print(json.dumps({"complete": result["complete"], "all_targets_solved": result["all_targets_solved"], "parent_restored":
                      result["parent_parameters_and_buffers_restored"],
                      "result": "FROZEN_J_CORRECTION_RESULT.json"}, sort_keys=True), flush=True)
    return 0 if result["complete"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
