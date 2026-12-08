"""Read sealed JSON only; no NumPy, new fits, objective calls, or future reads."""
import hashlib
import json
import math
from pathlib import Path
import time


HERE = Path(__file__).parent
EVIDENCE = HERE / "gn_bcd_evidence_v1"
RUN = EVIDENCE / "functional_K20_GN_BCD_TRAIN_v1"
ARCHIVE = EVIDENCE / "functional_K20_GN_BCD_TRAIN_complete_v1"
ROSTER = [(s, f"{m}__{b}") for s in (930823, 930827)
    for m in (860201, 860203) for b in ("hcsn", "ordinary_linear")]


def main():
    began = time.perf_counter()
    reads = []

    def read(path):
        raw = path.read_bytes()
        reads.append({"path": str(path.relative_to(HERE)), "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest()})
        return json.loads(raw)

    index = read(ARCHIVE / "INDEX.json")
    assert reads[-1]["sha256"] == "2ffb149c17d2ab1dfc53e204968816056b4b0fb16c158e3504067b51c2f59803"
    pins = {p["name"]: p for p in index["members"]}

    def original(path):
        value = read(path)
        pin = pins[str(path.relative_to(EVIDENCE))]
        assert pin["size"] == reads[-1]["bytes"] and pin["sha256"] == reads[-1]["sha256"]
        return value

    result = original(RUN / "results/RESULTS.json")
    returned = original(RUN / "stdout")
    execution = original(RUN / "EXECUTION.json")
    source = original(RUN / "SOURCE.json")
    terminal = original(ARCHIVE / "provenance/NUMERICAL_TERMINAL.json")
    operations = read(HERE / "GN_OPERATION_RECEIPTS.json")
    recovery = read(EVIDENCE / "LOCAL_RECOVERY.json")
    assert [(r["seed"], r["model"]) for r in result["rows"]] == ROSTER
    assert all(set(r["methods"]) == {"GN", "BCD"} for r in result["rows"])
    assert source["commit"] == result["source_commit"] == returned["source_commit"]
    assert terminal["exit_code"] == 0 and terminal["output_complete"] and terminal["output_durable"]
    assert result["new_future_arrays_read"] == result["new_teacher_calls"] == result["new_encoder_or_kernel_steps"] == 0
    cost = returned["cost_including_summary_io"]
    assert cost["completed_solves"] == 56 and cost["journal_completed_checkpoints"] == 88
    assert cost["gn_trial_accepted"] == 8 and cost["gn_trial_armijo_rejections"] == cost["numeric_stops"] == 0
    p = result["provenance"]
    old = p["source_metadata"]
    curv, qr = old["CURVATURE_COLLECTION.json"], old["QR_BOUND_COLLECTION.json"]
    qr_result = read(HERE / "qr_bound_evidence_v1/functional_K20_QR_bound_components_v1/results/RESULTS.json")
    old_points = {(r["seed"], r["model"]): r for r in p["K20_results"]["rows"]}
    curv_points = {(r["seed"], r["model"]): r for r in p["curvature_results"]["rows"]}
    qr_points = {(r["seed"], r["model"]): r for r in qr_result["rows"]}

    def measured(path, key):
        value = read(HERE / path)
        return {"path": path, "seconds": value[key], "source_sha256": reads[-1]["sha256"]}

    new_sidecars = [measured(name, key) for name, key in (
        ("GN_DIRECTION_TRIAL_PREFLIGHT.json", "seconds"), ("GN_INPUTS_PREFLIGHT.json", "seconds"),
        ("GN_DRIVER_PREFLIGHT.json", "source_only_seconds"), ("GN_FINAL_PREFLIGHT.json", "seconds"),
        ("GN_FINAL_PREFLIGHT_v2.json", "seconds"), ("GN_ISOLATED_LAUNCH_PREFLIGHT.json", "seconds"))]
    new_sidecars += [{"path": "GN_OPERATION_RECEIPTS.json:archive.seconds_including_metadata_and_fsync",
        "seconds": operations["archive"]["seconds_including_metadata_and_fsync"]},
        {"path": "gn_bcd_evidence_v1/LOCAL_RECOVERY.json:seconds", "seconds": recovery["seconds"]}]
    curv_timed = [{"path": "CURVATURE_COLLECTION.json:execution.seconds", "seconds": curv["execution"]["seconds"]},
        {"path": "CURVATURE_COLLECTION.json:archive.seconds", "seconds": curv["archive"]["seconds"],
         "scope": "Archive prefix before COMPLETE and METADATA, not full archive job."}]
    qr_timed = [{"path": "QR_BOUND_COLLECTION.json:execution.seconds", "seconds": qr["execution"]["seconds"]},
        {"path": "QR_BOUND_COLLECTION.json:run.archive.seconds", "seconds": qr["run"]["archive"]["seconds"],
         "scope": "Archive prefix before COMPLETE and METADATA, not full archive job."},
        measured("QR_BOUND_PREFLIGHT_v1.json", "seconds"), measured("QR_BOUND_PREFLIGHT.json", "seconds"),
        {"path": "QR_BOUND_COLLECTION.json:local_recovery.seconds", "seconds": qr["local_recovery"]["seconds"]},
        {"path": "QR_BOUND_COLLECTION.json:collection_json_only_seconds", "seconds": qr["collection_json_only_seconds"]}]
    sidecar_seconds = sum(r["seconds"] for r in new_sidecars)
    curv_seconds = sum(r["seconds"] for r in curv_timed)
    qr_seconds = sum(r["seconds"] for r in qr_timed)
    branch_wall = sum(m["seconds_including_all_checkpoints"] for r in result["rows"] for m in r["methods"].values())
    branch_cpu = sum(m["process_seconds_including_all_checkpoints"] for r in result["rows"] for m in r["methods"].values())
    cache_wall = p["GN_only_cache_read_seconds"]
    cache_cpu = p["GN_only_cache_read_process_seconds"]
    shared_inner = returned["seconds_including_summary_io"] - branch_wall - cache_wall
    shared_cpu = returned["process_seconds_including_summary_io"] - branch_cpu - cache_cpu
    outer_extra = execution["wrapper_seconds_before_receipt"] - returned["seconds_including_summary_io"]
    assert min(shared_inner, shared_cpu, outer_extra) >= 0
    endpoints = []
    for row in result["rows"]:
        key = row["seed"], row["model"]
        k20 = old_points[key]
        for method, m in row["methods"].items():
            gn = method == "GN"
            initial, final = m["initial"], m["final"]
            gradient = m["final_gradient"]["diagnostic"]
            gradient_old = k20["final_gradient"]["horizontal_basis_gradient"]["frobenius"]
            event_rows = []
            for event in m["events"]:
                selected = event["selected_objective"] if gn else event["accepted_objective"]
                event_rows.append({"cycle": event.get("cycle"), "block": event.get("block", "GN_A_refit"),
                    "alpha": event.get("alpha"), "accepted": event["accepted"], "status": event["status"],
                    "before_J": event["before_J"], "after": selected,
                    "relative_J_drop": 1 - selected["J"] / event["before_J"],
                    "solver": event["solver"], "qr": event.get("qr"),
                    "checkpoint": event["checkpoint"], "armijo_rhs": event.get("armijo_rhs"),
                    "warm_objective": event.get("warm_objective"),
                    "cost_including_seal": event["cost_delta_including_seal"]})
            increment = m["seconds_including_all_checkpoints"] + shared_inner / 16 + (cache_wall / 8 if gn else 0)
            outer_increment = increment + outer_extra / 16
            conditional_core = outer_increment + curv["execution"]["seconds"] / 8 * gn + qr["execution"]["seconds"] / 16
            conditional_observed = outer_increment + curv_seconds / 8 * gn + qr_seconds / 16 + sidecar_seconds / 16
            endpoints.append({"seed": row["seed"], "model": row["model"], "method": method,
                "status": m["status"], "initial": initial, "final": final,
                "J_drop": initial["J"] - final["J"], "J_drop_fraction": 1 - m["K20_J_ratio"],
                "K20_J_ratio": m["K20_J_ratio"], "K20_risk_family_ratio": m["K20_risk_family_ratio"],
                "K20_term_ratio": {n: final[n] / initial[n] for n in ("data", "mesh", "ridge")},
                "reference_comparisons": m["reference_comparisons"], "events": event_rows,
                "direction": m.get("direction"), "final_gradient": gradient,
                "horizontal_gradient_ratio_K20": gradient["horizontal_basis_gradient"]["frobenius"] / gradient_old,
                "new_gradient_cost": m["gradient_cost"], "raw_cost": m["cost_including_all_checkpoints"],
                "branch_wall_seconds": m["seconds_including_all_checkpoints"],
                "branch_CPU_seconds": m["process_seconds_including_all_checkpoints"],
                "allocated_incremental_inner_wall_seconds": increment,
                "allocated_incremental_inner_CPU_seconds": m["process_seconds_including_all_checkpoints"] + shared_cpu / 16 + (cache_cpu / 8 if gn else 0),
                "allocated_incremental_outer_covered_wall_seconds": outer_increment,
                "conditional_inclusive_numerical_outer_covered_seconds": conditional_core,
                "conditional_inclusive_all_listed_timed_components_seconds": conditional_observed,
                "historical_per_point_curvature_seconds": curv_points[key]["seconds_including_checkpoint"],
                "historical_per_point_curvature_cost": curv_points[key]["cost_including_checkpoint"],
                "historical_per_point_QR_seconds": qr_points[key]["seconds_including_checkpoint"],
                "historical_per_point_QR_cost": qr_points[key]["cost_including_checkpoint"],
                "new_per_point_initial_seconds": row["initial_checkpoint"]["seconds_including_checkpoint"],
                "new_per_point_initial_cost": row["common_initial_cost"],
                "new_per_point_GN_cache_read_cost": p["GN_only_cache_read_breakdown"]["per_point_cache_read"][f"{key[0]}__{key[1]}"],
                "final_checkpoint": m["final_checkpoint"]})
    assert math.isclose(sum(v["allocated_incremental_inner_wall_seconds"] for v in endpoints), returned["seconds_including_summary_io"], abs_tol=1e-14)
    assert math.isclose(sum(v["allocated_incremental_outer_covered_wall_seconds"] for v in endpoints), execution["wrapper_seconds_before_receipt"], abs_tol=1e-14)
    groups = {}
    for backend in ("hcsn", "ordinary_linear"):
        for method in ("GN", "BCD"):
            rows = [r for r in endpoints if r["model"].endswith("__" + backend) and r["method"] == method]
            groups[f"{backend}/{method}"] = {"points": len(rows),
                "both_TRAIN_families_below_original_CV": sum(all(x < 1 for x in r["reference_comparisons"]["old_cv"]["risk_per_family_ratio"]) for r in rows),
                "both_TRAIN_families_below_K20": sum(all(x < 1 for x in r["K20_risk_family_ratio"]) for r in rows),
                "any_TRAIN_family_increased_vs_K20": sum(any(x > 1 for x in r["K20_risk_family_ratio"]) for r in rows),
                "branch_wall_seconds": sum(r["branch_wall_seconds"] for r in rows),
                "branch_CPU_seconds": sum(r["branch_CPU_seconds"] for r in rows),
                "sum_J_drop": sum(r["J_drop"] for r in rows),
                "incremental_outer_seconds": sum(r["allocated_incremental_outer_covered_wall_seconds"] for r in rows),
                "conditional_all_listed_seconds": sum(r["conditional_inclusive_all_listed_timed_components_seconds"] for r in rows)}
    collection = {"schema": "hepta.GN-BCD-complete-JSON-only-collection.v1",
        "numeric_source_commit": source["commit"], "source_manifest_sha256": source["source_manifest_sha256"],
        "metadata_recovery_commit": "1c0f782", "source": source, "execution": execution, "terminal": terminal,
        "archive": operations["archive"], "local_recovery": recovery,
        "all_sixteen_endpoints": endpoints, "group_summaries_TRAIN_only": groups,
        "new_physical_cost_including_summary": cost, "new_physical_gradient_cost": returned["gradient_cost"],
        "driver_inner_wall_seconds": returned["seconds_including_summary_io"],
        "driver_inner_CPU_seconds": returned["process_seconds_including_summary_io"],
        "maxrss_kib": returned["maxrss_kib"], "GN_only_cache_read_cost": p["GN_only_cache_read_cost"],
        "GN_only_cache_read_wall_seconds": cache_wall,
        "allocation": {"shared_inner_seconds": shared_inner, "outer_extra_covered_seconds": outer_extra,
            "curvature_numerical_outer_seconds": curv["execution"]["seconds"], "curvature_listed_timed_seconds": curv_seconds,
            "QR_numerical_outer_seconds": qr["execution"]["seconds"], "QR_listed_timed_seconds": qr_seconds,
            "new_common_sidecar_seconds": sidecar_seconds, "new_common_sidecars": new_sidecars,
            "curvature_timed_components_GN_only": curv_timed, "QR_timed_components_shared": qr_timed,
            "GN_cache_fraction_per_GN_point": [1, 8], "shared_fraction_per_method_point": [1, 16],
            "allocations_are_not_additional_physical_runs": True, "old_inner_timers_not_added_to_outer_timers": True,
            "unmeasured": ["curvature source-only preflight and local recovery not recorded",
                "curvature/QR COMPLETE and METADATA archive tails not timed", "all tool/network/transport intervals",
                "all human/mathematical research and unrelated engineering work", "historical UNKNOWN execution cost"]},
        "cumulative_named_predictive_fits": {"before_K20": 464, "K20_new": 272, "GN_BCD_new": 56, "observed_named_total": 792},
        "cumulative_block_fits": {"K3": 56, "K20_continuation": 272, "GN": 8, "BCD": 48, "total": 384},
        "cumulative_block_rank_SVD_and_QR_each": 192,
        "historical_curvature_cost": curv["cost_including_summary_io"],
        "historical_QR_bound_cost": qr["cost_including_summary_io"],
        "upstream_named_ledger": old["UPSTREAM_COST_LEDGER.json"],
        "new_numeric_array_decodes_or_fits_or_objectives_by_collector": 0,
        "future_teacher_encoder_cohort": [0, 0, 0, 0], "authority": "UNANCHORED", "adoption": "HOLD",
        "retention": "NOT_ASSESSED", "original_UNKNOWN_execution_and_cost": "UNKNOWN", "old_K3_times": "MISSING",
        "old_clock": {"observed": 5, "unknown": 1}, "no_global_optimality_or_interval_or_future_certificate": True,
        "collector_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "metadata_reads": reads, "collection_seconds_before_encoding": time.perf_counter() - began}
    raw = (json.dumps(collection, indent=2, allow_nan=False) + "\n").encode()
    output = HERE / "GN_BCD_COLLECTION.json"
    with output.open("xb") as out:
        out.write(raw)
    receipt = {"schema": "hepta.GN-BCD-JSON-collection-cost.v1", "output_bytes": len(raw),
        "output_sha256": hashlib.sha256(raw).hexdigest(), "seconds_including_encoding_and_write": time.perf_counter() - began,
        "new_numeric_steps": 0, "metadata_bytes_read": sum(r["bytes"] for r in reads), "metadata_files_read": len(reads)}
    with (HERE / "GN_BCD_COLLECTION_RECEIPT.json").open("x") as out:
        json.dump(receipt, out, indent=2); out.write("\n")
    print(json.dumps({"receipt": receipt, "groups": groups, "allocation": {k: v for k, v in collection["allocation"].items() if k.endswith("seconds")}}))


if __name__ == "__main__":
    main()
