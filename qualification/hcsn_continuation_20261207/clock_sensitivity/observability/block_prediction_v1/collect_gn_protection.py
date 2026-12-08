"""Collect already recorded JSON scalars and timings; never open model arrays."""
import hashlib
import json
from pathlib import Path
import time

BASE = Path(__file__).parent
READS = []


def read(name):
    raw = (BASE / name).read_bytes()
    READS.append({"path": name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
    return json.loads(raw)


def main():
    began, cpu = time.perf_counter(), time.process_time()
    prefix = "gn_protection_evidence_v1/functional_K20_GN_protection_directions_v1/"
    result = read(prefix + "results/RESULTS.json")
    returned = read("gn_protection_operation_v1/DIAGNOSTIC_STDOUT.json")
    wrapper = read("gn_protection_operation_v1/WRAPPER.json")
    archive = read("gn_protection_operation_v1/ARCHIVE_STDOUT.json")
    plan = read(prefix + "source/GN_DIRECTION_PROTECTION_INPUTS.json")
    prior = read("GN_BCD_COLLECTION.json")
    if READS[-1]["sha256"] != "b8b834338e8a9aeed528c448a3cfd366c3ef7d39c04760f267221a246954dbd6":
        raise ValueError("original GN/BCD full cost collection differs")
    if not returned["all_eight_complete"] or not all(returned["complete_count_checks"].values()):
        raise ValueError("complete fixed eight-point result required")
    sidecars = []
    for name, field in (
        ("GN_DIRECTION_PROTECTION_PREPARATION.json", "wall_seconds_before_receipt"),
        ("GN_PROTECTION_READER_STATIC_PREFLIGHT.json", "wall_seconds_before_receipt"),
        ("GN_PROTECTION_COMPLETE_STATIC_PREFLIGHT.json", "wall_seconds_before_receipt"),
        ("GN_PROTECTION_SOURCE_PACKET.json", "wall_seconds_before_receipt"),
        ("GN_PROTECTION_LAUNCH_PREFLIGHT.json", "wall_seconds_before_receipt"),
        ("gn_protection_operation_v1/LOCAL_PRESERVATION.json", "wall_seconds_before_receipt"),
        ("gn_protection_evidence_v1/LOCAL_RECOVERY.json", "wall_seconds_before_receipt"),
    ):
        value = read(name)
        sidecars.append({"path": name, "field": field, "seconds": value[field], "sha256": READS[-1]["sha256"]})
    sidecars.append({"path": "gn_protection_operation_v1/ARCHIVE_STDOUT.json",
        "field": "seconds_including_metadata_and_fsync", "seconds": archive["seconds_including_metadata_and_fsync"]})
    science_sidecar_seconds = sum(row["seconds"] for row in sidecars)
    member_seconds = sum(row["wall_seconds_including_checkpoint"] for row in result["rows"])
    shared_outer = wrapper["wrapper_seconds_before_receipt"] - member_seconds
    if shared_outer < 0:
        raise ValueError("nested original member timers exceed the containing interval")
    points = []
    for row, point in zip(result["rows"], plan["points"], strict=True):
        if row["point"] != point["point"]:
            raise ValueError("exact original roster required")
        seed, model, backend = row["point"].split("__")
        previous = next(item for item in prior["all_sixteen_endpoints"] if item["seed"] == int(seed)
            and item["model"] == model + "__" + backend and item["method"] == "GN")
        components = row["protected_components"]
        comparisons = [{**value, "raw_endpoint_fraction_of_original": value["original_endpoint_change"] / value["original_baseline"]}
            for value in [*components, row["total_J"]]]
        incremental = row["wall_seconds_including_checkpoint"] + shared_outer / 8
        points.append({"point": row["point"], "seed": int(seed), "model": int(model), "backend": backend,
            "raw_result": row, "descriptive_components": comparisons,
            "all_five_raw_slopes_negative_NOT_CERTIFIED": all(value["raw_directional"] < 0 for value in components),
            "raw_positive_protection_items_NOT_CERTIFIED": [value["name"] for value in components if value["raw_directional"] > 0],
            "raw_negative_but_endpoint_increased_items_NOT_CAUSAL": [value["name"] for value in components
                if value["raw_directional"] < 0 and value["original_endpoint_change"] > 0],
            "original_all_five_finite_endpoint_items_nonincreasing": all(value["original_endpoint_change"] <= 0 for value in components),
            "allocated_new_diagnostic_outer_seconds": incremental,
            "allocated_new_science_sidecar_seconds": science_sidecar_seconds / 8,
            "original_GN_conditional_inclusive_all_listed_seconds": previous["conditional_inclusive_all_listed_timed_components_seconds"],
            "conditional_original_GN_plus_new_diagnostic_and_listed_sidecars_seconds":
                previous["conditional_inclusive_all_listed_timed_components_seconds"] + incremental + science_sidecar_seconds / 8,
            "allocation_is_not_an_extra_run": True})
    collection = {"schema": "hepta.original-GN-direction-protection-collection.v1",
        "source_commit": result["source_commit"], "source_manifest_sha256": result["source_manifest_sha256"],
        "all_eight_points": points, "all_32_original_NPZ_same_buffer_identity_records": [item for item in result["audit"]["input_reads"] if item["kind"] == "npz"],
        "all_64_original_selected_array_identity_records": result["audit"]["decoded_arrays"],
        "max_abs_baseline_identity_error": max(value["identity_absolute_error"] for row in points for value in row["descriptive_components"]),
        "max_abs_saved_J_slope_minus_cached_gradient_dot": max(abs(row["raw_result"]["raw_J_directional_minus_cached_gradient_dot"]) for row in points),
        "execution": wrapper, "original_driver_cost_including_summary": returned["cost_including_summary"],
        "driver_wall_seconds": returned["wall_seconds_including_summary"], "driver_CPU_seconds": returned["CPU_seconds_including_summary"],
        "archive": archive, "science_sidecars": sidecars, "listed_science_sidecar_seconds": science_sidecar_seconds,
        "shared_diagnostic_outer_seconds": shared_outer, "new_science_sidecar_equal_fraction_per_point": [1, 8],
        "old_complete_GN_BCD_cost_reference": {"path": "GN_BCD_COLLECTION.json", "sha256": "b8b834338e8a9aeed528c448a3cfd366c3ef7d39c04760f267221a246954dbd6",
            "retained_BCD_endpoints": 8, "retained_BCD_branch_seconds": sum(item["branch_wall_seconds"] for item in prior["all_sixteen_endpoints"] if item["method"] == "BCD"),
            "cumulative_named_predictive_fits_unchanged": prior["cumulative_named_predictive_fits"],
            "cumulative_block_fits_unchanged": prior["cumulative_block_fits"], "curvature_QR_and_upstream_full_records_remain_referenced": True},
        "zero_new": {"fits": 0, "directions": 0, "candidates": 0, "model_forward": 0, "teacher": 0, "future": 0, "cohort": 0},
        "paid_work_is_not_zero_supervision": {"decoded_old_data_residual_positions": 16384, "decoded_other_old_residual_positions": 15424,
            "decoded_old_supervised_cache_positions_excluding_r": 2717816, "unique_original_scalar_target_positions": 2048,
            "original_two_dt_scalar_equations": 4096, "new_independent_science_N": 0},
        "interval_certificate": False, "strict_cause_identified": False, "old_UNRESOLVED_certificates_unchanged": True,
        "authority": "UNANCHORED", "adoption": "HOLD", "retention": "NOT_ASSESSED",
        "missing_or_unknown": ["original retired TRAIN execution/cost UNKNOWN", "old K3 step timings MISSING", "old clock 5 observed plus 1 UNKNOWN",
            "tool/network/transport and research intervals not completely timed", "source/migration/cloud observation recorded separately, not free compute"],
        "whole_project_cost_claim": False, "no_equal_compute_or_net_gain_claim": True, "metadata_reads": READS,
        "collector_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "collector_NPZ_opened": 0, "collector_new_arrays_or_fits_or_objectives": 0,
        "collection_seconds_before_encoding": time.perf_counter() - began, "collection_CPU_seconds_before_encoding": time.process_time() - cpu}
    raw = (json.dumps(collection, indent=2, allow_nan=False) + "\n").encode()
    output = BASE / "GN_PROTECTION_COLLECTION.json"
    with output.open("xb") as stream:
        stream.write(raw)
    receipt = {"path": output.name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
        "seconds_including_collection_write": time.perf_counter() - began, "CPU_seconds_including_collection_write": time.process_time() - cpu,
        "NPZ_opened": 0, "arrays_or_fits_or_new_directions": 0, "future_queries": 0}
    with (BASE / "GN_PROTECTION_COLLECTION_RECEIPT.json").open("x") as stream:
        json.dump(receipt, stream, indent=2)
        stream.write("\n")
    print(json.dumps(receipt))


if __name__ == "__main__":
    main()
