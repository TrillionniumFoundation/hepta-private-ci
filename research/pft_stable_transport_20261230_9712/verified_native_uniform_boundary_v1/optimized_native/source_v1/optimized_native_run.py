"""Independent, frozen, one-pass native validation of the existing optimized weights."""
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import sys
import time
import types

PREFIX = "OPTIMIZED_NATIVE_"


def bootstrap_snapshot(path, expected, trace):
    work = trace["work"]
    work["bootstrap_file_reads_attempted"] = work.get("bootstrap_file_reads_attempted", 0) + 1
    path = Path(path)
    if not path.is_absolute() or path.is_symlink() or path.name != expected["name"] or not 0 < expected["bytes"] <= 1048576:
        raise ValueError("bootstrap_source_identity_invalid")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as stream:
        raw = stream.read(expected["bytes"] + 1)
        work["bootstrap_file_bytes_read"] = work.get("bootstrap_file_bytes_read", 0) + len(raw)
    if len(raw) != expected["bytes"] or hashlib.sha256(raw).hexdigest() != expected["sha256"]:
        raise ValueError("bootstrap_source_bytes_changed")
    work["bootstrap_file_reads_completed"] = work.get("bootstrap_file_reads_completed", 0) + 1
    return raw


def module_from_bytes(name, raw, filename):
    module = types.ModuleType(name)
    module.__file__ = str(filename)
    exec(compile(raw, str(filename), "exec"), module.__dict__)
    return module


def save_json(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return {"name": path.name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def file_record(path):
    raw = path.read_bytes()
    return {"name": path.name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def progress(out, trace):
    raw = (json.dumps(trace, sort_keys=True, allow_nan=False) + "\n").encode()
    temporary = out / ".progress_next"
    with temporary.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, out / (PREFIX + "PROGRESS.private.json"))


def load_torch():
    import torch
    if str(torch.__version__) != "2.13.0+cpu" or torch.version.cuda is not None or torch.version.hip is not None:
        raise ValueError("original_Torch_2_13_CPU_required")
    torch.set_num_threads(1)
    if torch.get_num_interop_threads() != 1:
        torch.set_num_interop_threads(1)
    return torch


def execute(request, torch_provider=load_torch):
    started = time.perf_counter()
    before = resource.getrusage(resource.RUSAGE_SELF)
    out = Path(request["out_dir"])
    names = ["RESULTS.public.json", "WITNESS.private.json", "ARRAYS.private.npz", "FINAL_PARAMETERS.private.npz",
             "PARAMETER_MANIFEST.json", "PROGRESS.private.json"]
    if not out.is_absolute() or not out.is_dir() or any((out / (PREFIX + name)).exists() for name in names):
        raise ValueError("new_operator_owned_output_required")
    trace = {"status": "running", "phase": "bootstrap", "work": {"baseline_scorer_forwards_started": 0, "baseline_scorer_forwards_returned": 0, "candidate_scorer_forwards_started": 0, "candidate_scorer_forwards_returned": 0, "torch_imports_attempted": 0, "torch_imports_completed": 0}}
    record = {"schema": "hepta.optimized_native.result.v1", "status": "failed",
              "encoder_forwards": 0, "new_candidates_constructed": 0, "production_writes": 0,
              "f64_reference_forwards": 0, "strict_real_probability_bound_completed": False,
              "data_previously_exposed": True}
    private = {"schema": "hepta.optimized_native.private_diagnostics.v1"}
    core = None
    binding = None
    protocol = None
    source_root = Path(__file__).parent
    source_snapshots = None
    inputs = None
    manifest = None
    state = {}
    arrays = {}
    actual_original = {}
    actual_final = {}
    progress(out, trace)
    try:
        protocol_raw = bootstrap_snapshot(request["protocol_path"], request["protocol_identity"], trace)
        protocol = json.loads(protocol_raw)
        binding_spec = protocol["source_files"]["binding"]
        binding_raw = bootstrap_snapshot(source_root / binding_spec["name"], binding_spec, trace)
        binding = module_from_bytes("optimized_native_binding", binding_raw, source_root / binding_spec["name"])
        protocol = binding.parse_json(protocol_raw)
        binding.validate_protocol(protocol)
        if set(request["inputs"]) != binding.ROLES:
            raise ValueError("exact_operator_input_roles_required")
        source_snapshots = {role: binding.read_bound(str(source_root / spec["name"]), spec, trace)
                            for role, spec in protocol["source_files"].items()}
        record["source_bindings_verified_before_execution"] = True
        inputs = {role: binding.read_bound(request["inputs"][role], protocol["files"][role], trace)
                  for role in sorted(binding.ROLES)}
        documents = binding.verify_documents(protocol, inputs)
        manifest = documents["candidate_manifest"]
        core_spec = protocol["source_files"]["core"]
        core = module_from_bytes("optimized_native_core", source_snapshots["core"], source_root / core_spec["name"])
        np = core.np
        if not np.little_endian:
            raise ValueError("little_endian_native_executor_required")
        trace["work"].update(core.new_trace()["work"])
        trace["phase"] = "array_loading"
        progress(out, trace)
        data = binding.load_arrays(inputs["input"], documents["input_manifest"]["arrays"], binding.INPUT_ARRAYS, np, trace, "input")
        candidate = binding.load_arrays(inputs["candidate"], manifest["candidate_arrays"], set(manifest["candidate_arrays"]), np, trace, "candidate")
        original, final, rows = core.bind_arrays(data, candidate, manifest, trace)
        strict_u = np.array([documents["strict_public"]["head_rule_trace"]["u_binary64"]], dtype=np.float64)
        if not core.bits_equal(candidate["u"], strict_u):
            raise ValueError("candidate_u_not_same_as_strict_head_rule")
        native = core.frozen_native_function(inputs["native_source"].decode("utf-8"))
        trace["phase"] = "torch_import"
        progress(out, trace)
        trace["work"]["torch_imports_attempted"] += 1
        torch = torch_provider()
        trace["work"]["torch_imports_completed"] += 1
        record["torch"] = str(torch.__version__)
        trace["phase"] = "baseline"
        progress(out, trace)
        replayed = core.replay(data, original, final, manifest, native, torch, trace, state, arrays, lambda: progress(out, trace))
        joined = core.combine_outputs(arrays)
        actual_original = core.readback(state["original_parameters"])
        actual_final = core.readback(state["candidate_parameters"])
        native_metrics = core.metrics(joined["candidate_logits"], data["target_slots"])
        floating_gates = native_metrics["all_float64_probability_observations_ge_0_9"] and native_metrics["correct_groups"] == 6
        record.update(replayed, status="replayed", all_native_structural_gates_passed=True,
                      all_native_observation_gates_passed=bool(floating_gates), native_metrics=native_metrics,
                      native_logits_sha256=core.array_record(joined["candidate_logits"])["sha256"],
                      selected_native_preactivation_minimum_float32=float(joined["candidate_z"][..., rows].min()),
                      per_group_shape=[1, 7, 768], numpy=np.__version__, dtype="torch.float32",
                      parent_id=manifest["parent_id"], protocol_identity=request["protocol_identity"],
                      input_sha256=protocol["files"]["input"]["sha256"], candidate_sha256=protocol["files"]["candidate"]["sha256"],
                      source_files=protocol["source_files"], evidence_files=protocol["files"],
                      head_rule_recomputed=False, stored_real_strict_metadata_reused=protocol["files"]["strict_public"],
                      design_floor_6_claim=False, prior_original_parameter_archive=protocol["files"]["original_parameter_archive"])
        if torch.cuda.is_initialized():
            raise ValueError("unexpected_CUDA_initialization")
        trace.update(status="completed", phase="completed")
    except Exception as error:
        trace.update(status="failed", error_type=type(error).__name__)
        private["error"] = {"type": type(error).__name__, "message": str(error)}
        record.update(status="failed", error_type=type(error).__name__, all_native_structural_gates_passed=False,
                      all_native_observation_gates_passed=False)
    finally:
        source_after = False
        inputs_after = False
        if binding is not None and source_snapshots is not None:
            try:
                for spec in protocol["source_files"].values():
                    binding.read_bound(str(source_root / spec["name"]), spec, trace)
                source_after = True
            except Exception as error:
                private["final_source_error"] = {"type": type(error).__name__, "message": str(error)}
        if binding is not None and inputs is not None:
            try:
                for role, spec in protocol["files"].items():
                    binding.read_bound(request["inputs"][role], spec, trace)
                inputs_after = True
            except Exception as error:
                private["final_input_error"] = {"type": type(error).__name__, "message": str(error)}
        if not source_after or not inputs_after:
            trace["status"] = "failed"
            record.update(status="failed", all_native_structural_gates_passed=False, all_native_observation_gates_passed=False)
        record.update(source_bindings_verified_after_execution=source_after, input_bindings_verified_after_execution=inputs_after)
        artifacts = []
        original_records = {}
        final_records = {}
        if core is not None:
            for label, target in [("original_parameters", actual_original), ("candidate_parameters", actual_final)]:
                try:
                    target.update(core.readback(state.get(label, {})))
                except Exception as error:
                    private[label + "_capture_error"] = {"type": type(error).__name__, "message": str(error)}
                    trace["status"] = "failed"
                    record.update(status="failed", all_native_structural_gates_passed=False, all_native_observation_gates_passed=False)
            original_records = {key: core.array_record(value) for key, value in actual_original.items()}
            final_records = {key: core.array_record(value) for key, value in actual_final.items()}
            for name, values in [("ARRAYS.private.npz", core.combine_outputs(arrays)), ("FINAL_PARAMETERS.private.npz", actual_final)]:
                path = out / (PREFIX + name)
                core.np.savez_compressed(path, **values)
                path.chmod(0o600)
                artifacts.append(file_record(path))
        file_bindings = protocol.get("files", {}) if isinstance(protocol, dict) else {}
        parameter_manifest = {"schema": "hepta.optimized_native.actual_parameter_buffers.v1",
            "original_arrays": original_records, "final_arrays": final_records,
            "complete_original_roster": len(original_records) == 10, "complete_final_roster": len(final_records) == 10,
            "prior_original_archive": file_bindings.get("original_parameter_archive"),
            "candidate_sha256": file_bindings.get("candidate", {}).get("sha256"),
            "new_candidate_materializations": 0}
        artifacts.append(save_json(out / (PREFIX + "PARAMETER_MANIFEST.json"), parameter_manifest))
        after = resource.getrusage(resource.RUSAGE_SELF)
        cost = {"wall_seconds": time.perf_counter() - started, "cpu_user_seconds": after.ru_utime - before.ru_utime,
                "cpu_system_seconds": after.ru_stime - before.ru_stime, "peak_rss_kib": after.ru_maxrss,
                "includes_lazy_numpy_and_torch_imports": True, "includes_parameter_and_array_archives": True,
                "excludes_final_JSON_serialization": True, "monetary_cost": None}
        trace["cost"] = cost
        private.update(trace=trace, result_status=record["status"], protocol_identity=request.get("protocol_identity"))
        artifacts.append(save_json(out / (PREFIX + "WITNESS.private.json"), private))
        record.update(trace=trace, cost=cost, artifacts=artifacts, scientific_retry=False,
                      forward_counts_are_original_function_started_calls=True,
                      forward_returned_counts_are_separate=True, fields_archived_from_actual_parameter_tensors=True, complete_final_field_roster_archived=len(final_records) == 10)
        progress(out, trace)
        save_json(out / (PREFIX + "RESULTS.public.json"), record)
    print(json.dumps({"status": record["status"], "all_native_structural_gates_passed": record.get("all_native_structural_gates_passed", False),
                      "all_native_observation_gates_passed": record.get("all_native_observation_gates_passed", False),
                      "work": trace["work"], "cost": record["cost"]}, allow_nan=False))
    return 0 if record.get("all_native_structural_gates_passed") and record.get("all_native_observation_gates_passed") and trace["status"] == "completed" else 1


if __name__ == "__main__":
    os.umask(0o077)
    raise SystemExit(execute(json.load(sys.stdin)))
