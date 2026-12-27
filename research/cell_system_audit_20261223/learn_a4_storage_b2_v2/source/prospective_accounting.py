"""B2 retains the B1 prospective cost estimand; only aggregate storage changes."""
import os
import pathlib
from bindings import require, pinned, pin, decode, put, put_json
from storage_contract import LIMIT_BYTES

MODE = "fixed_assets_prospective_B1"
HISTORY_SCHEMA = "hepta.learn.har.a4-historical-costs.b1"
ASSET_SCHEMA = "hepta.learn.har.a4-frozen-assets.b1"
MATERIALIZABLE = {
    "a2_binary", "a2_source_manifest", "a2_qualification",
    "a2_parent_qualification", "a2_capacity_admission",
    "encoding.encoder", "encoding.tokenizer", "encoding.quantization",
    "encoding.preprocessing", "encoding.adapter", "library.eligibility", "library.update",
}


def contract(config, source_root):
    require(config["accounting_mode"] == MODE, "explicit new prospective estimand")
    expected = pin(pathlib.Path(source_root) / "protocol/ACCOUNTING_B2.json", 65536)
    require(config["accounting_contract"] == expected, "original reviewed B2 storage extension under the B1 cost estimand")
    value = decode(pinned(expected, 65536))
    require(value["accounting_mode"] == MODE
            and value["historical_raw_to_result_complete"] is False
            and value["original_protocol_replaced"] is False
            and value["unit_count"] == 56 and value["unit_active_limit_ns"] == 1_200_000_000_000
            and value["unit_output_limit_bytes"] == LIMIT_BYTES
            and value["storage_contract_sha256"] == config["storage_contract"]["sha256"],
            "B2 changes aggregate output capacity only; the B1 cost estimand and other limits remain")
    return value


def historical(config):
    original = config["historical_cost_inventory"]
    value = decode(pinned(original, 4 * 1048576))
    require(value["schema"] == HISTORY_SCHEMA and value["accounting_mode"] == MODE
            and value["raw_to_result_complete"] is False
            and value["historical_total_active_ns"] is None
            and value["historical_unknown_replaced_with_zero"] is False
            and value["history_inventory_exhaustive"] is False,
            "historical incompleteness remains explicit, never a zero COMPLETE row")
    reports = value["original_scope_reports"]
    require(type(reports) is list and 2 <= len(reports) <= 16,
            "original A1/HAR and A2 scope reviews are retained")
    seen = set()
    for report in reports:
        pinned(report, 4 * 1048576)
        require(report["sha256"] not in seen, "unique original history scope report")
        seen.add(report["sha256"])
    require(value["known_failure_originals_retained"] is True
            and value["conditional_run_is_not_total_historical_cost"] is True,
            "old development, failure and UNKNOWN intervals are not deleted")
    return {"inventory": original, "original_scope_reports": reports,
            "historical_total_active_ns": None, "raw_to_result_complete": False,
            "not_projected_into_complete_cost_rows": True}


def initial_shared(config, source_root, origin, after):
    """Bind the raw first probe to the subsequently verified original h owner."""
    contract(config, source_root)
    history = historical(config)
    owner = after["owner_binding"]
    require(origin["schema"] == "hepta.learn.har.a4-prospective-origin.b1"
            and origin["source_input_verification_started"] is False
            and origin["scientific_modules_loaded"] is False
            and origin["all_prior_history_costs_measured_here"] is False,
            "the actual first setup probe, not a history-derived timestamp")
    require(origin["cgroup"] == after["cgroup"]
            and origin["clock_id"] == after["clock_id"]
            and origin["boot_id"] == owner["boot_id"]
            and origin["time_namespace"] == owner["controller"]["time_namespace"]
            and origin["pids"] == after["pids"] == owner["allowed_owner_pids"]
            and after["quiescent"] is True, "same original exclusive runtime at both samples")
    for role in ("controller", "supervisor"):
        earlier, current = origin[role], owner[role]
        require(earlier["pid"] == current["pid"]
                and earlier["parent_pid"] == current["parent_pid"]
                and earlier["identity"] == current["identity"],
                "original boot/start-tick identity, never a reused PID: " + role)
    require(origin["cpu_max"] == after["cpu_max"]
            and origin["memory_max"] == str(after["memory_max_bytes"]),
            "same bounded original cgroup")
    start, end = origin["monotonic_ns"], after["clock"]["monotonic_ns"]
    require(type(start) is int and type(end) is int and 0 <= start <= end,
            "one actual monotonic interval, no Unix timestamp conversion")
    cpu0, cpu1 = origin["cpu_usage_ns"], after["cpu_usage_ns"]
    require(type(cpu0) is int and type(cpu1) is int and 0 <= cpu0 <= cpu1,
            "original nondecreasing whole-cgroup CPU observations")
    return {"schema": "hepta.learn.har.a4-prospective-initial-shared.b1",
            "accounting_mode": MODE, "status": "COMPLETE_OBSERVED_INTERVAL",
            "active_ns": end - start, "original_before": origin, "actual_after": after,
            "cpu_ns": cpu1 - cpu0, "cpu_coverage": "COMPLETE_PROCESS_TREE",
            "cpu_counter_sample_order": "before each wall timestamp; not simultaneous",
            "cgroup_memory_peak_bytes": after["cgroup_memory_peak_bytes"],
            "rss_basis": "TREE_PEAK_UPPER_BOUND", "physical_bytes_written": None,
            "records": [], "history": history,
            "interval_scope": "new controller setup, including argument/source/input/runtime admission",
            "not_historical_prior_work": True,
            "subsequent_setup_and_materialization_in_book_shared_intervals": True}


def _roles(config):
    values = {key: config[key] for key in (
        "python", "a2_binary", "a2_source_manifest", "a2_qualification",
        "a2_parent_qualification", "a2_capacity_admission",
        "baseline_dependencies", "curator_result")}
    values.update({"encoding." + k: v for k, v in config["encoding_files"].items()})
    values.update({"library." + k: v for k, v in config["libraries"].items()})
    return values


def assets(root, config):
    """Verify/copy fixed assets once; never fit data or open held-out payloads."""
    original = config["frozen_asset_manifest"]
    value = decode(pinned(original, 4 * 1048576))
    roles = _roles(config)
    require(value["schema"] == ASSET_SCHEMA and value["accounting_mode"] == MODE
            and value["source_manifest"] == config["source_manifest"]
            and value["role_pins"] == roles,
            "exact root-bound source and complete non-payload asset frontier")
    require(value["decision_basis"]["curator_result"] == config["curator_result"]
            and value["decision_basis"]["A2_qualification"] == config["a2_qualification"]
            and value["decision_basis"]["formal_training_or_V_E_utility_observed"] is True
            and value["decision_basis"]["prior_B1_E_released"] is False
            and value["decision_basis"]["capacity_only_revision"] is True
            and value["decision_basis"]["prior_study_failure"] == config["prior_study_failure"]
            and value["original_asset_creation_costs_complete"] is False,
            "new capacity-only study declares the prior failed training prefix and unopened E")
    copies = value["materializations"]
    require(type(copies) is list and len(copies) <= len(MATERIALIZABLE),
            "fixed bounded local materialization list")
    folder = pathlib.Path(root) / "assets"
    folder.mkdir()
    seen, retained, total = set(), [], 0
    for row in copies:
        role = row["role"]
        require(role in MATERIALIZABLE and role not in seen and row["destination"] == roles[role],
                "one authorized asset copy, not preprocessing or arbitrary overwrite")
        destination = row["destination"]
        require(pathlib.Path(destination["path"]).parent == folder
                and destination["path"] != row["origin"]["path"],
                "new exact output asset path with a distinct fixed origin")
        require(destination["bytes"] == row["origin"]["bytes"]
                and destination["sha256"] == row["origin"]["sha256"],
                "byte-preserving materialization of the already frozen artifact")
        total += destination["bytes"]
        require(total <= 160 * 1048576, "bounded fixed asset copy total")
        raw = pinned(row["origin"], 128 * 1048576)
        actual = put(destination["path"], raw, 128 * 1048576)
        require(actual == destination, "actual copied bytes, never reconstructed parameters")
        os.chmod(destination["path"], 0o700 if role == "a2_binary" else 0o600)
        require(pin(destination["path"], 128 * 1048576) == destination, "retained fixed asset identity")
        seen.add(role)
        retained.append({"role": role, "origin": row["origin"], "actual_destination": actual})
    for record in roles.values():
        pinned(record, 128 * 1048576)
    curator = decode(pinned(config["curator_result"], 1048576))
    require(value["deferred_data_outputs"] == curator["outputs"]
            and value["deferred_normalizer"] == curator["normalizer"],
            "unchanged original prepared data pins, never a rewritten curator result")
    # Metadata equality does not open any train/V/E feature or label file.
    # Those original files keep their existing role-specific admission gates.
    receipt = {"schema": "hepta.learn.har.a4-asset-admission.b1",
               "accounting_mode": MODE, "original_manifest": original,
               "materializations": retained, "verified_non_payload_roles": roles,
               "original_deferred_payload_pins": curator["outputs"],
               "official_feature_or_label_payloads_opened_here": 0,
               "normalizer_refits": 0, "numeric_models_or_training": 0,
               "all_actual_verification_and_copies_in_prospective_shared_time": True,
               "cross_host_asset_acquisition_not_claimed_as_measured_here": True}
    return put_json(pathlib.Path(root) / "FIXED_ASSET_ADMISSION.json", receipt, 4 * 1048576)
