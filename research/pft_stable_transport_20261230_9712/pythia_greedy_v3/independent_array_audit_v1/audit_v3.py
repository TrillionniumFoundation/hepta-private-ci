"""One bounded, read-only independent audit of the existing Pythia V3 artifacts."""
import argparse
from decimal import Decimal
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import resource
import stat
import sys
import time
import traceback

STAGES = ("parent_target", "parent_protect", "parent_free", "candidate_teacher", "candidate_protect", "candidate_free")
COUNTERS = ("bound_file_reads_attempted", "bound_file_reads_completed", "bound_file_bytes_read",
            "outer_archives_attempted", "outer_archives_completed", "outer_members_attempted", "outer_members_completed", "outer_member_bytes_read",
            "npz_archives_attempted", "npz_archives_completed", "npy_members_attempted", "npy_members_completed", "npy_member_bytes_read",
            "f32_logit_words_inspected", "paired_logit_coordinates_inspected", "stored_write_coordinates_inspected", "hidden_words_inspected",
            "records_inspected", "hidden_pairs_checked", "same_context_logit_pairs_checked", "checks_attempted", "checks_passed")


def strict_json(raw):
    def unique(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate_json_key")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError("nonfinite_json")))


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def record(raw):
    return {"bytes": len(raw), "sha256": digest(raw)}


def check(condition, label, result):
    t = result["trace"]
    t["checks_attempted"] += 1
    if not condition:
        result.setdefault("failed_checks", []).append(label)
        raise ValueError(label)
    t["checks_passed"] += 1


def read_bound(path, expected, result, cap=32*1024**2):
    t = result["trace"]
    t["bound_file_reads_attempted"] += 1
    path = Path(path)
    check(path.is_absolute() and ".." not in path.parts, "bound_path", result)
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        check(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= cap, "bound_file_cap", result)
        raw = stream.read(cap+1)
        t["bound_file_bytes_read"] += len(raw)
        after = os.fstat(stream.fileno())
    stamp = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    check(stamp(before) == stamp(after) == stamp(path.lstat()), "bound_file_changed", result)
    check(record(raw) == expected, "bound_file_identity", result)
    t["bound_file_reads_completed"] += 1
    result.setdefault("_read_bindings", {})[str(path)] = expected
    return raw


def profile(result):
    actual = {"as": list(resource.getrlimit(resource.RLIMIT_AS)), "cpu": list(resource.getrlimit(resource.RLIMIT_CPU)),
              "fsize": list(resource.getrlimit(resource.RLIMIT_FSIZE)), "nofile": list(resource.getrlimit(resource.RLIMIT_NOFILE)),
              "core": list(resource.getrlimit(resource.RLIMIT_CORE)), "affinity_count": len(os.sched_getaffinity(0)),
              "nice": os.getpriority(os.PRIO_PROCESS, 0), "byteorder": sys.byteorder}
    result["resource_profile"] = actual
    check(actual == {"as": [512*1024**2]*2, "cpu": [90, 95], "fsize": [8*1024**2]*2,
                     "nofile": [64, 64], "core": [0, 0], "affinity_count": 1, "nice": 15, "byteorder": "little"}, "actual_profile", result)


def source_bindings(request, result, retain=False):
    root = Path(request["scientific_source_root"])
    data, identities = {}, {}
    check(len(request["scientific_sources"]) == 25, "science_source_roster_count", result)
    for name, expected in request["scientific_sources"].items():
        check(not Path(name).is_absolute() and ".." not in Path(name).parts, "science_source_name", result)
        raw = read_bound(root/name, expected, result, 262144)
        identities[name] = record(raw)
        if retain:
            data[name] = raw
    return identities, data


def input_plan(inputs, protocol, result):
    check(inputs["N"] == protocol["N"] == 12 and inputs["edited_token_ids"] == [0, 2502, 4797], "fixed_input_counts", result)
    check(inputs["eos_id"] == protocol["eos_id"] == 0, "eos_binding", result)
    targets, protection = inputs["targets"], inputs["protected_prefixes"]
    check(len(targets) == 4 and len(protection) == 32, "partition_counts", result)
    prefixes, ids = [], set()
    for row in targets:
        p, y = row["prompt_ids"], row["target_ids"]
        check(row["id"] not in ids and row["K"] == len(y) == 3 and y[-1] == 0 and 0 not in p+y[:-1], "sequence_input_contract", result)
        ids.add(row["id"])
        for step, token in enumerate(y):
            prefixes.append({"id": row["id"]+"_step_"+str(step), "sequence_id": row["id"],
                             "step": step, "input_ids": p+y[:step], "target_id": token})
    check(prefixes == inputs["target_prefixes"], "complete_teacher_prefix_roster", result)
    all_prefixes = [x["input_ids"] for x in prefixes+protection]
    check(len({tuple(x) for x in all_prefixes}) == 44, "prefix_disjointness", result)
    for value in all_prefixes:
        check(1 <= len(value) <= 64 and all(type(t) is int and 0 <= t < 50304 for t in value), "prefix_token_range", result)
    check(all(0 not in x["input_ids"] for x in protection), "protection_no_eos", result)
    check(len({x["id"] for x in protection}) == 32, "protection_ids_unique", result)
    check(protocol["native_margin"] == "1" and protocol["protection_logit_difference"] == "1/5000"
          and protocol["max_complete_model_forward_attempts"] == 112 and protocol["max_processed_token_positions"] == 900,
          "frozen_scientific_gates", result)
    return targets, prefixes, protection


def load_modules(root, raw):
    for name in ("f32_exact", "npz_reader", "small_controls"):
        module = importlib.util.module_from_spec(importlib.util.spec_from_file_location(name, root/(name+".py")))
        sys.modules[name] = module
        exec(compile(raw[name+".py"], str(root/(name+".py")), "exec"), module.__dict__)
    return sys.modules["f32_exact"], sys.modules["npz_reader"], sys.modules["small_controls"]


def metric_subset(observed, derived, result, compressed=True):
    names = ["argmax", "target", "competitor", "margin_exact", "margin_at_least_one"]
    if compressed:
        names.append("compressed_margin_exactly_matches")
    check(all(observed[k] == derived[k] for k in names), "original_metric_matches_exact_rederivation", result)


def free_chain(kind, sequence_results, targets, native_by_stage, arrays, statistics, result):
    check(len(sequence_results) == 4, "free_sequence_count", result)
    calls, exact = [], 0
    for original, saved in zip(targets, sequence_results):
        check(saved["id"] == original["id"] and saved["target_ids"] == original["target_ids"], "free_sequence_identity", result)
        prefix, generated = list(original["prompt_ids"]), []
        steps = saved["steps"]
        check(1 <= len(steps) <= 3 and saved["forward_calls"] == len(steps), "free_step_cap", result)
        for step, recorded in enumerate(steps):
            call_id = recorded["call_id"]
            native = native_by_stage[kind][original["id"]+"_step_"+str(step)]
            check(call_id == native["call_id"] and native["input_ids"] == prefix and native["input_length"] == len(prefix), "autoregressive_actual_prefix", result)
            check(recorded["step"] == step and recorded["input_length"] == len(prefix)
                  and recorded["matched_target_prefix_before_step"] == (generated == original["target_ids"][:step]), "free_step_metadata", result)
            derived = statistics[call_id]
            metric_subset(recorded, derived, result, False)
            token = derived["argmax"]
            generated.append(token); prefix.append(token); calls.append(call_id)
            check(token != 0 or step == len(steps)-1, "no_generation_after_eos", result)
        check(generated[-1] == 0 or len(steps) == original["K"], "only_eos_or_declared_length_stop", result)
        match = generated == original["target_ids"]
        check(saved["generated_ids"] == generated and saved["stopped_on_eos"] == (generated[-1] == 0)
              and saved["exact_sequence_including_eos"] == match, "free_output_and_stop", result)
        if kind == "candidate_free":
            check(match and len(steps) == 3 and all(statistics[s["call_id"]]["margin_at_least_one"] for s in steps), "candidate_complete_sequence_and_margins", result)
        exact += match
    check(sorted(calls) == sorted(x["call_id"] for x in native_by_stage[kind].values()), "free_call_exhaustiveness", result)
    return exact


def metadata_binding(request, source, operator, blobs, result):
    base = "science/science/"
    scientific = strict_json(blobs[base+"RESULTS.json"])
    protocol = strict_json(source["SCIENTIFIC_PROTOCOL.json"])
    inputs = strict_json(source["prepared/INPUTS.json"])
    candidate = strict_json(blobs[base+"CANDIDATE_MANIFEST.json"])
    schema = strict_json(blobs[base+"LOAD_SCHEMA.private.json"])
    execution = strict_json(source["EXECUTION_PROTOCOL.json"])
    check(operator["status"] == "completed_passed" and scientific["status"] == "completed_passed", "original_completed_status", result)
    check(operator["scientific_completed"] is True and operator["scientific_gates_passed"] is True
          and operator["scientific_retry_performed"] is False and operator["science_partial_work_may_be_unknown"] is False, "operator_terminal_scope", result)
    check(operator["source_before"] == operator["source_after"] == request["scientific_sources"] and operator["source_unchanged"] is True, "source_receipt_binding", result)
    freeze = strict_json(source["SOURCE_PACK_FREEZE.json"])
    check(freeze["files"] == {k: v for k, v in request["scientific_sources"].items() if k != "SOURCE_PACK_FREEZE.json"}, "scientific_source_freeze_roster", result)
    check(operator["source_freeze"] == record(source["SOURCE_PACK_FREEZE.json"])
          and operator["execution_protocol"] == record(source["EXECUTION_PROTOCOL.json"]), "operator_source_and_protocol_identity", result)
    check(operator["science_result_identity"] == record(blobs[base+"RESULTS.json"]), "result_identity", result)
    check(scientific["protocol_sha256"] == candidate["protocol_sha256"] == digest(source["SCIENTIFIC_PROTOCOL.json"]), "scientific_protocol_identity", result)
    check(scientific["source_manifest_sha256"] == candidate["source_manifest_sha256"] == protocol["source_manifest_sha256"] == digest(source["science/SOURCE_MANIFEST.json"]), "scientific_manifest_identity", result)
    check(digest(source["prepared/INPUTS.json"]) == protocol["inputs_sha256"]
          and digest(source["prepared/SOFTWARE_LOCK.json"]) == protocol["software_lock_sha256"], "inputs_and_software_identity", result)
    check(scientific["software"] == strict_json(source["prepared/SOFTWARE_LOCK.json"]), "actual_original_software_lock", result)
    check(scientific["candidate_manifest_sha256"] == digest(blobs[base+"CANDIDATE_MANIFEST.json"]), "candidate_manifest_identity", result)
    check(scientific["loader_schema"] == schema and scientific["loader_schema_record"] == {"path": "LOAD_SCHEMA.private.json", **record(blobs[base+"LOAD_SCHEMA.private.json"])}, "loader_original_record_binding", result)
    check(candidate["model_sha256"] == protocol["model_sha256"] == operator["checkpoint_final_identity"]["sha256"]
          and operator["checkpoint_final_identity"]["bytes"] == protocol["model_bytes"] == 28143920, "checkpoint_identity_record", result)
    check(candidate["parent_head_sha256"] == protocol["parent_f32_head_sha256"], "parent_head_manifest_pin", result)
    output = strict_json(blobs[base+"OUTPUT_MANIFEST.json"])
    expected_outputs = {name[len(base):]: record(raw) for name, raw in blobs.items()
                        if name.startswith(base) and name != base+"OUTPUT_MANIFEST.json"}
    check(len(output["files"]) == len(expected_outputs) == 11, "output_manifest_count", result)
    check({x["path"]: {k: x[k] for k in ("bytes", "sha256")} for x in output["files"]} == expected_outputs
          and output["completed"] is True and output["scientific_gates_passed"] is True, "output_manifest_binding", result)
    check(scientific["completed"] is True and scientific["finite_protected_greedy_replay_passed"] is True
          and scientific["cleanup_errors"] == [] and scientific["source_and_assets_unchanged"] is True, "original_success_and_cleanup_record", result)
    check(scientific["quality_admission"] == "NOT_EVALUATED" and scientific["scope"] == "Four public synthetic sequences and 32 fitted protected prefixes only.", "finite_training_scope", result)
    check(all(scientific[k] == 0 for k in ("optimizer_updates", "autograd_calls", "production_writes", "independent_holdout_reads"))
          and scientific["construction_attempts"] == 1 and scientific["construction_counts"] == {"protection_svd_calls": 1, "target_svd_calls": 1, "f64_full_vocab_reference_batches": 1}, "recorded_scientific_work_counts", result)
    check(scientific["native_settings"] == {"attention": "eager", "batch": 1, "cache": False, "deterministic_algorithms": True,
                                            "interop_threads": 1, "threads": 1, "untied_storage": True}, "native_settings_record", result)
    check(operator["science_load_counts"] == scientific["load_counts"] and len(scientific["load_counts"]) == 10
          and all(type(v) is int and v == 1 for v in scientific["load_counts"].values()), "single_strict_model_load_record", result)
    check(scientific["strict_load_keys"] == {"missing": [], "unexpected": []}, "strict_load_return_keys", result)
    check(schema["policy"] == protocol["loader_compatibility"] and schema["status"] == "admitted_before_strict_copy"
          and schema["mode"] == "unique_legacy_head_rename", "loader_policy_mode_record", result)
    ck, expected, mapping = schema["checkpoint_schema"], schema["expected_schema"], schema["key_mapping"]
    check(len(ck) == len(expected) == len(mapping) == 76 and set(mapping) == set(ck)
          and set(mapping.values()) == set(expected), "loader_bijection_record", result)
    check(schema["actual_output_parameter_alias_count"] == 1 and schema["actual_output_parameter_key"] == "lm_head.weight"
          and schema["registered_head_module"] == "lm_head" and scientific["output_head_parameter_key"] == "lm_head.weight", "unique_head_role_record", result)
    check(schema["unmapped_missing_keys"] == ["lm_head.weight"] and schema["unmapped_unexpected_keys"] == ["embed_out.weight"]
          and schema["shape_mismatches"] == [], "only_legacy_key_difference_record", result)
    for key, value in ck.items():
        destination = "lm_head.weight" if key == "embed_out.weight" else key
        check(mapping[key] == destination and value["shape"] == expected[destination]["shape"]
              and value["dtype"] == "torch.float16" and expected[destination]["dtype"] == "torch.float32"
              and value["device"] == expected[destination]["device"] == "cpu"
              and value["layout"] == expected[destination]["layout"] == "torch.strided"
              and schema["dtype_copy_semantics"][key] == "torch.float16 -> torch.float32", "per_tensor_loader_schema_record", result)
    check(all(schema[k] == 76 for k in ("checkpoint_inspections_attempted", "checkpoint_inspections_completed", "expected_inspections_attempted", "expected_inspections_completed", "mapping_object_checks"))
          and schema["mapping_attempted"] == schema["mapping_completed"] == 1, "loader_count_record", result)
    parent, after, restored = (scientific[k] for k in ("parent_parameter_state", "after_patch_parameter_state", "restored_parent_parameter_state"))
    check(set(parent) == set(after) == set(restored) == set(expected), "parameter_state_roster", result)
    for key, value in parent.items():
        check(value["dtype"] == "float32" and value["shape"] == expected[key]["shape"]
              and value["bytes"] == math.prod(value["shape"])*4, "parent_field_record_layout", result)
        check(restored[key] == value, "restored_field_record_equal", result)
        if key != "lm_head.weight":
            check(after[key] == value, "nonhead_field_record_unchanged", result)
    check({k: after["lm_head.weight"][k] for k in ("shape", "dtype", "bytes")}
          == {k: parent["lm_head.weight"][k] for k in ("shape", "dtype", "bytes")}, "edited_head_layout_unchanged_record", result)
    check(parent["lm_head.weight"]["sha256"] == protocol["parent_f32_head_sha256"]
          and after["lm_head.weight"]["sha256"] == scientific["reconstructed_candidate_head_sha256"], "head_record_identity", result)
    check(all(scientific[k] is True for k in ("all_fields_match_expected_after_patch", "candidate_parameters_unchanged_during_replay", "parent_restored_bitwise", "candidate_patch_unchanged_after_replay", "hook_removed_and_partial_artifacts_saved")), "parameter_and_cleanup_claim_records", result)
    result["parameter_record_review"] = {"fields": 76, "nonhead_fields": 75, "restored_records_equal": True,
        "full_head_payload_independently_read": False,
        "unedited_head_rows_scope": "source-reviewed index_copy and full-state hash records; not independent full-head byte replay",
        "checkpoint_tensor_payload_independently_read": False}
    result["loader_record_review"] = {"tensor_count": 76, "rename_count": 1, "strict_completed": 1,
        "observed_dtype_copy": "F16 to F32", "scope": "consistency of original schema/source/strict-load records; no checkpoint reload"}
    for phase in ("fetch", "science"):
        limits = strict_json(blobs[phase+"/PROCESS_LIMITS.json"])
        p = execution["phase_resources"][phase]
        wanted = {"AS": [p["address_space_bytes"]]*2, "CPU": [p["cpu_soft_seconds"], p["cpu_hard_seconds"]],
                  "FSIZE": [p["file_bytes"]]*2, "CORE": [0, 0], "NOFILE": [128, 128]}
        check(limits["profile"] == p and limits["actual_rlimits"] == wanted and len(limits["affinity"]) == 1 and limits["nice"] >= 15
              and limits["cgroup_enforced"] is False and limits["address_space_is_not_RSS_quota"] is True
              and limits["limits_applied_before_scientific_imports"] is True, "original_phase_limits", result)
    guard = strict_json(blobs["science/OFFLINE_GUARD.json"])
    check(guard == operator["offline_guard"] and guard["entry_exit_code"] == 0 and guard["entry_exception"] is None
          and guard["observed_counts"] == {"allowed_checkpoint_open_events": 2, "network_attempts": 0, "subprocess_attempts": 0, "unexpected_weight_open_attempts": 0}, "offline_guard_record", result)
    check(operator["errors"] == [] and operator["artifact_errors"] == []
          and operator["fetch_completed_before_science_admission"] is True and operator["science_child_started"] is True
          and operator["checkpoint_file_in_result_archive"] is False and operator["private_input_manifest_used"] is False,
          "operator_success_layer_records", result)
    check(scientific["construction"]["edited_rows"] == 3
          and scientific["construction"]["edited_token_ids"] == inputs["edited_token_ids"]
          and scientific["construction"]["stored_finite"] is True
          and scientific["construction"]["radius_constraint"] is None
          and scientific["construction"]["fixed_score_minimum_scope_only"] is True,
          "construction_declared_scope", result)
    fetch = strict_json(blobs["fetch/FETCH_RESULT.json"])
    check(fetch == operator["fetch_result"] and blobs["fetch/STDOUT.private.txt"] == blobs["fetch/FETCH_RESULT.json"]
          and blobs["fetch/STDERR.private.txt"] == b"", "fetch_original_receipts", result)
    checkpoint = {"bytes": protocol["model_bytes"], "sha256": protocol["model_sha256"]}
    check(fetch["expected"] == checkpoint and fetch["downloaded_sha256"] == fetch["completed_write_prefix_sha256"] == checkpoint["sha256"]
          and fetch["status"] == "completed_fixed_public_checkpoint_acquisition"
          and fetch["checkpoint_committed"] is True and fetch["checkpoint_rehash_verified"] is True
          and fetch["acquisition_attempted"] == 1 and fetch["automatic_retry"] is False
          and fetch["resume_or_range_requests"] is False and fetch["errors"] == [], "single_fetch_completion_record", result)
    check(all(fetch[k] == checkpoint["bytes"] for k in
              ("disk_bytes_written", "final_body_application_bytes_read", "rehash_bytes_read"))
          and fetch["source_before"] == fetch["source_after"] == record(source["public_checkpoint_fetch.py"])
          and fetch["source_unchanged"] is True, "fetch_bytes_and_source_records", result)
    check(fetch["http_open_attempted"] == fetch["http_response_headers_observed"] == 2
          and fetch["redirects_attempted"] == fetch["redirects_admitted"] == len(fetch["redirects"]) == 1
          and fetch["redirect_body_application_bytes_read"] == 0
          and fetch["read_attempted"] == fetch["read_completed"] == 28
          and fetch["write_attempted"] == fetch["write_completed"] == 27, "fetch_request_and_buffer_counts", result)
    fetch_events = [strict_json(x) for x in blobs["fetch/FETCH_EVENTS.jsonl"].splitlines()]
    check(len(fetch_events) == 28 and fetch_events[0] == {"attempt": 1, "event": "acquisition_started",
          "expected_bytes": checkpoint["bytes"], "expected_sha256": checkpoint["sha256"]}, "fetch_event_roster", result)
    previous_time = 0
    for index, event in enumerate(fetch_events[1:], 1):
        size = min(index*1024**2, checkpoint["bytes"])
        check(event["event"] == "chunk_written" and event["disk_bytes"] == event["final_body_application_bytes"] == size
              and event["elapsed_seconds"] >= previous_time, "fetch_chunk_prefix_records", result)
        previous_time = event["elapsed_seconds"]
    result["acquisition_record_review"] = {"independent_acquisition_attempts": 1, "http_open_attempts": 2,
        "redirects": 1, "read_buffers_including_eof": 28, "completed_writes": 27,
        "final_response_application_bytes": checkpoint["bytes"], "checkpoint_rehash_record_bytes": checkpoint["bytes"],
        "checkpoint_bytes_read_by_this_audit": 0, "wire_bytes_including_tls_headers": None,
        "old_fetch_status": fetch["old_fetch_state"], "old_unknown_duplicate_cost_not_erased": fetch["possible_duplicate_cost_relative_to_old_unknown_fetch"]}
    sizes = {
        "checkpoint_final_hash": (1, checkpoint["bytes"]), "config": (1, len(source["config.json"])),
        "execution_protocol": (1, len(source["EXECUTION_PROTOCOL.json"])),
        "fetch_result": (1, len(blobs["fetch/FETCH_RESULT.json"])),
        "helper": (1, len(source["wire_process_cleanup_v2.py"])), "offline_guard": (1, len(blobs["science/OFFLINE_GUARD.json"])),
        "result_archive_hash": (1, request["archive"]["identity"]["bytes"]),
        "result_artifacts": (21, sum(x["bytes"] for x in request["artifact_inventory"])),
        "science_result": (1, len(blobs[base+"RESULTS.json"])),
        "science_result_identity": (1, len(blobs[base+"RESULTS.json"])),
        "source_after": (25, sum(len(x) for x in source.values())),
        "source_before": (25, sum(len(x) for x in source.values()))}
    wanted_io = {k: {"attempted": n, "completed": n, "bytes_read": size} for k, (n, size) in sizes.items()}
    check(operator["file_io"] == wanted_io, "original_instrumented_operator_file_io", result)
    result["original_instrumented_io"] = {"recorded_operator_reads": wanted_io,
        "sum_of_recorded_logical_read_bytes": sum(x["bytes_read"] for x in wanted_io.values()),
        "scope": "Only original operator's instrumented read categories; repeated hashes are counted as read events.",
        "whole_process_logical_io_bytes": None, "physical_disk_io_bytes": None,
        "network_wire_bytes": None}
    return scientific, protocol, inputs, candidate


def costs(operator, scientific, result):
    result["original_costs"] = {"phases": operator["phases"], "scientific_main_scope": scientific["cost"],
        "supervisor_self_cpu_seconds_before_receipt": operator["operator_self_cpu_seconds_before_receipt"],
        "supervisor_wall_seconds_before_receipt": operator["operator_wall_seconds_before_receipt"],
        "cost_scope": operator["cost_scope"], "cloud_billing_or_controller_cpu": None,
        "prior_failure_and_qualification_costs_not_recounted_in_this_audit": True,
        "old_fetch_status": operator["old_fetch_status"], "possible_duplicate_acquisition_cost": operator["possible_duplicate_acquisition_cost"]}
    cpu = Decimal(0)
    for phase in ("fetch", "science"):
        p = operator["phases"][phase]
        check(p["child_exit_code"] == 0 and p["child_terminal_received"] is True and p["terminal_unknown"] is False
              and p["complete_child_cost_available"] is True and p["cleanup_completed"] is True
              and p["automatic_retry"] is False and p["process_start_attempted"] == p["process_started"] == 1, "original_phase_terminal", result)
        usage = p["observed_wait4_usage"]
        exact = Decimal(str(usage["cpu_user_seconds"])) + Decimal(str(usage["cpu_system_seconds"]))
        check(exact == Decimal(str(p["whole_child_tree_cpu_seconds"])), "original_wait4_cpu_sum", result)
        cpu += exact
    result["original_costs"]["known_two_owned_children_cpu_seconds_decimal"] = str(cpu)
    result["original_costs"]["known_two_children_plus_supervisor_self_cpu_seconds_decimal"] = str(cpu + Decimal(str(operator["operator_self_cpu_seconds_before_receipt"])))


def audit_arrays(scientific, inputs, candidate, blobs, f32, reader, result):
    from fractions import Fraction
    t = result["trace"]
    targets, prefixes, protected = input_plan(inputs, result.pop("_protocol"), result)
    records = scientific["forward_records"]
    check(len(records) == 112 and [r["call_id"] for r in records] == list(range(1, 113)), "complete_native_call_ids", result)
    check([STAGES.index(r["stage"]) for r in records] == sorted(STAGES.index(r["stage"]) for r in records), "native_stage_order", result)
    expected_by_label = {r["id"]: r for r in prefixes}
    protection_by_label = {r["id"]: r for r in protected}
    by_stage = {s: {} for s in STAGES}
    for native in records:
        stage, label = native["stage"], native["label"]
        check(label not in by_stage[stage], "native_stage_label_unique", result)
        by_stage[stage][label] = native
    check(set(scientific["native_stage_artifacts"]) == set(STAGES), "stage_artifact_roster", result)
    arrays, statistics, parent_reference = {}, {}, {}
    hidden_reference, same_context, teacher_hidden = {}, {}, {}
    pairs = {}
    for stage in STAGES:
        entry = scientific["native_stage_artifacts"][stage]
        filename = stage.upper()+".npz"
        raw = blobs["science/science/"+filename]
        check(entry["path"] == filename and {k: entry[k] for k in ("bytes", "sha256")} == record(raw), "stage_archive_identity", result)
        n = 32 if stage.endswith("protect") else 12
        wanted_shapes = {"call_ids": ([n], "int64", 8*n), "hidden": ([n, 128], "float32", 4*n*128),
                         "logits": ([n, 50304], "float32", 4*n*50304)}
        check(set(entry["arrays"]) == set(wanted_shapes), "stage_array_keys", result)
        for key, (shape, dtype, size) in wanted_shapes.items():
            item = entry["arrays"][key]
            check(item["shape"] == shape and item["dtype"] == dtype and item["bytes"] == size, "fixed_stage_array_layout", result)
        panel = reader.npz(raw, entry["arrays"], t)
        stage_records = [r for r in records if r["stage"] == stage]
        check(panel["call_ids"].int64() == [r["call_id"] for r in stage_records] and len(stage_records) == n, "stage_array_call_binding", result)
        for index, native in enumerate(stage_records):
            t["records_inspected"] += 1
            call_id, label, input_ids = native["call_id"], native["label"], native["input_ids"]
            check(1 <= len(input_ids) <= 64 and all(type(j) is int and 0 <= j < 50304 for j in input_ids)
                  and native["input_length"] == len(input_ids), "native_input_record", result)
            check(all(native[k] is True for k in ("completed", "model_invocation_attempted", "validated", "finite"))
                  and native["nonnull_cache_fields"] == {"cache": False, "past_key_values": False}, "native_completion_record", result)
            hidden, logits = panel["hidden"].row(index), panel["logits"].row(index)
            check(digest(hidden) == native["hidden_sha256"] and digest(logits) == native["logits_sha256"], "per_call_array_digest", result)
            f32.finite_vector(hidden, t)
            is_protection = stage.endswith("protect")
            expected = protection_by_label[label] if is_protection else expected_by_label[label]
            if stage in ("parent_target", "candidate_teacher", "parent_protect", "candidate_protect"):
                check(input_ids == expected["input_ids"], "frozen_teacher_or_protection_input", result)
            target = None if is_protection else expected["target_id"]
            derived = f32.scan(logits, target, inputs["edited_token_ids"], t)
            if target is not None:
                metric_subset(native["metrics"], derived, result)
            else:
                check("metrics" not in native, "protection_not_assigned_target", result)
            arrays[call_id], statistics[call_id] = (hidden, logits), derived
            prefix = tuple(input_ids)
            if prefix in hidden_reference:
                check(hidden == hidden_reference[prefix], "same_prefix_hidden_bitwise", result)
                t["hidden_pairs_checked"] += 1
            else:
                hidden_reference[prefix] = hidden
            context_key = (stage.startswith("candidate"), prefix)
            if context_key in same_context:
                check(logits == same_context[context_key], "same_weight_prefix_logits_bitwise", result)
                t["same_context_logit_pairs_checked"] += 1
            else:
                same_context[context_key] = logits
            if stage == "parent_target":
                teacher_hidden[prefix] = hidden
            if stage.startswith("parent"):
                parent_reference.setdefault(prefix, (hidden, logits, call_id))
            if stage.startswith("candidate"):
                check(prefix in parent_reference, "candidate_prefix_parent_capture_exists", result)
                parent_hidden, parent_logits, parent_call = parent_reference[prefix]
                check(hidden == parent_hidden, "candidate_parent_hidden_bitwise", result)
                comparison = f32.difference(parent_logits, logits, inputs["edited_token_ids"], t)
                check(comparison["unedited_logit_bit_patterns_changed"] == 0, "full_vocabulary_unedited_logits_bitwise", result)
                pairs[call_id] = {"parent_call_id": parent_call, **comparison}
            compared = stage in ("candidate_teacher", "candidate_protect") or stage.endswith("free") and prefix in teacher_hidden
            check(native["expected_hidden_compared"] is compared
                  and native["hidden_bitwise_equal"] is (True if compared else None), "instrumented_hidden_comparison_record", result)
            if compared:
                reference = parent_reference[prefix][0] if stage == "candidate_protect" else teacher_hidden[prefix]
                check(hidden == reference, "recorded_hidden_comparison_rederived", result)
    events = [strict_json(line) for line in blobs["science/science/FORWARD_EVENTS.jsonl"].splitlines()]
    check(len(events) == 224, "forward_event_count", result)
    for index, native in enumerate(records):
        begin, end = events[2*index:2*index+2]
        check(begin["event"] == "started" and end["event"] == "returned"
              and {k: v for k, v in end.items() if k != "event"} == native, "forward_event_terminal_binding", result)
        expected = {k: native[k] for k in ("call_id", "stage", "label", "input_ids", "input_length")}
        expected.update(completed=False, model_invocation_attempted=False, validated=False, event="started")
        check(begin == expected, "forward_event_started_binding", result)
    counts = {"attempted": 112, "completed": 112, "model_invocation_attempted": 112,
              "returned_before_validation": 112, "validated": 112,
              "processed_token_positions": sum(len(r["input_ids"]) for r in records),
              "by_stage": {s: {"attempted": len(by_stage[s]), "completed": len(by_stage[s]),
                               "model_invocations": len(by_stage[s]), "validated": len(by_stage[s])} for s in STAGES}}
    check(counts == scientific["forward_counts"] == result.pop("_operator_forward_counts") and counts["processed_token_positions"] == 900, "exact_observed_call_and_position_counts", result)
    result["forward_counts_rederived"] = counts
    parent_exact = free_chain("parent_free", scientific["parent_free"], targets, by_stage, arrays, statistics, result)
    candidate_exact = free_chain("candidate_free", scientific["candidate_free"], targets, by_stage, arrays, statistics, result)
    check(parent_exact == scientific["parent_exact_sequences"] and candidate_exact == scientific["candidate_exact_sequences"] == 4, "sequence_success_counts_rederived", result)
    teacher = [statistics[r["call_id"]] for r in records if r["stage"] == "candidate_teacher"]
    check(len(teacher) == 12 and all(r["margin_at_least_one"] for r in teacher), "teacher_margin_gate_exact", result)
    result["sequence_counts_rederived"] = {"parent_exact_including_eos": parent_exact, "candidate_exact_including_eos": candidate_exact}
    q = lambda d: Fraction(int(d["numerator"]), int(d["denominator"]))
    result["candidate_teacher_minimum_margin_exact"] = f32.qrecord(min(q(x["margin_exact"]) for x in teacher), 1)
    result["native_call_metrics_rederived"] = [{"call_id": r["call_id"], "stage": r["stage"], **statistics[r["call_id"]]} for r in records]
    check(len(scientific["protection_comparisons"]) == 32, "protection_comparison_count", result)
    protection_reports = []
    for expected, original in zip(protected, scientific["protection_comparisons"]):
        label = expected["id"]
        before_id, after_id = by_stage["parent_protect"][label]["call_id"], by_stage["candidate_protect"][label]["call_id"]
        comparison = pairs[after_id]
        same_argmax = statistics[before_id]["argmax"] == statistics[after_id]["argmax"]
        passed = same_argmax and comparison["max_difference_at_most_1_over_5000"]
        check(original["id"] == label and all(original[k] == comparison[k] for k in ("changed_logit_bit_patterns", "max_abs_difference_exact", "max_difference_at_most_1_over_5000"))
              and original["argmax_unchanged"] == same_argmax and original["passed"] == passed and passed, "protection_exact_difference_and_argmax", result)
        protection_reports.append({"id": label, "candidate_call_id": after_id, **comparison,
            "argmax_unchanged": same_argmax, "passed": passed,
            "original_approximate_kl_not_used_as_gate": original["approximate_parent_to_candidate_kl"]})
    check(scientific["protected_prefixes_passed"] == 32, "protection_pass_count", result)
    result["protection_rederived"] = protection_reports
    result["maximum_protection_difference_exact"] = f32.qrecord(max(q(x["max_abs_difference_exact"]) for x in protection_reports), 1)
    result["uniform_over_32_observed_prefixes_kl_upper_bound_exact"] = f32.qrecord(max(q(x["parent_to_candidate_kl_upper_bound_exact"]) for x in protection_reports), 1)
    result["sequence_distribution_kl_bound"] = None
    patch_name = "science/science/CANDIDATE_PATCH.npz"
    check(candidate["file"] == {"path": "CANDIDATE_PATCH.npz", **record(blobs[patch_name])}, "stored_patch_file_identity", result)
    check(set(candidate["arrays"]) == {"row_ids", "rows", "original_rows"}, "patch_array_roster", result)
    for name in ("rows", "original_rows"):
        item = candidate["arrays"][name]
        check(item["shape"] == [3, 128] and item["dtype"] == "float32" and item["bytes"] == 1536, "patch_row_layout", result)
    item = candidate["arrays"]["row_ids"]
    check(item["shape"] == [3] and item["dtype"] == "int64" and item["bytes"] == 24, "patch_index_layout", result)
    patch = reader.npz(blobs[patch_name], candidate["arrays"], t)
    check(patch["row_ids"].int64() == inputs["edited_token_ids"], "stored_patch_token_rows", result)
    norm = f32.norm_squared(patch["original_rows"].payload, patch["rows"].payload, t)
    check(norm["coordinates"] == 384 and norm["squared_norm_exact"] == scientific["construction"]["stored_update_norm_squared_exact"], "stored_update_squared_norm_exact", result)
    result["stored_update_rederived"] = norm
    result["direct_array_scope"] = {"stage_archives": 6, "patch_archives": 1, "npy_arrays": 21,
        "teacher_margins_checked": 12, "candidate_free_margins_checked": 12,
        "protection_full_vocabulary_coordinates": 32*50304,
        "candidate_parent_unedited_logit_checks": len(pairs),
        "head_write_coordinates": 384, "complete_parameter_payload_reloaded": False}


def install_guard(result):
    counts = {"forbidden_numeric_import_attempts": 0, "network_attempts": 0, "subprocess_attempts": 0}
    forbidden = {"numpy", "torch", "scipy", "mpmath", "transformers", "safetensors"}
    check(not forbidden.intersection(sys.modules), "numeric_modules_already_imported", result)
    def guard(event, args):
        if event == "import" and args and str(args[0]).split(".")[0] in forbidden:
            counts["forbidden_numeric_import_attempts"] += 1
            raise PermissionError("numeric_import_forbidden")
        if event.startswith("socket."):
            counts["network_attempts"] += 1
            raise PermissionError("network_forbidden")
        if event in ("subprocess.Popen", "os.system", "os.posix_spawn", "os.fork", "pty.spawn"):
            counts["subprocess_attempts"] += 1
            raise PermissionError("subprocess_forbidden")
    sys.addaudithook(guard)
    result["python_guard"] = counts


def perform(freeze_path, freeze_identity, result):
    profile(result)
    install_guard(result)
    freeze_raw = read_bound(freeze_path, freeze_identity, result, 262144)
    freeze = strict_json(freeze_raw)
    root = Path(freeze["source_root"])
    names = {"audit_v3.py", "f32_exact.py", "npz_reader.py", "small_controls.py",
             "operator_audit.py", "THEORY_ZH.md", "PROTOCOL_V1_ZH.md", "REQUEST.private.json"}
    check(freeze["schema"] == "pft.pythia.v3.independent_array_audit.freeze.v1"
          and set(freeze["files"]) == names and root.is_absolute(), "audit_source_freeze_schema", result)
    check(Path(__file__).resolve() == (root/"audit_v3.py").resolve(), "executing_audit_path", result)
    own = {name: read_bound(root/name, identity, result, 262144) for name, identity in freeze["files"].items()}
    result["audit_source_before"] = {name: record(raw) for name, raw in own.items()}
    result["audit_freeze_identity"] = freeze_identity
    request = strict_json(own["REQUEST.private.json"])
    check(request["schema"] == "pft.pythia.v3.independent_array_audit.request.v1"
          and request["mode"] == "read_only_existing_v3" and request["original_model_executions_authorized"] == 0
          and result["output_directory_private"] == str(Path(request["output_directory"])/"audit"),
          "audit_request_schema_scope", result)
    result["scientific_source_before"], source = source_bindings(request, result, True)
    f32, reader, controls = load_modules(root, own)
    result["small_controls"] = controls.run()
    check(result["small_controls"]["status"] == "passed" and result["small_controls"]["groups_completed"] == 7
          and result["small_controls"]["assertions_attempted"] == result["small_controls"]["assertions_passed"] == 34,
          "new_minimal_controls_pass", result)
    operator_raw = read_bound(request["operator"]["path"], request["operator"]["identity"], result, 262144)
    operator = strict_json(operator_raw)
    archive = read_bound(request["archive"]["path"], request["archive"]["identity"], result)
    check({k: operator["results_archive"][k] for k in ("bytes", "sha256")} == request["archive"]["identity"],
          "operator_archive_identity", result)
    check(operator["artifact_inventory"] == request["artifact_inventory"]
          and sum(x["bytes"] for x in request["artifact_inventory"]) == operator["artifact_payload_bytes"],
          "frozen_actual_member_inventory", result)
    blobs = reader.outer_zip(archive, request["artifact_inventory"]+[request["archive_contents"]], result["trace"])
    archive_manifest = strict_json(blobs["ARCHIVE_CONTENTS.json"])
    check(archive_manifest == {"artifact_errors": [], "files": request["artifact_inventory"],
                              "missing_science_is_not_zero_work": True}, "archive_manifest_exact", result)
    scientific, protocol, inputs, candidate = metadata_binding(request, source, operator, blobs, result)
    costs(operator, scientific, result)
    result["_protocol"] = protocol
    result["_operator_forward_counts"] = operator["science_forward_counts"]
    audit_arrays(scientific, inputs, candidate, blobs, f32, reader, result)
    trace = result["trace"]
    required = {"outer_archives_attempted": 1, "outer_archives_completed": 1,
                "outer_members_attempted": 22, "outer_members_completed": 22,
                "npz_archives_attempted": 7, "npz_archives_completed": 7,
                "npy_members_attempted": 21, "npy_members_completed": 21,
                "f32_logit_words_inspected": 112*50304, "hidden_words_inspected": 112*128,
                "paired_logit_coordinates_inspected": 56*50304,
                "stored_write_coordinates_inspected": 384, "records_inspected": 112}
    check(all(trace[k] == v for k, v in required.items()), "complete_actual_read_and_arithmetic_counts", result)
    check(all(v == 0 for v in result["python_guard"].values()), "no_numeric_network_subprocess_attempts", result)
    result["status"] = "passed"
    result["all_planned_actual_checks_completed"] = True


def public_projection(result):
    keys = ("schema", "status", "all_planned_actual_checks_completed", "failed_checks", "error_code",
            "trace", "resource_profile", "python_guard", "audit_freeze_identity", "audit_source_before",
            "source_and_inputs_unchanged_after", "source_postcheck_errors", "cost",
            "forward_counts_rederived", "sequence_counts_rederived", "candidate_teacher_minimum_margin_exact",
            "maximum_protection_difference_exact", "uniform_over_32_observed_prefixes_kl_upper_bound_exact",
            "sequence_distribution_kl_bound", "stored_update_rederived", "direct_array_scope",
            "parameter_record_review", "loader_record_review", "explicit_zero_work",
            "io_scope", "original_costs", "original_instrumented_io", "acquisition_record_review")
    value = {k: result[k] for k in keys if k in result}
    if "small_controls" in result:
        controls = result["small_controls"]
        value["new_small_controls"] = {k: controls[k] for k in
            ("status", "groups_planned", "groups_completed", "assertions_attempted", "assertions_passed")}
        failure = controls.get("failure")
        value["new_small_controls"]["failure"] = None if failure is None else {
            "group": failure["group"], "type": failure["type"], "code": "synthetic_control_failure"}
    value["source_postcheck_errors"] = [
        {"type": item["type"], "code": "bound_identity_or_read_failure"} for item in result.get("source_postcheck_errors", [])]
    value["cost_scope"] = "This read-only audit is additional work, not part of original model execution."
    value["scientific_scope"] = "Four fixed synthetic greedy sequences and 32 fitted prefixes on one fixed checkpoint."
    value["limitations"] = [
        "No new model inference, hidden-state generation, solver, or checkpoint load.",
        "Full parameter restoration is reviewed from bound source and original hash records, not independently reloaded full weights.",
        "The strict KL bounds are for exact softmax of saved logits at the 32 observed prefixes, not a sequence-distribution bound.",
        "No holdout, general knowledge retention, decentralized network throughput, or global optimum claim."]
    return value


def write_json_once(path, value):
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()
    if len(raw) > 4*1024**2:
        raise ValueError("audit_output_cap")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return record(raw)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze", required=True)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--freeze-bytes", required=True, type=int)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    start, cpu_start = time.monotonic(), resource.getrusage(resource.RUSAGE_SELF)
    result = {"schema": "pft.pythia.v3.independent_array_audit.result.v1", "status": "running",
              "all_planned_actual_checks_completed": False, "trace": {k: 0 for k in COUNTERS},
              "failed_checks": [], "source_postcheck_errors": [],
              "explicit_zero_work": {"model_instantiation": 0, "model_forwards": 0, "checkpoint_reads": 0,
                  "optimizer_or_svd": 0, "old_qualification_runs": 0, "cloud_actions": 0},
              "io_scope": {"bound_file_bytes_read": "logical filesystem bytes including after-read hashes",
                  "outer_member_bytes_read": "logical ZIP payload bytes; nested NPZ payloads counted separately",
                  "npy_member_bytes_read": "logical NPY bytes, not additional independent input files",
                  "physical_storage_io_bytes": None}}
    out, created = Path(args.out), False
    result["output_directory_private"] = str(out)
    result["interpreter_private"] = {"executable": sys.executable, "version": sys.version}
    try:
        out.mkdir(parents=False, exist_ok=False)
        created = True
        perform(Path(args.freeze), {"bytes": args.freeze_bytes, "sha256": args.freeze_sha256}, result)
    except BaseException as error:
        result["status"] = "failed"
        text = str(error)
        safe = text and len(text) <= 160 and all(c.islower() or c.isdigit() or c == "_" for c in text)
        result["error_code"] = {"type": type(error).__name__, "code": text if safe else "ordinary_exception"}
        result["exception_private"] = {"type": type(error).__name__, "message": text,
                                       "traceback": traceback.format_exc()}
    finally:
        bindings = dict(result.pop("_read_bindings", {}))
        result["bound_input_identities_before_private"] = bindings
        after = {}
        for path, identity in bindings.items():
            try:
                after[path] = record(read_bound(path, identity, result))
            except BaseException as error:
                result["source_postcheck_errors"].append({"path": path, "type": type(error).__name__, "message": str(error)})
        result.pop("_read_bindings", None)
        result.pop("_protocol", None)
        result.pop("_operator_forward_counts", None)
        result["bound_input_identities_after_private"] = after
        result["source_and_inputs_unchanged_after"] = bool(bindings) and after == bindings and not result["source_postcheck_errors"]
        if not result["source_and_inputs_unchanged_after"]:
            result["status"] = "failed"
        now = resource.getrusage(resource.RUSAGE_SELF)
        result["cost"] = {"audit_main_wall_seconds": time.monotonic()-start,
                          "audit_main_cpu_user_seconds": now.ru_utime-cpu_start.ru_utime,
                          "audit_main_cpu_system_seconds": now.ru_stime-cpu_start.ru_stime,
                          "process_peak_rss_kib": now.ru_maxrss,
                          "scope": "main and completed post-read hashes, before JSON output serialization; whole child in operator"}
        if created:
            private_id = write_json_once(out/"V3_ARRAY_AUDIT_PRIVATE.json", result)
            public = public_projection(result)
            public["private_result_sha256"] = private_id["sha256"]
            public_id = write_json_once(out/"V3_ARRAY_AUDIT_PUBLIC.json", public)
            print(json.dumps({"status": result["status"], "private_result": private_id, "public_result": public_id}, sort_keys=True))
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())

