"""Admitted one-shot CPU attribution; the registered original experiments stay intact."""
import argparse
import hashlib
import json
import os
from pathlib import Path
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


def load_verified(name, path, expected):
    require(name not in sys.modules, "unexpected preimported module: " + name)
    path = regular(path)
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == expected, "source changed before compile: " + name)
    module = types.ModuleType(name)
    module.__file__ = str(path)
    sys.modules[name] = module
    exec(compile(raw, str(path), "exec"), module.__dict__)
    return module


def source_admission(args):
    output = Path(args.out)
    require(output.is_absolute() and output.is_dir() and
            sorted(item.name for item in output.iterdir()) == ["SOURCE_ADMISSION.json"],
            "new launcher-created admission-only output required")
    path = output / "SOURCE_ADMISSION.json"
    require(sha(path) == args.admission_receipt_sha256, "source admission receipt changed")
    raw = regular(HERE / "SOURCE_FREEZE.json").read_bytes()
    require(hashlib.sha256(raw).hexdigest() == args.source_manifest_sha256, "source manifest changed")
    manifest = json.loads(raw)
    launcher = load_verified("pft_attribution_launcher", HERE / "launch_attribution.py",
                             manifest["files"]["launch_attribution.py"])
    receipt = launcher.verify_bundle(HERE, args.source_manifest_sha256)
    require(receipt == json.loads(path.read_text()) and receipt["verification_before_ml_interpreter_start"],
            "source/runtime admission receipt differs")
    return manifest, receipt


def validate_counts(core, protocol, historical):
    require(core["schema"] == "pft.forward-rounding-attribution.core-result.v1" and
            core["complete"] is True and core["protocol_completed"] is True,
            "completed fixed attribution protocol required")
    for name in ("parent_parameters_and_buffers_restored", "original_parent_unchanged",
                 "clone_parameters_and_buffers_restored"):
        require(core[name] is True, "restoration/state invariant failed: " + name)
    totals = core["forward_totals"]
    for kind, expected in (("clone", 14), ("original_f32", 2)):
        counts = totals[kind]
        require(counts["calls_started"] == counts["calls_completed"] == expected and
                counts["prompts_started"] == 2 * expected and
                counts["input_token_visits_started"] == 256 * expected,
                "registered ordinary forward count differs: " + kind)
    for name in ("new_reverse_autograd_calls", "new_jvp_calls", "new_section_linear_solves"):
        require(core["counts"][name] == 0, "forbidden extra derivative/solve work: " + name)
    require(core["counts"]["clone_installations_started"] ==
            core["counts"]["clone_installations_completed"] == 12 and
            core["original_model_candidate_installations"] == 0, "fixed clone-only installation count differs")
    require(len(core["points"]) == len(historical["points"]) == 6 and len(core["parent_controls"]) == 4,
            "six fixed point pairs and four parent controls required")
    require([point["label"] for point in core["points"]] ==
            [point["label"] for point in historical["points"]], "fixed point order changed")
    require(core["raw_parameter_arrays_saved"] is False, "parameter-array persistence forbidden")
    return {"forward_totals": totals, "new_derivative_and_solve_calls": {
        name: core["counts"][name] for name in
        ("new_reverse_autograd_calls", "new_jvp_calls", "new_section_linear_solves")},
        "clone_installations_started": 12, "clone_installations_completed": 12,
        "original_model_candidate_installations": 0,
        "ordinary_calls": 16, "ordinary_prompts": 32, "ordinary_input_token_visits": 4096,
        "loader_probes_reported_separately": True}


def compact_points(core):
    keys = ("arm", "index", "label", "epsilon", "status", "section_z", "stored_dual_coefficients",
            "stored_K_times_dual_minus_z", "target_log_probs", "historical_F32_log_probs",
            "historical_observation_artifact", "attribution", "branches", "full_vocab_output_differences",
            "clone_parent_restored", "original_parent_unchanged", "artifact")
    return [{key: point[key] for key in keys if key in point} for point in core["points"]]


def execute(args):
    wall, cpu = time.perf_counter(), time.process_time()
    output, identity, io_module = Path(args.out), None, None
    core_output, stage = output / "attribution", "source_admission"
    modules, loader_counts = {}, {"calls_started": 0, "calls_completed": 0}
    try:
        manifest, receipt = source_admission(args)
        pins = manifest["files"]
        protocol = json.loads((HERE / "PROTOCOL.json").read_text())
        require(str(Path(args.reference_run)) == protocol["reference_run_directory"] and
                str(Path(args.correction_run)) == protocol["correction_run_directory"],
                "registered original and correction directories required")
        require(sha(HERE.parent / "SOURCE_FREEZE.json") == protocol["reference_source_freeze_sha256"] and
                sha(HERE.parent / "PROTOCOL.json") == protocol["original_protocol_sha256"] and
                sha(HERE.parent / "frozen_j_correction/SOURCE_FREEZE.json") ==
                protocol["correction_source_freeze_sha256"], "old registration/source identities differ")
        # All 24 bundled sources and both inspected runtime files were admitted
        # before helpers that import NumPy or Torch can be compiled.
        for name, relative in (
                ("pft_attribution_admission", "admission.py"),
                ("inverse_math", "../inverse_math.py"), ("parameter_identity", "../parameter_identity.py"),
                ("full_parameter_probe", "../full_parameter_probe.py"),
                ("attribution_math", "attribution_math.py"), ("promoted_state", "promoted_state.py"),
                ("pft_attribution_core", "attribution_core.py"),
                ("pft_attribution_forward", "../../calibration_forward/calibration_forward.py"),
                ("pft_attribution_support", "../run_full_parameter.py"),
                ("pft_attribution_reference", "../frozen_j_correction/run_correction.py")):
            modules[name] = load_verified(name, HERE / relative, pins[relative])
        io_module = modules["pft_attribution_admission"]
        write = lambda filename, value: io_module.write_auxiliary(output, filename, value)
        forward, support = modules["pft_attribution_forward"], modules["pft_attribution_support"]
        old_helpers = modules["pft_attribution_reference"]
        forward_root = HERE.parent.parent / "calibration_forward"
        forward_protocol = json.loads((forward_root / "PROTOCOL.json").read_text())
        original_protocol = json.loads((HERE.parent / "PROTOCOL.json").read_text())
        for key in ("model_sha256", "config_sha256", "input_manifest_sha256",
                    "calibration_splits", "original_worker_sha256"):
            require(protocol[key] == forward_protocol[key] == original_protocol[key],
                    "original input/worker pin changed: " + key)
        identities = {str(HERE / "SOURCE_FREEZE.json"): {
            "sha256": args.source_manifest_sha256, "bytes": (HERE / "SOURCE_FREEZE.json").stat().st_size}}
        for group in ("files", "runtime_files"):
            identities.update({item["path"]: {"sha256": item["sha256"], "bytes": item["bytes"]}
                               for item in receipt[group].values()})
        runtime = forward.load_pinned_runtime(types.SimpleNamespace(
            source_manifest=str(forward_root / "SOURCE_FREEZE.json"),
            source_manifest_sha256=protocol["forward_source_manifest_sha256"]), forward_protocol, identities)
        write("STARTED.json", {"protocol_id": protocol["id"], "complete": False,
            "source_manifest_sha256": args.source_manifest_sha256,
            "reference_result_sha256": protocol["reference_result_sha256"],
            "correction_result_sha256": protocol["correction_result_sha256"],
            "source_checked_before_ml_import": True, "automatic_retry": False})
        stage = "original_result_and_Jacobian_admission"
        raw, reference, blocks, parent_path, reference_admission = old_helpers.admit_reference(
            args.reference_run, protocol, modules["inverse_math"])
        write("JACOBIAN_ADMISSION.json", reference_admission)
        stage = "six_historical_points_admission"
        historical = io_module.admit_correction(args.correction_run, protocol, reference)
        write("HISTORICAL_ADMISSION.json", historical["admission"])
        stage = "original_input_admission"
        forward.admit(args.model, protocol["model_sha256"], identities)
        forward.admit(args.config, protocol["config_sha256"], identities)
        panels = forward.load_calibration_inputs(args.inputs, forward_protocol, identities)
        import numpy as np
        with np.load(parent_path, allow_pickle=False) as parent:
            rows = np.asarray(protocol["observation_rows"], dtype=np.int64)
            require(np.array_equal(parent["observation_contexts"], panels["adaptation_calibration"]["contexts"][rows])
                    and np.array_equal(parent["observation_labels"], panels["adaptation_calibration"]["labels"][rows]),
                    "original fixed two observations differ from pinned calibration rows")
        write("INPUT_AND_SOURCE_ADMISSION.json", identities)
        require(all(os.environ.get(name) == "4" for name in
                    ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS")) and
                os.environ.get("HF_HUB_OFFLINE") == "1" and os.environ.get("TRANSFORMERS_OFFLINE") == "1",
                "fixed pre-start CPU/offline environment required")
        import torch
        import transformers
        require(str(torch.__version__) == protocol["required_torch"] and
                transformers.__version__ == protocol["required_transformers"] and
                torch.version.cuda is None and torch.version.hip is None, "qualified CPU package versions required")
        bindings = io_module.bind_installed_sources(protocol, receipt)
        write("LOADED_RUNTIME_SOURCE_BINDINGS.json", bindings)
        stage = "original_parent_loader"
        runtime.set_threads()
        loader_counts["calls_started"] += 1
        model, model_meta = runtime.load_model(types.SimpleNamespace(model=args.model, config=args.config))
        loader_counts["calls_completed"] += 1
        loader_counts["actual_internal_probes"] = model_meta["canonical_last_readout_parity"]
        require(model_meta["parent_parameter_sha256"] == reference["model"]["parent_parameter_sha256"],
                "full parent parameters differ from original run")
        identity = modules["parameter_identity"].FullParameterIdentity(model)
        initial = identity.metadata()
        require(identity.check_parent() and identity.parent_sha ==
                reference["experiment"]["state_identity"]["full_parameter_buffer_sha256"] and
                initial["canonical_parameter_tensors"] == protocol["expected_parameter_tensors"] and
                initial["canonical_parameter_elements"] == protocol["expected_parameter_elements"] and
                initial["buffer_tensors"] == protocol["expected_buffer_tensors"], "original full parent identity differs")
        write("PARENT_STATE_STARTED.json", initial)
        stage = "registered_forward_rounding_attribution"
        result_core = modules["pft_attribution_core"].run_attribution(model, identity, blocks, parent_path, raw,
            historical, protocol, modules["full_parameter_probe"], modules["inverse_math"], core_output)
        counts = validate_counts(result_core, protocol, historical)
        stage = "final_state_and_input_recheck"
        require(identity.check_parent() and runtime.parameter_sha(model) == model_meta["parent_parameter_sha256"],
                "final original parameter/buffer state differs")
        for path, item in identities.items():
            require(sha(Path(path)) == item["sha256"], "input/source changed during attribution: " + path)
        old_helpers.recheck_reference(reference_admission)
        io_module.recheck_historical(historical["admission"])
        require(io_module.bind_installed_sources(protocol, receipt) == bindings, "runtime module binding changed")
        final_state = {"verified": True, "full_parameter_buffer_sha256": identity.parent_sha,
                       "full_parameter_sha256": runtime.parameter_sha(model), "restorations": len(identity.restorations)}
        write("PARENT_STATE_FINISHED.json", final_state)
        require(io_module.tree_bytes(core_output) <= protocol["core_output_bytes"], "core disk budget exceeded")
        result = {"schema": "pft.forward-rounding-attribution.execution-result.v1", "protocol_id": protocol["id"],
            "complete": True, "protocol_completed": result_core["protocol_completed"],
            "initial_parent_state_verified": True, "parent_parameters_and_buffers_restored": True,
            "original_parent_unchanged": result_core["original_parent_unchanged"],
            "clone_parameters_and_buffers_restored": result_core["clone_parameters_and_buffers_restored"],
            "source_manifest_sha256": args.source_manifest_sha256,
            "reference_result_sha256": protocol["reference_result_sha256"],
            "correction_result_sha256": protocol["correction_result_sha256"],
            "external_source_admission_sha256": args.admission_receipt_sha256,
            "core_result_artifact": io_module.artifact(core_output / "ATTRIBUTION_CORE_RESULT.json", output),
            "jacobian_admission_artifact": io_module.artifact(output / "JACOBIAN_ADMISSION.json", output),
            "historical_admission_artifact": io_module.artifact(output / "HISTORICAL_ADMISSION.json", output),
            "runtime_binding_artifact": io_module.artifact(output / "LOADED_RUNTIME_SOURCE_BINDINGS.json", output),
            "jacobian_parameter_blocks": len(blocks),
            "jacobian_F64_array_bytes": reference_admission["F64_array_bytes"],
            "counts": counts, "loader": loader_counts, "points": compact_points(result_core),
            "parent_controls": result_core["parent_controls"],
            "control_consistency": result_core["control_consistency"],
            "clone_identity": result_core["clone_identity"], "parent_state": final_state, "model": model_meta,
            "cost": {"wall_seconds_to_result_assembly": time.perf_counter() - wall,
                "cpu_seconds_to_result_assembly": time.process_time() - cpu, "peak_rss": support.peak_rss(),
                "scope": "ML admission, source binding, loader, historical reads, clone experiment and restoration; final serialization is included by launcher/outer"},
            "core_output_bytes_at_assembly": io_module.tree_bytes(core_output),
            "scientific_output_bytes_before_main_result": io_module.tree_bytes(output),
            "automatic_retry": False, "original_reference_data_modified": False,
            "raw_parameter_arrays_saved": False, "all_F64_forward_claim": False,
            "final_data_loaded": False, "new_training_or_quality_claim": False,
            "pure_curvature_or_uniform_error_bound_claim": False}
        write("FORWARD_ROUNDING_ATTRIBUTION_RESULT.json", result)
        return result
    except Exception as error:
        restoration = {"attempted": identity is not None, "verified": False}
        if identity is not None:
            try:
                identity.restore("attribution_harness_exception")
                restoration.update(verified=identity.check_parent(), full_parameter_buffer_sha256=identity.parent_sha)
            except Exception as restore_error:
                restoration["error"] = repr(restore_error)
        failure = {"complete": False, "stage": stage, "error_type": type(error).__name__,
            "error": str(error), "traceback": traceback.format_exc(), "original_parent_restoration": restoration,
            "loader_counts": loader_counts, "wall_seconds": time.perf_counter() - wall,
            "cpu_seconds": time.process_time() - cpu, "automatic_retry": False}
        if io_module is not None:
            core_path = core_output / "ATTRIBUTION_CORE_RESULT.json"
            failure["core_result_artifact"] = io_module.artifact(core_path, output) if core_path.is_file() else None
            io_module.write_auxiliary(output, "FAILED.json", failure)
        elif output.is_dir() and not (output / "FAILED.json").exists():
            raw = (json.dumps(failure, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
            if len(raw) <= 1024**2:
                with (output / "FAILED.json").open("xb") as stream:
                    stream.write(raw)
                    stream.flush()
                    os.fsync(stream.fileno())
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    for name in ("model", "config", "inputs", "reference-run", "correction-run",
                 "source-manifest-sha256", "admission-receipt-sha256", "out"):
        parser.add_argument("--" + name, required=True)
    result = execute(parser.parse_args())
    print(json.dumps({"complete": result["complete"],
        "parent_restored": result["parent_parameters_and_buffers_restored"],
        "clone_restored": result["clone_parameters_and_buffers_restored"],
        "result": "FORWARD_ROUNDING_ATTRIBUTION_RESULT.json"}, sort_keys=True), flush=True)
    return 0 if result["complete"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
