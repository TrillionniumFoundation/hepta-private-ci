"""Read-only exact-real softmax audit of sealed binary32 native logits."""
import hashlib
import io
import json
import math
import os
from pathlib import Path
import resource
import stat
import sys
import time
import zipfile
from fractions import Fraction

METHOD = {"precision_bits": 128, "taylor_upper_degree": 32, "taylor_lower_degree": 33,
          "max_difference": 64, "max_reduced_argument": "1/2", "max_fraction_bits": 8192,
          "threshold": "9/10", "groups": 6, "slots": 7}
ROLES = {"native_arrays", "original_input", "native_result", "native_parameter_manifest", "native_operator", "native_protocol"}
OUTPUTS = {"public": "NATIVE_PROBABILITY_RESULTS.public.json",
           "witness": "NATIVE_PROBABILITY_WITNESS.private.json",
           "progress": "NATIVE_PROBABILITY_PROGRESS.private.json"}


def pairs_unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate_JSON_key")
        result[key] = value
    return result


def parse_json(raw):
    def reject(value):
        raise ValueError("nonfinite_JSON_literal")
    return json.loads(raw, object_pairs_hook=pairs_unique, parse_constant=reject)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def file_spec(name, raw):
    return {"name": name, "bytes": len(raw), "sha256": digest(raw)}


def read_bound(path, spec, trace):
    w = trace["work"]
    w["file_reads_attempted"] = w.get("file_reads_attempted", 0) + 1
    p = Path(path)
    if not p.is_absolute() or p.name != spec["name"] or type(spec["bytes"]) is not int or not 0 < spec["bytes"] <= 16777216:
        raise ValueError("bound_file_identity_invalid")
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size != spec["bytes"]:
            raise ValueError("bound_regular_single_link_file_required")
        raw = stream.read(spec["bytes"] + 1)
        w["file_bytes_read"] = w.get("file_bytes_read", 0) + len(raw)
        after = os.fstat(stream.fileno())
    identity = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    if identity(before) != identity(after) or len(raw) != spec["bytes"] or digest(raw) != spec["sha256"]:
        raise ValueError("bound_file_bytes_or_version_changed")
    w["file_reads_completed"] = w.get("file_reads_completed", 0) + 1
    return raw


def validate_protocol(protocol):
    if protocol.get("schema") != "hepta.optimized_native_probability.protocol.v1":
        raise ValueError("wrong_protocol_schema")
    if protocol.get("method") != METHOD or set(protocol.get("bound_files", {})) != ROLES:
        raise ValueError("method_or_input_roster_changed")
    if set(protocol.get("source_files", {})) != {"core", "runner", "operator", "controls"}:
        raise ValueError("source_roster_changed")
    if protocol.get("array_key") != "candidate_logits" or protocol.get("target_key") != "target_slots":
        raise ValueError("array_selection_changed")
    if any(type(protocol.get(k)) is not int or protocol[k] != 0 for k in ("scientific_forwards", "weight_writes")):
        raise ValueError("read_only_scope_changed")
    if protocol.get("scope") != "real_softmax_of_exactly_promoted_sealed_native_F32_logits":
        raise ValueError("probability_scope_changed")
    binding = protocol.get("native_parent_binding", {})
    required = {"schema", "status", "parent_id", "input_sha256", "candidate_sha256", "native_logits_sha256",
                "protocol_identity", "all_native_structural_gates_passed", "all_native_observation_gates_passed",
                "baseline_all_bitwise_equal", "original_parameter_buffers_unchanged", "all_ten_applied_fields_match_expected",
                "nonselected_body_and_head_words_unchanged", "captured_h1_bitwise_unchanged", "complete_final_field_roster_archived",
                "fields_archived_from_actual_parameter_tensors", "source_bindings_verified_before_execution",
                "source_bindings_verified_after_execution", "input_bindings_verified_after_execution",
                "encoder_forwards", "production_writes", "f64_reference_forwards", "new_candidates_constructed",
                "scientific_retry", "calls"}
    if set(binding) != required or binding["all_native_structural_gates_passed"] is not True:
        raise ValueError("complete_native_parent_binding_required")
    if set(protocol.get("expected_field_bindings", {})) != {"original_arrays", "final_arrays"}:
        raise ValueError("complete_parameter_binding_required")
    required_counts = {phase + suffix for phase in ["baseline", "candidate"]
                       for suffix in ["_scorer_forwards_started", "_scorer_forwards_returned", "_groups_verified"]}
    if set(protocol.get("native_count_binding", {})) != required_counts or any(type(v) is not int or v != 6 for v in protocol["native_count_binding"].values()):
        raise ValueError("six_plus_six_native_counts_required")


def exact_json_equal(a, b):
    return json.dumps(a, sort_keys=True, allow_nan=False, separators=(",", ":")) == json.dumps(b, sort_keys=True, allow_nan=False, separators=(",", ":"))


def validate_native_result(native, protocol, documents):
    for key, value in protocol["native_parent_binding"].items():
        if not exact_json_equal(native.get(key), value):
            raise ValueError("native_parent_binding_mismatch")
    if native.get("status") != "replayed" or native.get("native_logits_sha256") != protocol["native_logits_array_sha256"]:
        raise ValueError("native_replay_or_logits_digest_mismatch")
    work = native.get("trace", {}).get("work", {})
    for key, value in protocol["native_count_binding"].items():
        if type(work.get(key)) is not int or work[key] != value:
            raise ValueError("native_started_returned_verified_counts_mismatch")
    if native.get("trace", {}).get("status") != "completed":
        raise ValueError("native_trace_not_completed")
    expected_archives = [protocol["bound_files"]["native_arrays"], protocol["final_parameter_archive"]]
    for spec in expected_archives:
        rows = [r for r in native.get("artifacts", []) if r.get("name") == spec["name"]]
        if rows != [spec]:
            raise ValueError("native_archive_not_bound")
    if native["input_sha256"] != protocol["bound_files"]["original_input"]["sha256"]:
        raise ValueError("native_input_not_bound")
    fields = documents["native_parameter_manifest"]
    if fields.get("schema") != "hepta.optimized_native.actual_parameter_buffers.v1" or fields.get("candidate_sha256") != native["candidate_sha256"]:
        raise ValueError("parameter_manifest_identity_mismatch")
    if fields.get("complete_final_roster") is not True or fields.get("complete_original_roster") is not True or fields.get("new_candidate_materializations") != 0:
        raise ValueError("complete_unreconstructed_parameter_rosters_required")
    for key, expected in protocol["expected_field_bindings"].items():
        if len(expected) != 10 or not exact_json_equal(fields.get(key), expected):
            raise ValueError("actual_parameter_fields_mismatch")
    operator = documents["native_operator"]
    if operator.get("schema") != "hepta.optimized_native.operator.v1" or type(operator.get("returncode")) is not int or operator["returncode"] != 0:
        raise ValueError("successful_native_operator_required")
    if operator.get("timed_out") is not False or operator.get("scientific_retry") is not False or operator.get("entry_unchanged_after_execution") is not True:
        raise ValueError("native_operator_scope_or_entry_mismatch")
    for spec in expected_archives + [protocol["bound_files"]["native_result"], protocol["bound_files"]["native_parameter_manifest"]]:
        rows = [r for r in operator.get("artifacts", []) if r.get("name") == spec["name"]]
        if rows != [spec]:
            raise ValueError("operator_archive_binding_mismatch")
    native_protocol = documents["native_protocol"]
    if native_protocol.get("schema") != "hepta.optimized_native.protocol.v1" or native["protocol_identity"] != protocol["bound_files"]["native_protocol"]:
        raise ValueError("native_protocol_identity_mismatch")
    if native_protocol.get("parent_id") != native["parent_id"] or native_protocol.get("files", {}).get("candidate", {}).get("sha256") != native["candidate_sha256"]:
        raise ValueError("native_candidate_parent_mismatch")
    if not exact_json_equal(native.get("source_files"), native_protocol.get("source_files")) or operator.get("entry_sha256") != native["source_files"]["runner"]["sha256"]:
        raise ValueError("native_source_or_entry_binding_mismatch")
    if native_protocol.get("calls") != native["calls"] or native_protocol.get("encoder_forwards") != 0 or native_protocol.get("new_candidates") != 0:
        raise ValueError("native_protocol_scope_mismatch")


def extract_array(raw, name, dtype, shape, np, trace):
    w = trace["work"]
    w["array_loads_attempted"] = w.get("array_loads_attempted", 0) + 1
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries = archive.infolist()
        names = [e.filename for e in entries]
        if len(entries) > 64 or len(set(names)) != len(names) or sum(e.file_size for e in entries) > 33554432:
            raise ValueError("NPZ_member_count_or_size_cap")
        if any("/" in n or "\\" in n or not n.endswith(".npy") for n in names) or name + ".npy" not in names:
            raise ValueError("NPZ_flat_member_roster_invalid")
    with np.load(io.BytesIO(raw), allow_pickle=False) as archive:
        value = archive[name].copy()
    if value.dtype.str != dtype or value.shape != shape or not np.isfinite(value).all():
        raise ValueError("array_shape_dtype_or_finiteness_invalid")
    w["array_loads_completed"] = w.get("array_loads_completed", 0) + 1
    return value


def promote_logits(logits, trace):
    result = []
    w = trace["work"]
    for row in logits:
        exact = []
        for value in row:
            w["logits_promoted_attempted"] = w.get("logits_promoted_attempted", 0) + 1
            promoted = float(value)
            if not math.isfinite(promoted):
                raise ValueError("nonfinite_promoted_logit")
            numerator, denominator = promoted.as_integer_ratio()
            exact.append(Fraction(numerator, denominator))
            w["logits_promoted_completed"] = w.get("logits_promoted_completed", 0) + 1
        result.append(exact)
    return result


def save_new(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode("utf-8")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return file_spec(Path(path).name, raw)


def write_progress(out, trace):
    raw = (json.dumps(trace, sort_keys=True, allow_nan=False) + "\n").encode()
    temporary = out / ".progress_next"
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, out / OUTPUTS["progress"])


def execute(request):
    started = time.perf_counter()
    before = resource.getrusage(resource.RUSAGE_SELF)
    trace = {"status": "running", "phase": "identity_validation", "work": {}}
    out = Path(request["out_dir"])
    if not out.is_absolute() or not out.is_dir() or any((out / n).exists() for n in OUTPUTS.values()):
        raise ValueError("new_operator_owned_output_directory_required")
    result = {"schema": "hepta.optimized_native_probability.audit.v1", "status": "failed",
              "scientific_forwards": 0, "weight_writes": 0, "model_parameter_arrays_loaded": 0}
    witness = {"schema": "hepta.optimized_native_probability.witness.v1"}
    bound_sources = None
    source_root = None
    write_progress(out, trace)
    try:
        protocol_raw = read_bound(request["protocol_path"], request["protocol_identity"], trace)
        protocol = parse_json(protocol_raw)
        validate_protocol(protocol)
        if set(request["inputs"]) != ROLES:
            raise ValueError("request_input_roster_changed")
        source_root = Path(__file__).parent
        for role, spec in protocol["source_files"].items():
            source = read_bound(str(source_root / spec["name"]), spec, trace)
            if role == "core":
                core_source = source
        bound_sources = protocol["source_files"]
        result["source_bindings_verified_before_execution"] = True
        core = {"__name__": "native_probability_core"}
        exec(compile(core_source, "native_probability_core.py", "exec"), core)
        trace["work"].update(core["new_trace"]()["work"])
        snapshots = {role: read_bound(request["inputs"][role], protocol["bound_files"][role], trace) for role in sorted(ROLES)}
        documents = {role: parse_json(snapshots[role]) for role in ["native_parameter_manifest", "native_operator", "native_protocol"]}
        validate_native_result(parse_json(snapshots["native_result"]), protocol, documents)
        trace["phase"] = "selected_array_loading"
        write_progress(out, trace)
        import numpy as np
        if not np.little_endian:
            raise ValueError("little_endian_executor_required")
        logits = extract_array(snapshots["native_arrays"], "candidate_logits", "<f4", (6, 7), np, trace)
        targets = extract_array(snapshots["original_input"], "target_slots", "<i8", (6,), np, trace)
        if digest(np.ascontiguousarray(logits).tobytes()) != protocol["native_logits_array_sha256"]:
            raise ValueError("loaded_logits_bytes_not_bound")
        if digest(np.ascontiguousarray(targets).tobytes()) != protocol["target_slots_array_sha256"]:
            raise ValueError("loaded_target_slots_bytes_not_bound")
        if not ((targets >= 0) & (targets < 7)).all():
            raise ValueError("target_slot_out_of_range")
        exact_logits = promote_logits(logits, trace)
        exact_targets = [int(x) for x in targets]
        trace["phase"] = "rational_probability_bounds"
        write_progress(out, trace)
        groups = core["audit_groups"](exact_logits, exact_targets, trace)
        passed = all(g["strict_argmax"] and g["lower_ge_9_over_10"] for g in groups)
        witness.update(groups=groups, exact_logits=[[core["ratio"](x) for x in row] for row in exact_logits],
                       targets=exact_targets, logits_array_sha256=protocol["native_logits_array_sha256"])
        result.update(status="passed" if passed else "bounded_below_threshold",
                      all_groups_passed=passed, group_count=len(groups), all_targets_strict_argmax=True,
                      probability_bounds=[{k: g[k] for k in ["group", "probability_lower", "probability_upper", "lower_ge_9_over_10"]} for g in groups],
                      scope=protocol["scope"], input_snapshots=protocol["bound_files"], source_files=protocol["source_files"],
                      protocol_identity=request["protocol_identity"], native_parent_binding=protocol["native_parent_binding"], method=METHOD,
                      numpy=np.__version__, logits_dtype="float32", exact_promotion=True,
                      strict_bound_for_complete_floating_point_graph=False, holdout_generalization_claim=False)
        trace.update(status="completed", phase="completed")
    except Exception as error:
        trace.update(status="failed", error_type=type(error).__name__, error=str(error))
        result.update(error_type=type(error).__name__, error_code="audit_failed_see_private_witness")
    finally:
        source_after = False
        if bound_sources is not None:
            try:
                for spec in bound_sources.values():
                    read_bound(str(source_root / spec["name"]), spec, trace)
                source_after = True
            except Exception as error:
                trace.update(status="failed", final_source_error_type=type(error).__name__)
                witness["final_source_error"] = str(error)
                result.update(status="failed", all_groups_passed=False)
        result["source_bindings_verified_after_execution"] = source_after
        after = resource.getrusage(resource.RUSAGE_SELF)
        cost = {"wall_seconds": time.perf_counter() - started,
                "cpu_user_seconds": after.ru_utime - before.ru_utime,
                "cpu_system_seconds": after.ru_stime - before.ru_stime,
                "peak_rss_kib": after.ru_maxrss, "includes_lazy_numpy_import": True,
                "excludes_final_artifact_serialization": True, "monetary_cost": None}
        trace["cost"] = cost
        witness["trace"] = trace
        witness["result_status"] = result["status"]
        witness_file = save_new(out / OUTPUTS["witness"], witness)
        public_trace = {k: v for k, v in trace.items() if k != "error"}
        result.update(trace=public_trace, cost=cost, witness=witness_file, scientific_retry=False)
        write_progress(out, trace)
        save_new(out / OUTPUTS["public"], result)
    print(json.dumps({"status": result["status"], "all_groups_passed": result.get("all_groups_passed", False),
                      "calls": {"forwards": 0, "weight_writes": 0}, "cost": result["cost"]}, allow_nan=False))
    return 0 if result.get("all_groups_passed") and trace["status"] == "completed" else 1


if __name__ == "__main__":
    os.umask(0o077)
    raise SystemExit(execute(parse_json(sys.stdin.buffer.read(65537))))
