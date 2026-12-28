"""Source-admitted, one-shot CPU execution of the registered protected two-token boundary."""
import argparse
import hashlib
import importlib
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
    require(path.is_absolute() and path.is_file() and
            not any(item.is_symlink() for item in (path, *path.parents)), "absolute non-symlink regular file required")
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
    receipt_path = output / "SOURCE_ADMISSION.json"
    require(sha(receipt_path) == args.admission_receipt_sha256, "source receipt differs")
    raw = regular(HERE / "SOURCE_FREEZE.json").read_bytes()
    require(hashlib.sha256(raw).hexdigest() == args.source_manifest_sha256, "source manifest differs")
    manifest = json.loads(raw)
    launcher = load_verified("pft_two_token_protected_launcher", HERE / "launch_protected.py",
                             manifest["files"]["launch_protected.py"])
    receipt = launcher.verify_bundle(HERE, args.source_manifest_sha256)
    require(receipt == json.loads(receipt_path.read_text()), "source/runtime admission changed")
    return manifest, receipt, launcher


def bind_runtime_sources(protocol, receipt):
    bindings = {}
    for item in protocol["installed_transformers_sources"]:
        module = importlib.import_module(item["module"])
        path = regular(module.__file__)
        admitted = receipt["runtime_files"][item["module"]]
        require(str(path) == admitted["path"] == item["path"] and
                path.stat().st_size == admitted["bytes"] == item["bytes"] and
                sha(path) == admitted["sha256"] == item["sha256"], "loaded Transformer source binding differs")
        bindings[item["module"]] = {**admitted, "loaded_module_file": str(path)}
    return bindings


def validate_counts(core, protocol):
    counts = core["forward_counts"]
    require(core["protocol_completed"] and core["parent_restored"], "complete restored protocol required")
    stages = ["parent_prefix_1", "parent_prefix_2", "parent_protection"]
    prompts, visits, installations = 18, 2305, 0
    if core["construction_accepted"]:
        stages += ["candidate_greedy_1"]
        prompts += 1
        visits += 128
        if core["greedy_steps"][0]["argmax"] == protocol["target"]["first_token"]:
            stages.append("candidate_greedy_2")
            prompts += 1
            visits += 129
        stages.append("candidate_protection")
        prompts += 16
        visits += 16 * 128
        installations = 1
    require([record["stage"] for record in counts["stages"]] == stages and
            all(record["completed"] for record in counts["stages"]), "registered forward order/completion differs")
    for name, expected in (("calls", len(stages)), ("prompts", prompts), ("input_token_visits", visits)):
        require(counts[name + "_started"] == counts[name + "_completed"] == expected,
                "actual forward accounting differs: " + name)
    require(counts["model_invocations_started"] == counts["model_invocations_returned"] == len(stages),
            "actual model invocation/return accounting differs")
    require(core["counts"]["candidate_installations_started"] ==
            core["counts"]["candidate_installations_completed"] == installations,
            "one-shot installation accounting differs")
    require(core["counts"]["new_reverse_autograd_calls"] == core["counts"]["new_jvp_calls"] == 0 and
            core["counts"]["original_full_parameter_J_loaded"] is False and
            core["counts"]["new_unprotected_comparison_solves"] == 0, "extra derivative/J work forbidden")
    require(core["construction"]["linear_solves_started"] <= 1 and
            core["construction"]["linear_solves_completed"] <= 1, "extra Gram solve forbidden")
    return {"verified": True, "ordinary_forwards": len(stages), "ordinary_prompts": prompts,
            "ordinary_input_token_visits": visits, "candidate_installations": installations,
            "loader_probes_counted_separately": True}


def execute(args):
    wall, cpu = time.perf_counter(), time.process_time()
    output, identity, auxiliary = Path(args.out), None, None
    stage, loader_counts = "source_admission", {"calls_started": 0, "calls_completed": 0}
    core_artifact, phase_cost = None, {}
    try:
        manifest, receipt, launcher = source_admission(args)
        pins = manifest["files"]
        protocol = json.loads((HERE / "PROTOCOL.json").read_text())
        modules = {}
        for name, relative in (
                ("boundary_io", "../two_token_boundary/boundary_io.py"),
                ("boundary_math", "../two_token_boundary/boundary_math.py"),
                ("inverse_math", "../full_parameter_inverse/inverse_math.py"),
                ("parameter_identity", "../full_parameter_inverse/parameter_identity.py"),
                ("natural_protocol", "../calibration_forward/original_worker/natural_protocol.py"),
                ("natural_runtime", "../calibration_forward/original_worker/natural_runtime.py"),
                ("pft_two_token_protected_calibration", "../calibration_forward/calibration_forward.py"),
                ("boundary_observer", "../two_token_boundary/boundary_observer.py"),
                ("protected_math", "protected_math.py"), ("protected_core", "protected_core.py")):
            modules[name] = load_verified(name, HERE / relative, pins[relative])
        io_module = modules["boundary_io"]
        auxiliary = io_module.Writer(output, output, protocol["harness_auxiliary_bytes"],
                                     1024**2, include_subdirectories=False)
        auxiliary.json("STARTED.json", {"protocol_id": protocol["id"], "complete": False,
            "source_manifest_sha256": args.source_manifest_sha256,
            "source_checked_before_ml_import": True, "automatic_retry": False})
        phase_cost[stage] = {"wall_seconds": time.perf_counter() - wall,
                             "cpu_seconds": time.process_time() - cpu}
        stage = "pinned_parent_config_and_calibration_admission"
        t, c = time.perf_counter(), time.process_time()
        support, runtime = modules["pft_two_token_protected_calibration"], modules["natural_runtime"]
        identities = {item["path"]: {"sha256": item["sha256"], "bytes": item["bytes"]}
                      for group in ("files", "runtime_files") for item in receipt[group].values()}
        support.admit(args.model, protocol["model_sha256"], identities)
        config_path = support.admit(args.config, protocol["config_sha256"], identities)
        config = json.loads(config_path.read_text())
        require(all(config.get(key) == expected for key, expected in protocol["exact_config_fields"].items()),
                "fixed EOS/architecture/position configuration differs")
        require(str(Path(args.reference_run)) == protocol["reference_run_directory"], "fixed parent result directory required")
        reference_path = support.admit(Path(args.reference_run) / protocol["reference_result_filename"],
                                       protocol["reference_result_sha256"], identities)
        reference = json.loads(reference_path.read_text())
        require(reference["complete"] is True and reference["parent_parameters_and_buffers_restored"] is True,
                "original completed/restored parent run required")
        require(str(Path(args.previous_run)) == protocol["previous_run_directory"], "fixed v1 predecessor directory required")
        previous_path = support.admit(Path(args.previous_run) / protocol["previous_result_filename"],
                                      protocol["predecessor_unprotected_result_sha256"], identities)
        previous = json.loads(previous_path.read_text())
        require(previous["complete"] is True and previous["parent_restored"] is True and
                previous["source_manifest_sha256"] == protocol["predecessor_unprotected_source_freeze_sha256"] and
                previous["reference_result_sha256"] == protocol["reference_result_sha256"] and
                previous["summary"]["generated_tokens"] == [285, 0], "completed exact v1 predecessor differs")
        input_protocol = json.loads((HERE.parent / "calibration_forward/PROTOCOL.json").read_text())
        for key in ("model_sha256", "config_sha256", "input_manifest_sha256", "calibration_splits", "original_worker_sha256"):
            require(input_protocol[key] == protocol[key], "original source/input pin differs: " + key)
        panels = support.load_calibration_inputs(args.inputs, input_protocol, identities)
        import numpy as np
        adaptation, protection = panels["adaptation_calibration"], panels["protection_calibration"]
        require(int(adaptation["labels"][0]) == protocol["prompt"]["expected_label"] == 285,
                "fixed row0 label differs; no replacement allowed")
        prompt = adaptation["contexts"][[0]].copy()
        rows = np.asarray(protocol["protection"]["rows"], dtype=np.int64)
        require(np.array_equal(rows, np.arange(16)), "same first sixteen protection rows required")
        protected_x, protected_y = protection["contexts"][rows].copy(), protection["labels"][rows].copy()
        phase_cost[stage] = {"wall_seconds": time.perf_counter() - t, "cpu_seconds": time.process_time() - c}
        auxiliary.json("INPUT_AND_SOURCE_ADMISSION.json", identities)
        require(all(os.environ.get(key) == "4" for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"))
                and os.environ.get("HF_HUB_OFFLINE") == os.environ.get("TRANSFORMERS_OFFLINE") == "1",
                "fixed prestart CPU/offline environment required")
        import torch
        import transformers
        require(str(torch.__version__) == protocol["required_torch"] and
                transformers.__version__ == protocol["required_transformers"] and
                torch.version.cuda is None and torch.version.hip is None, "qualified CPU packages required")
        auxiliary.json("LOADED_RUNTIME_SOURCE_BINDINGS.json", bind_runtime_sources(protocol, receipt))
        stage = "qualified_parent_loader_and_complete_identity"
        t, c = time.perf_counter(), time.process_time()
        runtime.set_threads()
        loader_counts["calls_started"] += 1
        model, model_meta = runtime.load_model(types.SimpleNamespace(model=args.model, config=args.config))
        loader_counts["calls_completed"] += 1
        loader_counts["actual_internal_probes"] = model_meta["canonical_last_readout_parity"]
        identity = modules["parameter_identity"].FullParameterIdentity(model)
        metadata = identity.metadata()
        require(identity.parent_sha == protocol["parent_full_parameter_buffer_sha256"] ==
                reference["experiment"]["state_identity"]["full_parameter_buffer_sha256"] and
                model_meta["parent_parameter_sha256"] == reference["model"]["parent_parameter_sha256"],
                "original parent parameter/buffer identity differs")
        architecture = protocol["architecture_admission"]
        require(metadata["canonical_parameter_tensors"] == architecture["full_parameter_tensors"] and
                metadata["canonical_parameter_elements"] == architecture["full_parameter_elements"] and
                metadata["buffer_tensors"] == protocol["expected_buffer_tensors"], "full parent tensor schema differs")
        head, embedding = model.get_output_embeddings(), model.get_input_embeddings()
        require(model.__class__.__name__ == "GPTNeoXForCausalLM" and head.bias is None and
                head.weight is identity.parameters["embed_out.weight"] and
                tuple(head.weight.shape) == (50304, 128) and
                head.weight.untyped_storage().data_ptr() != embedding.weight.untyped_storage().data_ptr() and
                model.config.tie_word_embeddings is False and model.config.eos_token_id == 0 and
                model.config.max_position_embeddings == 2048 and model.config.use_cache is False and
                model.config._attn_implementation == "eager" and identity.check_parent(),
                "actual untied/eager/F32 parent architecture failed admission")
        phase_cost[stage] = {"wall_seconds": time.perf_counter() - t, "cpu_seconds": time.process_time() - c}
        auxiliary.json("PARENT_STATE_STARTED.json", metadata)
        core_output = output / "protected_boundary"
        core_output.mkdir(mode=0o700, exist_ok=False)
        writer = io_module.Writer(core_output, output, protocol["core_output_bytes"], protocol["maximum_file_bytes"])
        observer = modules["boundary_observer"].Observer(model, protocol, writer)
        guard = modules["boundary_observer"].CandidateGuard(identity)
        row_identity = runtime.ParentIdentity(model, np.asarray([0, 285], dtype=np.int64))
        stage = "registered_two_token_protected_core"
        core, core_artifact = modules["protected_core"].run_protected_boundary(
            identity, row_identity, observer, guard, prompt, protected_x, protected_y, protocol, writer)
        counts = validate_counts(core, protocol) if core["protocol_completed"] and core["parent_restored"] else {
            "verified": False, "actual_partial_counts": core["forward_counts"]}
        stage = "final_source_input_and_state_recheck"
        t, c = time.perf_counter(), time.process_time()
        final_parent = bool(identity.check_parent())
        require(runtime.parameter_sha(model) == model_meta["parent_parameter_sha256"], "final parent parameter SHA differs")
        require(launcher.verify_bundle(HERE, args.source_manifest_sha256) == receipt, "admitted source changed during execution")
        for filename, item in identities.items():
            require(sha(filename) == item["sha256"] and Path(filename).stat().st_size == item["bytes"],
                    "admitted input/source changed during execution: " + filename)
        phase_cost[stage] = {"wall_seconds": time.perf_counter() - t, "cpu_seconds": time.process_time() - c}
        result = {"schema": "pft.two-token-protected-boundary.execution-result.v1", "protocol_id": protocol["id"],
            "complete": bool(core["complete"] and final_parent), "protocol_completed": core["protocol_completed"],
            "target_boundary_solved": core["target_boundary_solved"],
            "protected_top1_preserved": core["protected_top1_preserved"],
            "protected_logit_drift_passed": core["protected_logit_drift_passed"],
            "protected_nll_consistency_passed": core["protected_nll_consistency_passed"],
            "protected_boundary_solved": core["protected_boundary_solved"],
            "joint_boundary_solved": core["joint_boundary_solved"],
            "parent_restored": bool(core["parent_restored"] and final_parent),
            "initial_parent_state_verified": core.get("initial_parent_state_verified", False),
            "source_manifest_sha256": args.source_manifest_sha256,
            "reference_result_sha256": protocol["reference_result_sha256"],
            "predecessor_unprotected_result_sha256": protocol["predecessor_unprotected_result_sha256"],
            "approved_plan_sha256": protocol["approved_plan_sha256"],
            "input_and_source_identities": identities, "model": model_meta,
            "core_result_artifact": core_artifact, "counts": counts,
            "summary": {key: core[key] for key in ("status", "target_tokens", "generated_tokens",
                "stopped_on_newly_emitted_eos", "construction_accepted")},
            "loader_counts": loader_counts, "phase_cost": phase_cost,
            "cost_before_final_result": {"wall_seconds": time.perf_counter() - wall,
                "cpu_seconds": time.process_time() - cpu, "auxiliary_io": dict(auxiliary.cost),
                "final_serialization_covered_by_launcher_and_outer_cost": True},
            "automatic_retry": False, "final_data_loaded": False, "fresh_holdout_claim": False,
            "old_logprob_tolerance_changed": False, "old_logprob_success_inferred": False,
            "raw_full_parameter_or_head_arrays_saved": False, "model_files_modified": False,
            "historical_weight_recovery_claim": False, "training_acceleration_claim": False,
            "whole_model_global_optimum_claim": False, "decentralized_execution_claim": False}
        for key in ("construction", "greedy_steps", "installation", "parent_protection_metrics",
                    "candidate_protection_metrics", "protection_assessment", "failure"):
            if key in core:
                result["summary"][key] = core[key]
        auxiliary.json("TWO_TOKEN_PROTECTED_BOUNDARY_RESULT.json", result)
        return result
    except BaseException as error:
        restoration = {"attempted": identity is not None, "verified": False}
        if identity is not None:
            try:
                identity.restore("two_token_protected_harness_failure")
                restoration.update(verified=identity.check_parent(), full_parameter_buffer_sha256=identity.parent_sha)
            except BaseException as restore_error:
                restoration["error"] = repr(restore_error)
        failure = {"complete": False, "stage": stage, "error_type": type(error).__name__, "error": str(error),
                   "traceback": traceback.format_exc(), "parent_restoration": restoration,
                   "loader_counts": loader_counts, "core_result_artifact": core_artifact,
                   "wall_seconds": time.perf_counter() - wall, "cpu_seconds": time.process_time() - cpu,
                   "automatic_retry": False}
        if auxiliary is not None:
            auxiliary.json("FAILED.json", failure)
        elif output.is_dir() and not (output / "FAILED.json").exists():
            raw = (json.dumps(failure, sort_keys=True, indent=2) + "\n").encode()
            if len(raw) <= 1024**2:
                with (output / "FAILED.json").open("xb") as stream:
                    stream.write(raw)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    for name in ("model", "config", "inputs", "reference-run", "previous-run", "source-manifest-sha256",
                 "admission-receipt-sha256", "out"):
        parser.add_argument("--" + name, required=True)
    result = execute(parser.parse_args())
    print(json.dumps({key: result[key] for key in
        ("complete", "protocol_completed", "target_boundary_solved", "protected_top1_preserved", "protected_logit_drift_passed",
         "protected_nll_consistency_passed", "protected_boundary_solved", "joint_boundary_solved", "parent_restored")},
        sort_keys=True), flush=True)
    return 0 if result["complete"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
