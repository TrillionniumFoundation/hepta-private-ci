"""Bind the failed first suite, unchanged G01 sources and the three-case plan."""
from pathlib import Path

from . import live_binding
from .live_first_archive import ARCHIVE_SHA, checked_archive, member_bytes
from ..io_bound import MAX_CONTROL, read_bounded
from ..records import decoded, digest, require

PROTOCOL_SHA = "2988118c00ed23d72b004bc10fdf2a3927e14d3b0a09e7823c04934c53578038"
ORIGINAL_SOURCES_SHA = "fe0695c8c725a2213e2e9cd437ce4e7c564d08747c8cf0c6a1cb248a7f667585"
CASE_IDS = ("L02", "L03", "L04")


def plan():
    raw = read_bounded(Path(__file__).with_name("OWNER_CONTINUATION_V1.json"), MAX_CONTROL)
    require(digest(raw) == PROTOCOL_SHA, "continuation_frozen_protocol")
    value = decoded(raw)
    require(value["schema"] == "hepta.memory-feedback.live-continuation-protocol.v1"
            and value["selected_original_indices"] == [1, 2, 3]
            and value["cases"] == live_binding.plan()["cases"][1:]
            and tuple(case["id"] for case in value["cases"]) == CASE_IDS,
            "continuation_only_original_unattempted_cases")
    return value


def load_manifest(path, expected):
    value = live_binding.load_manifest(path, expected)
    require(value["continuation_protocol_sha256"] == PROTOCOL_SHA
            and value["first_live_archive_sha256"] == ARCHIVE_SHA,
            "continuation_source_manifest_scope")
    return value


def _original(archive, rows, name, expected):
    raw = member_bytes(archive, name)
    row = rows[name]
    require(digest(raw) == expected == row["sha256"]
            and raw == read_bounded(Path(row["original_path"]), MAX_CONTROL),
            "continuation_retained_original_bytes:"+name)
    return decoded(raw)


def _same_old_project(value, old_by_name):
    require(value["source_before"] == value["source_after"]
            and value["source_before"]["core"]["project"]
            == {name:item["sha256"] for name,item in old_by_name.items()},
            "continuation_actual_original_source_observation")


def _source_delta(repository, manifest, old, declared):
    old_by_name = {item["path"]:item for item in old["sources"]}
    current = {item["path"]:item for item in manifest["sources"]}
    require(len(old_by_name) == 130 and len(current) == len(manifest["sources"])
            and not old["dynamic_loads_for_review"], "continuation_original_source_set")
    changes = {item["path"]:item for item in declared["source_delta"]["changed_original_sources"]}
    require(len(changes) == 2, "continuation_exact_two_collector_changes")
    for name, item in old_by_name.items():
        require(name in current, "continuation_old_source_missing")
        actual = read_bounded(repository/name, MAX_CONTROL)
        require(len(actual) == current[name]["bytes"] and digest(actual) == current[name]["sha256"],
                "continuation_actual_current_source")
        if name in changes:
            delta = changes[name]
            require(item["sha256"] == delta["before_sha256"]
                    and current[name]["sha256"] == delta["after_sha256"]
                    and current[name]["bytes"] == delta["after_bytes"],
                    "continuation_only_reviewed_collector_fix")
        else:
            require(current[name] == item, "continuation_original_scientific_source_changed")
    pending = list(declared["G01_reuse"]["entrypoints"])
    closure = set()
    while pending:
        name = pending.pop()
        if name in closure:
            continue
        require(name in old_by_name, "continuation_G01_import_missing")
        closure.add(name)
        pending.extend(old["project_import_edges"].get(name, ()))
    require(len(closure) == 22 and not closure.intersection(changes),
            "continuation_G01_closure_changed")
    for name in closure:
        require(current[name] == old_by_name[name], "continuation_G01_source_not_original")
    return old_by_name, sorted(closure)


def first_execution(repository, manifest, current):
    declared = plan()
    originals = declared["original"]
    with checked_archive(repository) as (archive, rows):
        old = _original(archive, rows, "frozen-executed-plan-v2/SOURCES.json", ORIGINAL_SOURCES_SHA)
        require(old["source_commit"] == originals["source_commit"],
                "continuation_actual_original_commit")
        old_by_name, closure = _source_delta(repository, manifest, old, declared)
        result = _original(archive, rows, "actual-live-first-failed/cases/RESULT.json",
                           originals["result_sha256"])
        finish = _original(archive, rows, "actual-live-first-failed/FINISH.json",
                           originals["finish_sha256"])
        readback = _original(archive, rows, "posthoc-readback-v3/READBACK.json",
                             originals["posthoc_L01_readback_sha256"])
        trajectory = _original(archive, rows, "posthoc-readback-v3/TRAJECTORY_READBACK.json",
                               originals["posthoc_trajectory_sha256"])
        for value in (result, finish):
            _same_old_project(value, old_by_name)
            require(value["status"] == "failed" and value["source_manifest_sha256"]
                    == ORIGINAL_SOURCES_SHA, "continuation_original_suite_not_reclassified")
        require(finish["qualification"]["exit_code"] == 1
                and finish["result_sha256"] == originals["result_sha256"]
                and not finish["qualification"]["errors"] and not finish["errors"]
                and result["attempted_cases"] == ["L01"] and result["not_attempted"] == list(CASE_IDS)
                and result["actual"] is None and not result["completion_unknown"]
                and result["global_actual_function_entries"] == dict(rust_entries=122, host_entries=240)
                and len(result["cases"]) == 1 and result["cases"][0]["original_cost"] is None,
                "continuation_original_complete_L01_and_unattempted_tail")
        expected_loaded = {str(repository/name):item["sha256"] for name,item in old_by_name.items()}
        expected_loaded.update({str(Path(old["risk_source_directory"])/Path(item["path"]).name):
                                item["sha256"] for item in old["risk_sources"]})
        for phase in ("loaded_before", "loaded_after"):
            require(result[phase] and all(expected_loaded.get(item["path"]) == item["sha256"]
                    for item in result[phase].values()), "continuation_actual_L01_loaded_source")
        require(all(result["loaded_after"].get(name) == item
                    for name,item in result["loaded_before"].items()),
                "continuation_original_module_identity_continuity")
        require(readback["status"] == "accepted_posthoc_original_L01_readback"
                and readback["original_status"] == "failed"
                and readback["new_model_calls"] == readback["new_Cell_calls"] == 0
                and readback["actual_predictions"] == readback["actual_rust_children"] == 122
                and readback["actual_host_pairs"] == 240
                and readback["actual_read_only_risk_returns"] == 249
                and readback["unattempted"] == list(CASE_IDS)
                and readback["original_result"]["sha256"] == originals["result_sha256"]
                and readback["original_finish"]["sha256"] == originals["finish_sha256"]
                and len(trajectory["contexts"]) == 2,
                "continuation_posthoc_readback_only_not_new_inference")
        lease = declared["G01_reuse"]
        guard = _original(archive, rows, "actual-zero-model-G01/case/RESULT.json",
                          lease["result_sha256"])
        guard_finish = _original(archive, rows, "actual-zero-model-G01/FINISH.json",
                                 lease["finish_sha256"])
        for value in (guard, guard_finish):
            _same_old_project(value, old_by_name)
            require(value["status"] == "passed" and not value["errors"]
                    and value["actual_model_or_Cell_calls"] == 0
                    and value["automatic_retry"] is False,
                    "continuation_actual_original_G01_pass")
        require(guard["source_manifest_sha256"] == ORIGINAL_SOURCES_SHA
                and guard_finish["result_sha256"] == lease["result_sha256"]
                and guard_finish["qualification"]["exit_code"] == 0
                and not guard_finish["qualification"]["errors"]
                and guard["control"]["case"] == "G01"
                and guard["control"]["completion_unknown"] is False
                and len(guard["control"]["joins"]) == 2
                and all(row["join_returned"] and row["alive"] is False
                        for row in guard["control"]["joins"]),
                "continuation_original_G01_complete_threads")
        for value in (result, finish, guard, guard_finish):
            old_core = {k:v for k,v in value["source_before"]["core"].items() if k != "project"}
            new_core = {k:v for k,v in current["core"].items() if k != "project"}
            require(old_core == new_core, "continuation_original_compiled_inputs_changed")
        record = dict(original_suite_status="failed", original_result_sha256=originals["result_sha256"],
            original_finish_sha256=originals["finish_sha256"],
            original_source_commit=originals["source_commit"],
            original_source_manifest_sha256=ORIGINAL_SOURCES_SHA,
            original_archive_sha256=ARCHIVE_SHA, verified_archive_payloads=len(rows),
            original_L01_numeric_readback_sha256=originals["posthoc_L01_readback_sha256"],
            original_L01_trajectory_sha256=originals["posthoc_trajectory_sha256"],
            unchanged_original_sources=128, changed_collector_sources=2,
            original_G01_status="passed", G01_result_sha256=lease["result_sha256"],
            G01_source_closure=closure, G01_closure_method="original reviewed conservative AST graph",
            G01_runtime_sys_modules_capture_claimed=False, G01_rerun=False, L01_rerun=False,
            continuation_cases=list(CASE_IDS), new_model_or_Cell_calls=0)
    return record


def frozen(repository, manifest, compiled_build, risk_source):
    current = live_binding.frozen(repository, manifest, compiled_build, risk_source)
    predecessor = first_execution(repository, manifest, current)
    return dict(current=current, predecessor=predecessor, continuation_protocol_sha256=PROTOCOL_SHA)


def loaded_sources(repository, manifest, risk_source):
    return live_binding.loaded_sources(repository, manifest, risk_source)
