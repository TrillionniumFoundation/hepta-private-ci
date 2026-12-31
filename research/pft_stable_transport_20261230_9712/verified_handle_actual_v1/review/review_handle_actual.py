"""Read existing sealed evidence only; never import/call any experiment module."""
from pathlib import Path
from collections import Counter, defaultdict
from copy import deepcopy
import hashlib
import json
import math
import resource
import sys
import time

BASE = Path(sys.argv[1]).resolve()
OUT = Path(sys.argv[2]).resolve()
V1, V2 = BASE / "adapter_v1", BASE / "adapter_v2"
ACTUAL = V2 / "actual_v1"
READS, CACHE, CHECKS = [], {}, []
START, CPU = time.perf_counter(), time.process_time()
EXPECTED_PUBLIC = "683e7e11979287c61ac84fd1c7bec102467b5d9438ee3243df1aef72441d3433"


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def raw(path, mode="metadata"):
    path = Path(path)
    if path.is_symlink():
        raise ValueError("symlink is not a fixed review input")
    path = path.resolve()
    if path in CACHE:
        return CACHE[path]
    if path.suffix.lower() == ".npz":
        raise ValueError("NPZ is forbidden in this review")
    if not path.is_file() or path.is_symlink() or path.stat().st_size > 8388608:
        raise ValueError("fixed ordinary file/size bound")
    data = path.read_bytes()
    CACHE[path] = data
    READS.append({"path": str(path), "mode": mode, **identity(data)})
    return data


def document(path, mode="metadata"):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate JSON key in evidence")
            result[key] = value
        return result
    return json.loads(raw(path, mode), object_pairs_hook=unique)


def check(name, condition, detail=None):
    CHECKS.append({"check": name, "passed": bool(condition), "detail": detail})


def close(a, b):
    return abs(a - b) <= 1e-12


def write(name, value):
    data = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with (OUT / name).open("xb") as stream:
        stream.write(data)
    return identity(data)


OUT.mkdir(parents=False, exist_ok=False)
public = document(ACTUAL / "audit/HANDLE_PUBLIC_RESULTS.json")
operator = document(ACTUAL / "HANDLE_OPERATOR_RECEIPT.json")
audit = document(ACTUAL / "audit/HANDLE_AUDIT.private.json", "private trace metadata; no State payload output")
seal = document(ACTUAL / "audit/HANDLE_SEAL.json")
frozen = document(V2 / "ACTUAL_FREEZE_V1.json")
profile = document(V2 / "INPUT_BINDINGS_V1.json")
public_id = identity(raw(ACTUAL / "audit/HANDLE_PUBLIC_RESULTS.json"))
check("root_observed_public_identity", public_id == {"bytes": 119822, "sha256": EXPECTED_PUBLIC})
child = operator["child"]
check("known_normal_terminal", operator["status"] == "passed" and child["child_exit_code"] == 0
      and child["normal_success"] is True and child["complete_child_cost_available"] is True
      and child["terminal_unknown"] is False and child["wall_timed_out"] is False
      and child["cleanup_completed"] is True and child["cleanup_kill_sent"] == 0
      and operator["validation_errors"] == [] and operator["retries"] == 0)
check("single_original_actual", public["experiment_attempts"] == public["experiment_completions"] == 1)
check("public_operator_identity", public_id == operator["public"])
audit_id = identity(raw(ACTUAL / "audit/HANDLE_AUDIT.private.json"))
check("private_audit_identity", audit_id == public["private_audit_identity"])
freeze_id = identity(raw(V2 / "ACTUAL_FREEZE_V1.json"))
check("freeze_identity", public["freeze_sha256"] == seal["freeze_sha256"] == freeze_id["sha256"])

projected = dict(audit)
projected["api_calls"] = []
for row in audit["api_calls"]:
    clean = {k: v for k, v in row.items() if k != "trace"}
    trace = row["trace"]
    clean["wrapper_work"] = trace.get("wrapper_work", {})
    clean["legacy_calls"] = [{k: v for k, v in item.items() if k in
        ("api", "status", "call_entered", "completed", "error_type", "error")}
        for item in trace.get("legacy_calls", [])]
    projected["api_calls"].append(clean)
projected["full_API_trace_scope"] = "complete traces in HANDLE_AUDIT.private.json"
projected["private_audit_identity"] = audit_id
projected["artifacts"] = public["artifacts"]
check("complete_public_projection", projected == public)
check("artifact_lifecycle_before_audit_write",
      public["artifacts"][:2] == audit["artifacts"] and len(public["artifacts"]) == 3
      and {k: public["artifacts"][2][k] for k in ("bytes", "sha256")} == audit_id)

expected_api = {"open": 1, "admit_message": 5, "admit_state": 1, "apply": 12,
                "export": 10, "usage": 1, "close": 1}
rows = audit["api_calls"]
counts = dict(Counter(row["family"] for row in rows))
check("31_exact_API_roster", len(rows) == 31 and counts == expected_api)
check("attempt_and_completion", all(row["attempted"] is True and row["completed"] is True
      and row["trace"]["completed"] is True and row["trace"]["status"] == "completed" for row in rows)
      and public["api_counts"] == {k: {"attempted": n, "completed": n} for k, n in expected_api.items()})
api_cost = {}
for family in expected_api:
    selected = [row for row in rows if row["family"] == family]
    totals = {key: sum(row[key] for row in selected) for key in ("wall_seconds", "cpu_seconds")}
    api_cost[family] = {"calls": len(selected), **totals}
    check("API_cost_" + family, all(close(totals[k], public["API_cost_by_family"][family][k])
                                   for k in totals))

events = {(branch, event["offset"]): event
          for branch, values in public["transition_events"].items() for event in values}
duplicates = {("forward", 4), ("withdrawal", 1), ("withdrawal", 2)}
apply_rows, assembly_rows, legacy_counts = [], [], Counter()
for row in rows:
    trace = row["trace"]
    for call in trace.get("legacy_calls", []):
        legacy_counts[call["api"]] += 1
        check("legacy_terminal_" + row["family"] + "_" + row["label"] + "_" + call["api"],
              call["call_entered"] is True and call["completed"] is True and call["status"] == "completed")
        counters = []
        for where, work in (("work", call.get("work", {})),
                            ("detail.work", call.get("detail", {}).get("work", {}))):
            if "state_assembly_attempted" in work or "state_assembly_completed" in work:
                counters.append({"where": where, "attempted": work.get("state_assembly_attempted", 0),
                                 "completed": work.get("state_assembly_completed", 0)})
        if counters:
            check("nonduplicated_assembly_meter_" + row["family"] + "_" + row["label"], len(counters) == 1)
            assembly_rows.append({"family": row["family"], "label": row["label"],
                                  "legacy_api": call["api"], **counters[0]})
    if row["family"] != "apply":
        continue
    branch, offset = row["label"].split(":")
    key = branch, int(offset)
    duplicate = key in duplicates
    event = events[key]
    calls = trace["legacy_calls"]
    check("apply_semantics_" + row["label"], event["same_parent_handle"] is duplicate
          and event["expected_duplicate"] is duplicate and event["semantic_checks_completed"] is True
          and trace["registry_committed"] is (not duplicate)
          and (calls == [] if duplicate else len(calls) == 1 and calls[0]["api"] == "assemble"))
    apply_rows.append({"label": row["label"], "duplicate": duplicate, "legacy_calls": len(calls),
                       "wall_seconds": row["wall_seconds"], "cpu_seconds": row["cpu_seconds"],
                       "wrapper_units_completed": trace["wrapper_work"]["units_completed"]})
check("apply_9_changes_3_duplicates", len(apply_rows) == 12 and sum(r["duplicate"] for r in apply_rows) == 3)
check("full_sequence_10_state_assemblies", len(assembly_rows) == 10
      and sum(r["attempted"] for r in assembly_rows) == sum(r["completed"] for r in assembly_rows) == 10
      and sum(r["family"] == "apply" for r in assembly_rows) == 9
      and sum(r["family"] == "admit_state" for r in assembly_rows) == 1)
for duplicate, name in ((False, "changed_original_assemble"), (True, "same_parent_duplicate")):
    selected = [row for row in apply_rows if row["duplicate"] is duplicate]
    check("apply_cost_" + name, public["apply_cost_by_semantics"][name]["calls"] == len(selected)
          and all(close(sum(row[k] for row in selected), public["apply_cost_by_semantics"][name][k])
                  for k in ("wall_seconds", "cpu_seconds")))

labels = {*(f"S{i}" for i in range(6)), *(f"M{i}" for i in range(5)), "C0", "C1"}
comparisons = public["comparisons"]
check("13_named_comparisons", len(comparisons) == 13 and {r["label"] for r in comparisons} == labels
      and comparisons == audit["comparisons"] and all(r["attempted"] is True
      and r["completed"] is True and r["equal"] is True for r in comparisons))
check("comparison_methods", Counter(r["method"] for r in comparisons) == {
    "sealed_state_canonical_bytes_and_SHA": 6, "state_projection": 5,
    "canonical_State_bytes": 1, "initial_State_bytes": 1})
exports = {row["label"]: row["output_identity"] for row in rows if row["family"] == "export"}
check("10_exports_initial_immutable", len(exports) == 10 and exports["initial_before"] == exports["initial_after"])
for label in ("forward:3", "forward:4", "reverse:3", "forward_final"):
    check("export_identity_" + label, exports[label] == public["final_states"]["forward"])
for label in ("withdrawal:0", "withdrawal:1", "withdrawal:2", "withdrawal_final"):
    check("export_identity_" + label, exports[label] == public["final_states"]["withdrawal"])

source_records = frozen["files"]
records = dict(profile["records"])
records.update({"source:" + key: value for key, value in source_records.items()})
records["current_freeze"] = {"path": str(V2 / "ACTUAL_FREEZE_V1.json"), **freeze_id}
expected_identities = {key: {k: row[k] for k in ("bytes", "sha256")} for key, row in records.items()}
aliases = defaultdict(list)
observed = {}
for key, row in records.items():
    aliases[row["path"]].append(key)
    mode = "hash/bytes only; not JSON-decoded" if key in {
        "forward_input", "withdrawal_input", "expected_full", "expected_withdrawn"} else "identity binding"
    observed[key] = identity(raw(row["path"], mode))
aliases = {path: sorted(keys) for path, keys in aliases.items() if len(keys) > 1}
check("60_bindings_57_pathnames", len(records) == public["binding_key_count"] == 60
      and len({r["path"] for r in records.values()}) == public["distinct_binding_pathnames"] == 57
      and aliases == {k: sorted(v) for k, v in public["binding_aliases"].items()})
check("all_input_source_current_bytes", observed == expected_identities == public["bindings_before"]
      == public["bindings_after"] == audit["bindings_before"] == audit["bindings_after"])
source_expected = {key: {k: row[k] for k in ("bytes", "sha256")} for key, row in source_records.items()}
check("45_operator_source_bindings", len(source_expected) == 45
      and source_expected == operator["source_before"] == operator["source_after"]
      and not operator["source_errors_before"] and not operator["source_errors_after"])
check("no_binding_errors", not public["binding_errors_before"] and not public["binding_errors_after"]
      and not public["bindings_not_read"] and public["all_bound_bytes_unchanged"] is True
      and public["freeze_unchanged"] is True and operator["source_unchanged"] is True)
sealed = {}
for row in seal["files"]:
    data = raw(ACTUAL / "audit" / row["name"], "sealed artifact identity; no State JSON decoding")
    sealed[row["name"]] = identity(data)
    check("sealed_artifact_" + row["name"], sealed[row["name"]] ==
          {k: row[k] for k in ("bytes", "sha256")})
check("sealed_roster", len(seal["files"]) == len(sealed) == 4
      and sealed == operator["sealed_outputs"] and seal["status"] == "passed")
direct_final = {}
for branch, role in (("forward", "expected_full"), ("withdrawal", "expected_withdrawn")):
    actual_path = ACTUAL / "audit" / (branch.upper() + "_STATE.private.json")
    expected_path = records[role]["path"]
    equal = raw(actual_path, "opaque State bytes only") == raw(expected_path, "opaque State bytes only")
    direct_final[branch] = {"equal_bytes": equal, "identity": identity(raw(actual_path))}
    check("independent_final_bytes_" + branch, equal and direct_final[branch]["identity"] ==
          public["final_states"][branch])

for label, result in (("actual_child", public), ("actual_operator", operator)):
    events_read = result["file_events"]
    check(label + "_explicit_read_accounting",
          result["file_reads_attempted"] == len(events_read)
          and result["file_reads_completed"] == sum(r["completed"] is True for r in events_read)
          and result["instrumented_file_bytes_returned"] == sum(r["bytes_returned"] for r in events_read))
    for key in ("NPZ_reads", "model_forwards", "optimizer_calls", "candidate_constructions",
                "binary_encodes", "binary_decodes", "physical_network_experiments"):
        check(label + "_zero_" + key, result[key] == 0)
check("no_optimizer_batches_or_old_suites", public["new_envelope_batch_preparations"] == 0
      and public["old_qualification_suites_rerun"] == 0 and public["physical_io_bytes"] is None)

history = []
for revision in ("adapter_v1", "adapter_v2"):
    directory = BASE / revision / "qualification_v1"
    controls_path, operator_path = directory / "ADAPTER_CONTROLS.json", directory / "ADAPTER_QUALIFICATION_OPERATOR.json"
    controls, op = document(controls_path, "qualification history"), document(operator_path, "qualification history")
    expected_passes = 7 if revision == "adapter_v1" else 8
    check(revision + "_qualification_history", controls["attempted"] == len(controls["cases"]) == 8
          and controls["passed"] == sum(r["passed"] is True for r in controls["cases"]) == expected_passes
          and op["child"]["child_exit_code"] == (1 if expected_passes == 7 else 0)
          and op["controls"] == identity(raw(controls_path))
          and op["source_unchanged"] is True and op["freeze_unchanged"] is True
          and controls["real_Arena_API_calls"] == 0 and controls["actual_private_JSON_parses"] == 0)
    failures = [r for r in controls["cases"] if r["passed"] is not True]
    if revision == "adapter_v1":
        check("V1_failure_exactly_test_KeyError", len(failures) == 1
              and failures[0]["name"] == "pinned_profile_and_capacity"
              and failures[0]["error_type"] == "KeyError"
              and failures[0]["error"] == "'file_reads_completed'")
    else:
        check("V2_all_eight_passed", not failures)
    costs = {"internal_controls_scope": controls["cost"],
             "whole_qualification_child_tree": {k: op["child"][k] for k in (
                 "whole_child_tree_cpu_seconds", "whole_child_tree_wall_seconds",
                 "waited_process_peak_rss_kib", "child_exit_code", "wall_timed_out", "cleanup_kill_sent")},
             "operator_self_cpu_seconds": op["operator_self_cpu_seconds"],
             "operator_wall_seconds": op["operator_wall_seconds"],
             "nested_CLI_subsets_do_not_add_again": [{k: row[k] for k in (
                 "whole_child_tree_cpu_seconds", "whole_child_tree_wall_seconds",
                 "waited_process_peak_rss_kib", "child_exit_code")} for row in controls["cli_children"]]}
    history.append({"revision": revision, "attempted": controls["attempted"], "passed": controls["passed"],
        "controls_original_identity": identity(raw(controls_path)), "operator_original_identity": identity(raw(operator_path)),
        "status": op["status"], "cases": controls["cases"], "costs": costs,
        "source_review_sha256": controls["source_review_sha256"],
        "scope": "new adapter qualification, mock APIs and two real negative CLIs; zero real Arena",
        "real_Arena_API_calls": controls["real_Arena_API_calls"], "old_qualification_suites_rerun": controls["old_qualification_suites_rerun"]})
    projection = {"schema": "hepta.handle-adapter.qualification-public-projection.v1",
        "derived_from_original_bytes": identity(raw(controls_path)),
        "full_original_record_retained_privately": True,
        **history[-1], "omitted": ["mock/engine full API traces", "synthetic State content", "nested raw CLI outputs"]}
    write(revision.upper() + "_CONTROLS_PUBLIC.json", projection)

python_diff = []
for path in sorted(V1.glob("*.py")):
    a, b = raw(path, "source diff bytes"), raw(V2 / path.name, "source diff bytes")
    python_diff.append({"path": path.name, "v1": identity(a), "v2": identity(b), "equal": a == b})
check("15_top_python_14_unchanged", len(python_diff) == 15
      and [r["path"] for r in python_diff if not r["equal"]] == ["test_handle_actual_adapter.py"])
old_test = raw(V1 / "test_handle_actual_adapter.py")
new_test = raw(V2 / "test_handle_actual_adapter.py")
needle = b'reads["file_reads_completed"] == 0'
check("only_test_counter_fix", old_test.count(needle) == 1
      and old_test.replace(needle, b'reads.get("file_reads_completed", 0) == 0') == new_test)
old_profile = document(V1 / "INPUT_BINDINGS_V1.json")
check("profile_only_path_relocation",
      json.loads(json.dumps(old_profile).replace(str(V1), str(V2))) == profile)
wrapper_equal = []
for path in sorted((V1 / "qualified_wrapper").rglob("*")):
    if path.is_file() and "__pycache__" not in path.parts:
        relative = path.relative_to(V1 / "qualified_wrapper")
        counterpart = V2 / "qualified_wrapper" / relative
        wrapper_equal.append({"path": str(relative), "equal": raw(path, "unchanged qualified wrapper bytes") ==
                              raw(counterpart, "unchanged qualified wrapper bytes")})
check("all_copied_qualified_wrapper_bytes_unchanged", all(r["equal"] for r in wrapper_equal)
      and {str(p.relative_to(V1 / "qualified_wrapper")) for p in (V1 / "qualified_wrapper").rglob("*")
           if p.is_file() and "__pycache__" not in p.parts} ==
          {str(p.relative_to(V2 / "qualified_wrapper")) for p in (V2 / "qualified_wrapper").rglob("*")
           if p.is_file() and "__pycache__" not in p.parts})

historical_path = V2 / "qualified_wrapper/qualification_v2/CONTROLS.json"
historical = document(historical_path, "historical original wrapper record only; not rerun")
case_keys = ("name", "attempted", "completed", "passed", "error_type", "error", "wall_seconds", "cpu_seconds")
historical_public = {
    "schema": "hepta.handle-wrapper.historical-qualification-public-projection.v1",
    "derived_from_original_bytes": identity(raw(historical_path)),
    "historical_record_only_not_rerun": True,
    "attempted": historical["attempted"], "passed": historical["passed"],
    "cases": [{k: row[k] for k in case_keys if k in row} for row in historical["cases"]],
    "counts": historical["counts"],
    "recorded_nested_cpu_seconds": historical["nested_cpu_seconds"],
    "recorded_nested_wall_seconds": historical["nested_wall_seconds"],
    "resource_limits": historical["resource_limits"],
    "omitted": ["101 complete API traces", "fixture legacy traces", "raw CLI result bodies", "synthetic State data"],
}
write("HISTORICAL_WRAPPER_CONTROLS_PUBLIC.json", historical_public)

semantics = {
    "handle_actual_common.py": "full source: explicit reads, API clocks, comparison and write scopes",
    "handle_actual_operations.py": "full source: fixed 31 API / 12 transitions / 13 comparisons / 10 exports",
    "handle_actual_engine.py": "full source: metadata-first gate and final binding scans",
    "run_handle_actual.py": "full source: full-trace/public projection and output lifecycle",
    "run_handle_actual_operator.py": "full source: normal terminal, source/seal acceptance and cost boundary",
    "handle_actual_process.py": "full source: bounded child and wait4 cost delegation",
    "qualified_wrapper/verified_handles.py": "selected methods: _perform, admit_state_json, apply, export_state_json",
    "qualified_wrapper/legacy/envelope_ledger.py": "selected definitions: assemble and validate_state",
    "qualified_wrapper/legacy/ledger_codec.py": "restore_state call chain",
    "READONLY_ACTUAL_PROTOCOL_V1_ZH.md": "full protocol; immutable preparation snapshot",
    "ADAPTER_API_AND_SCOPE_V1_ZH.md": "full API/scope document",
    "QUALIFICATION_REVISION_V2.json": "full immutable revision and preserved failure metadata",
    "TEST_ONLY_DIFF_V2.patch": "full one-line test-only difference",
}
semantic_evidence = [{"path": name, "read_scope": scope, **identity(raw(V2 / name, "source/document review"))}
                     for name, scope in semantics.items()]

child_cpu = child["whole_child_tree_cpu_seconds"]
qualification_cpu = sum(row["costs"]["whole_qualification_child_tree"]["whole_child_tree_cpu_seconds"] for row in history)
operator_cpu = operator["operator_self_cpu_seconds"] + sum(row["costs"]["operator_self_cpu_seconds"] for row in history)
totals = {
    "actual_whole_child_wall_seconds": child["whole_child_tree_wall_seconds"],
    "actual_whole_child_cpu_seconds": child_cpu,
    "actual_wait4_peak_rss_kib": child["waited_process_peak_rss_kib"],
    "actual_internal_scope": public["internal_cost"],
    "actual_operator_wall_seconds": operator["whole_operator_wall_seconds"],
    "actual_operator_self_cpu_seconds": operator["operator_self_cpu_seconds"],
    "actual_operator_plus_child_cpu_seconds": child_cpu + operator["operator_self_cpu_seconds"],
    "all_31_API_outer_intervals": {key: sum(row[key] for row in rows) for key in ("wall_seconds", "cpu_seconds")},
    "two_new_qualification_child_trees_cpu_seconds": qualification_cpu,
    "two_qualifications_plus_one_actual_child_trees_cpu_seconds": qualification_cpu + child_cpu,
    "three_operator_self_cpu_seconds": operator_cpu,
    "three_recorded_operators_and_child_trees_cpu_seconds": qualification_cpu + child_cpu + operator_cpu,
    "three_recorded_operator_wall_intervals_sum_seconds": operator["whole_operator_wall_seconds"] +
        sum(row["costs"]["operator_wall_seconds"] for row in history),
    "sum_scope": "recorded intervals only; excludes their final operator receipt serialization and preparation/recovery/review; nested phases/CLIs not added twice",
    "physical_IO_bytes": None, "same_process_only": True,
}
check("exact_known_child_CPU_components", close(child_cpu,
      child["observed_wait4_usage"]["cpu_user_seconds"] + child["observed_wait4_usage"]["cpu_system_seconds"]))
check("internal_not_reported_as_full_child", public["internal_cost"]["self_cpu_seconds"] <= child_cpu
      and public["internal_cost"]["wall_seconds"] <= child["whole_child_tree_wall_seconds"])

review_source_identity = identity(raw(Path(__file__), "reviewer source; metadata-only"))
reviewed_snapshot = list(READS)
changed = []
for row in reviewed_snapshot:
    current = Path(row["path"]).read_bytes()
    if identity(current) != {k: row[k] for k in ("bytes", "sha256")}:
        changed.append(row["path"])
check("read_evidence_unchanged_after_review", not changed, changed)
scientific_prefixes = ("verified_handles", "handle_actual_", "envelope_ledger", "ledger_codec",
                      "ledger_model", "affine_exact", "numpy", "torch")
loaded = [name for name in sys.modules if any(name.startswith(p) for p in scientific_prefixes)]
check("review_imported_no_experiment_module", not loaded, loaded)
evidence_id = write("READ_EVIDENCE_IDENTITIES_V1.json", {
    "schema": "hepta.handle-actual.readonly-review-evidence.v1", "records": reviewed_snapshot,
    "all_rechecked_unchanged": not changed, "no_private_State_JSON_decoding": True,
    "private_audit_JSON_read_for_count_provenance": True, "scientific_modules_imported": loaded})

result = {
    "schema": "hepta.handle-actual.independent-readonly-review.v1",
    "status": "accepted_with_scope_clarifications" if all(row["passed"] for row in CHECKS) else "review_failed",
    "checks": CHECKS, "checks_passed": sum(row["passed"] for row in CHECKS), "checks_total": len(CHECKS),
    "evidence_index_identity": evidence_id, "review_source_identity": review_source_identity,
    "original_actual_public_identity": public_id, "original_actual_audit_identity": audit_id,
    "original_actual_operator_identity": identity(raw(ACTUAL / "HANDLE_OPERATOR_RECEIPT.json")),
    "original_actual_freeze_identity": freeze_id,
    "api_counts_independently_counted": counts, "legacy_calls_by_entrypoint": dict(legacy_counts),
    "API_cost_by_family": api_cost, "apply_records": apply_rows,
    "state_assembly_records": assembly_rows,
    "state_assembly_total_attempted": sum(r["attempted"] for r in assembly_rows),
    "state_assembly_total_completed": sum(r["completed"] for r in assembly_rows), "state_assembly_scope": "9 changed applies plus 1 initial-state admission",
    "comparisons": comparisons, "export_identities": exports, "final_State_opaque_byte_comparisons": direct_final,
    "binding_counts": {"keys": len(records), "distinct_pathnames": len({r["path"] for r in records.values()}), "aliases": aliases,
                       "operator_source_keys": len(source_records)},
    "arena_usage": public["arena_usage"], "costs": totals,
    "new_adapter_qualification_history": {"total_attempts": len(history),
        "failed_attempts": sum(r["status"] != "passed" for r in history),
        "successful_attempts": sum(r["status"] == "passed" for r in history), "revisions": history},
    "source_revision_check": {"top_level_Python_files": python_diff, "same_qualified_wrapper_files": wrapper_equal},
    "source_semantic_read_scope": semantic_evidence,
    "explicit_original_read_accounting": {
        "actual_child": {k: public[k] for k in ("file_reads_attempted", "file_reads_completed", "instrumented_file_bytes_returned")},
        "operator": {k: operator[k] for k in ("file_reads_attempted", "file_reads_completed", "instrumented_file_bytes_returned")},
        "scope": public["read_accounting_scope"]},
    "scope_clarifications": [
        "9 direct apply assemble calls is not the complete process assembly count; initial restore adds one.",
        "15 adapter top-level Python files: 14 unchanged, only the test file changed; production paths unchanged.",
        "Actual freeze qualification.attempts=1 is revision-local; total new adapter qualification attempts is 2 with 1 preserved failure.",
        "A 0.0 per-call CPU delta does not mean zero work; duplicate wrapper units are still recorded.",
        "Historical strict apply CPU is an unpaired prior observation, not a repeated speed benchmark.",
        "The 13 comparison outcomes are verified against original source and traces; two retained final State byte strings were independently compared, without re-executing state projections.",
        "Trusted serial same-process handles; no physical network, cross-process transfer, full-model training or solver claim."
    ],
    "review_actions": {"new_Arena_calls": 0, "new_ledger_calls": 0, "new_optimizer_calls": 0,
                      "new_model_forwards": 0, "NPZ_reads": 0, "old_suites_rerun": 0,
                      "qualification_reruns": 0, "private_State_JSON_decodes": 0},
    "readonly_script_cost": {"wall_seconds": time.perf_counter() - START,
                            "process_cpu_seconds": time.process_time() - CPU,
                            "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                            "scope": "this metadata-only script before final JSON write; prior reading and packaging excluded"},
}
result_id = write("HANDLE_ACTUAL_INDEPENDENT_REVIEW_V1.json", result)
print(json.dumps({"status": result["status"], "checks_passed": result["checks_passed"],
                  "checks_total": result["checks_total"], "result_identity": result_id,
                  "failed_checks": [row for row in CHECKS if not row["passed"]],
                  "counts": counts, "all_state_assemblies": len(assembly_rows),
                  "costs": totals, "review_cost": result["readonly_script_cost"]}, ensure_ascii=False))

