"""Bounded read-only binding to the preserved failed first run and its sources."""
import io
from pathlib import Path
import time
import zipfile

from .io_bound import MAX_CONTROL, read_bounded
from .records import decoded, digest, encoded, require
from .verify_model_control import PROTOCOL_SHA256

CONTINUATION_SHA256 = "6965ceff4f68e9c4e096a854cc569fd0c91e930d45ef4c4fc9fe5ee7e3914f44"
OLD_MANIFEST_SHA256 = "ebe58bdf81876ed2a9c306509154f3363a93f1b67e35574365769bfc35329ed8"
MAX_ARCHIVE_BYTES = 16*1048576
MAX_PAYLOAD_BYTES = 64*1048576


def relative(name):
    path = Path(name)
    require(type(name) is str and name and not path.is_absolute()
            and ".." not in path.parts and "\\" not in name, "continuation_relative_path")
    return path


def load_plan(base):
    raw = read_bounded(base/"MODEL_CONTINUATION_V1.json", MAX_CONTROL)
    require(digest(raw) == CONTINUATION_SHA256, "frozen_continuation_protocol")
    plan = decoded(raw)
    original_raw = read_bounded(base/"MODEL_CONTROL_PROTOCOL.json", MAX_CONTROL)
    require(digest(original_raw) == PROTOCOL_SHA256 == plan["original_protocol_sha256"],
            "original_control_protocol_changed")
    original = decoded(original_raw)
    require(plan["schema"] == "hepta.memory-router.model-control-continuation.v1"
            and plan["original_source_manifest_sha256"] == OLD_MANIFEST_SHA256,
            "continuation_protocol_identity")
    require(encoded(plan["cases"]) == encoded(original["cases"][3:])
            and [row["id"] for row in plan["cases"]] == ["M"+str(i).zfill(2) for i in range(4, 17)],
            "only_original_remaining_case_plans")
    require(plan["fixed_science"] == original["fixed_science"]
            and plan["rust_binding"] == original["rust_binding"]
            and plan["failure_policy"] == original["failure_policy"], "continuation_science_changed")
    correction = plan["correction"]
    require(correction["case"] == "M04" and correction["candidate"] == "dimensions"
            and correction["old_mode"] == "uniform_same_query"
            and correction["new_mode"] == "fixed_drive_pair"
            and correction["expected_actual_api_error"] == "DimensionsDiffer"
            and correction["remaining_feature_modes"] == "uniform_same_query"
            and correction["new_initial_readout"] is True
            and correction["old_result_rewritten"] is False, "only_registered_mode_correction")
    registered = plan["registered_totals"]
    require(registered["rust_processes"] == sum(row["rust_children"] for row in plan["cases"]) == 55,
            "continuation_child_budget")
    counts = [sum(row["counts"][i] for row in plan["cases"]) for i in range(4)]
    require(counts == [85, 84, 33, 42] == registered["public_computational_method_requests"]
            == registered["public_computational_method_returns"]
            and registered["public_computational_method_successes"] == [85, 79, 30, 42]
            and sum(counts) == registered["public_computational_method_total"] == 244,
            "continuation_method_budgets")
    require(registered["actual_initial_predictions"] == 13
            and registered["actual_candidate_predictions"] == 29, "continuation_prediction_budgets")
    unchanged = set(original["registered_totals"])-{
        "rust_processes", "public_computational_method_requests",
        "public_computational_method_returns", "public_computational_method_successes",
        "public_computational_method_total", "actual_initial_predictions", "actual_candidate_predictions"}
    require(all(registered[key] == original["registered_totals"][key] for key in unchanged),
            "continuation_changed_other_work")
    return plan


def bind_prior(repository, manifest, plan):
    began, cpu = time.monotonic_ns(), time.process_time_ns()
    prior = plan["prior"]
    raw = read_bounded(repository/relative(prior["archive_path"]), MAX_ARCHIVE_BYTES)
    require(len(raw) == prior["archive_bytes"] and digest(raw) == prior["archive_sha256"],
            "original_failure_archive_binding")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        names = archive.namelist()
        require(len(names) == len(set(names)) == 622, "original_archive_member_set")
        require(sum(info.file_size for info in archive.infolist()) <= MAX_PAYLOAD_BYTES
                and all(0 <= info.file_size <= MAX_ARCHIVE_BYTES for info in archive.infolist()),
                "original_archive_payload_budget")
        inventory_raw = archive.read("MANIFEST.json")
        require(digest(inventory_raw) == prior["manifest_sha256"]
                and len(inventory_raw) <= MAX_CONTROL, "original_archive_manifest")
        inventory = decoded(inventory_raw)
        require(len(inventory["members"]) == 621 and inventory["original_status"] == "failed",
                "original_archive_inventory_scope")
        entries = {}
        for item in inventory["members"]:
            name = item["path"]
            relative(name)
            require(name not in entries, "original_archive_duplicate_inventory_member")
            data = archive.read(name)
            require(len(data) == item["bytes"] and digest(data) == item["sha256"],
                    "original_archive_member_bytes")
            entries[name] = data
        require(set(entries) | {"MANIFEST.json"} == set(names), "original_archive_extra_member")
    prefix = "staging/memory-router-model-control-run-v1/"
    result_raw = entries[prefix+"cases/RESULT.json"]
    require(digest(result_raw) == prior["result_sha256"], "original_failed_result_digest")
    result = decoded(result_raw)
    finish_raw = entries[prefix+"FINISH.json"]
    finish = decoded(finish_raw)
    require(result["status"] == finish["status"] == "failed" and result["failure"] == "M04"
            and result["not_attempted"] == ["M"+str(i).zfill(2) for i in range(5, 17)]
            and [row["case"] for row in result["cases"]] == ["M01", "M02", "M03", "M04"]
            and [row["passed"] for row in result["cases"]] == [True, True, True, False],
            "original_outcome_must_remain_failed")
    require(finish["source_before"] == finish["source_after"]
            and finish["result_sha256"] == digest(result_raw), "original_source_or_result_binding")
    audit_raw = entries["staging/memory-router-model-first-readback-v1/READBACK.json"]
    require(digest(audit_raw) == prior["readback_sha256"], "original_posthoc_readback_binding")
    audit = decoded(audit_raw)
    require(audit["original_result_sha256"] == digest(result_raw)
            and audit["original_finish_sha256"] == digest(finish_raw)
            and audit["confirmed_original_rust_exits"] == 13
            and audit["new_models"] == audit["new_cells"] == audit["new_hia_calls"] == 0,
            "readback_scope")
    old_root = Path(prior["original_run"])
    require(old_root.is_absolute(), "original_run_absolute_path")
    require(len(audit["original_files"]) == 329, "complete_original_execution_inventory")
    for item in audit["original_files"]:
        name = item["path"]
        data = read_bounded(old_root/relative(name), MAX_CONTROL)
        require(data == entries[prefix+name] and len(data) == item["bytes"]
                and digest(data) == item["sha256"], "original_execution_file_changed")
    old_manifest_raw = entries["staging/memory-router-model-control-plan-v1/SOURCES.json"]
    require(digest(old_manifest_raw) == OLD_MANIFEST_SHA256, "original_source_manifest_binding")
    old_manifest = decoded(old_manifest_raw)
    current = {item["path"]:item for item in manifest["sources"]}
    require(len(current) == len(manifest["sources"]) and len(old_manifest["sources"]) == 51,
            "project_source_closure_identity")
    for item in old_manifest["sources"]:
        name = item["path"]
        require(current.get(name) == item and digest(read_bounded(repository/relative(name), MAX_CONTROL))
                == item["sha256"], "one_of_51_original_sources_changed")
    actual = result["accounting"]
    require(not actual["incomplete_cases"] and actual["missing_actual_calls"] == 0,
            "original_actual_accounting_incomplete")
    total = actual["complete_case_totals"]
    require(total["rust_children"] == 13 and total["initial_predictions"] == 3
            and total["candidate_predictions"] == 6
            and total["exact_pair_attempts"] == total["exact_pair_returns"]
            == total["bound_state_publications"] == 0, "original_known_work")
    apis = plan["counter_order"]
    for field in ("requests", "returns", "successes"):
        require([total["methods"][api][field] for api in apis] == [20, 19, 8, 9],
                "original_method_counts")
    return dict(original_status="failed", result_sha256=digest(result_raw),
        finish_sha256=digest(finish_raw), archive_sha256=digest(raw),
        archive_members=len(names), original_execution_files=329, original_project_sources=51,
        readback_sha256=digest(audit_raw), original_cases=result["cases"], accounting=actual,
        wall_ns=time.monotonic_ns()-began, parent_cpu_ns=time.process_time_ns()-cpu,
        new_model_calls=0, new_cell_calls=0, private_origins_recreated=0)


def cumulative(original, continuation):
    from .verify_model_control import totals
    rows = [dict(case="original/"+row["case"], verified_counts=row["verified_counts"])
            for row in original["original_cases"]]
    rows += [dict(case="continuation/"+row["case"], verified_counts=row["verified_counts"])
             for row in continuation]
    return totals(rows)
