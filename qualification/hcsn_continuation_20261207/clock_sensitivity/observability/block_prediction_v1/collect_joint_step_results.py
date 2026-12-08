"""Collect already persisted scalar results; never import NumPy or open NPZ."""
import hashlib
import json
import pathlib
import time

ROOT = pathlib.Path(__file__).resolve().parent
EVIDENCE = "joint_step_evidence_v1/functional_K20_GN_joint_finite_steps_v1/results/RESULTS.json"
METRICS = ("J", "data", "ridge", "weighted_mesh", "view0_L", "view0_N", "view1_L", "view1_N")
PROTECTED = METRICS[3:]
ALPHAS = [.5, .25, .125, .0625, .03125]
reads = []


def read(name):
    raw = (ROOT / name).read_bytes()
    reads.append({"path": name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
    return json.loads(raw)


def values(obj):
    risks = obj["risk_per_view_family"]
    return {"J": obj["J"], "data": obj["data"], "ridge": obj["ridge"],
            "weighted_mesh": obj["mesh"], "view0_L": risks[0][0], "view0_N": risks[0][1],
            "view1_L": risks[1][0], "view1_N": risks[1][1]}


def difference(new, old):
    return {k: new[k] - old[k] for k in METRICS}


def relative(new, old):
    return {k: (new[k] / old[k] - 1) * 100 if old[k] else None for k in METRICS}


def collect():
    started, cpu = time.monotonic(), time.process_time()
    result = read(EVIDENCE)
    returned = read("joint_step_operation_v1/NUMERICAL_RETURN.json")
    wrapper = read("joint_step_operation_v1/WRAPPER.json")
    archive = read("joint_step_operation_v1/ARCHIVE_STDOUT.json")
    recovery = read("joint_step_evidence_v1/LOCAL_RECOVERY.json")
    old = read("GN_PROTECTION_COLLECTION.json")
    old_gn = read("GN_BCD_COLLECTION.json")
    old_rows = {r["point"]: r for r in old["all_eight_points"]}
    expected = [f"{s}__{m}__{b}" for s in (930823, 930827) for m in (860201, 860203)
                for b in ("hcsn", "ordinary_linear")]
    assert [r["point"] for r in result["rows"]] == expected
    assert result["known_named_fits_including_this_run"] == 832
    assert result["known_block_fits_including_this_run"] == 424
    assert archive["journal_verification"]["checkpoints"] == 56
    assert archive["journal_verification"]["complete_primary_arrays"] == 3568
    assert recovery["local_NPZ_downloaded"] == 0
    rows, trial_rows = [], []
    for raw in result["rows"]:
        initial, reconstructed = values(raw["original_initial"]), values(raw["initial"]["initial"])
        assert initial == reconstructed
        assert all(v == 0 for v in raw["initial"]["identity_linf_checks"].values())
        assert [t["alpha"] for t in raw["trials"]] == ALPHAS
        trials = []
        for t in raw["trials"]:
            jt = t["original_J_trial"]
            candidate = values(jt["proposal"])
            upper = t["conservative_protected_upper"]
            assert upper == {k: min(initial[k], reconstructed[k]) for k in PROTECTED}
            checks = {"original_J_gate": jt["accepted"],
                      "J_strictly_below_historical": candidate["J"] < initial["J"],
                      "J_strictly_below_reconstructed": candidate["J"] < reconstructed["J"],
                      "conservative_Armijo": candidate["J"] <= t["conservative_Armijo_rhs"]}
            checks.update({k: candidate[k] <= upper[k] for k in PROTECTED})
            assert checks == t["checks"]
            assert all(checks.values()) == t["joint_accepted"]
            assert all(candidate[k] - initial[k] == t["delta_from_historical"][k] for k in PROTECTED)
            assert candidate["J"] - initial["J"] == t["J_delta_from_historical"]
            assert jt["solver"]["rank"] == 26 and jt["solver"]["numerically_full_rank"]
            entry = {"point": raw["point"], "alpha": t["alpha"], "status": t["status"],
                     "joint_accepted": t["joint_accepted"], "candidate": candidate,
                     "historical_baseline": initial, "protected_upper": upper,
                     "delta_from_historical": difference(candidate, initial),
                     "relative_percent_from_historical": relative(candidate, initial),
                     "margins_candidate_minus_upper": {k: candidate[k] - upper[k] for k in PROTECTED},
                     "Armijo_margin_candidate_minus_rhs": candidate["J"] - t["conservative_Armijo_rhs"],
                     "checks": checks, "rejection_items": [k for k, v in checks.items() if not v],
                     "solver_original": jt["solver"], "qr_original": jt["qr"],
                     "checkpoint": t["checkpoint"], "cost_including_checkpoint": t["cost_including_checkpoint"],
                     "trial_wall_seconds_before_checkpoint": t["wall_seconds_including_capture"],
                     "trial_CPU_seconds_before_checkpoint": t["CPU_seconds"]}
            trials.append(entry)
            trial_rows.append(entry)
        passing = [t for t in trials if t["joint_accepted"]]
        selected = max(passing, key=lambda t: t["alpha"]) if passing else None
        assert raw["selected_alpha"] == (selected["alpha"] if selected else None)
        final = values(raw["final"]["final"])
        assert final == (selected["candidate"] if selected else reconstructed)
        rows.append({"point": raw["point"], "seed": raw["seed"], "model": raw["model"],
                     "backend": raw["point"].split("__", 2)[2], "status": raw["status"],
                     "selected_alpha": raw["selected_alpha"], "baseline": initial, "selected_or_held": final,
                     "delta": difference(final, initial), "relative_percent": relative(final, initial),
                     "baseline_risk_per_family": raw["original_initial"]["risk_per_family"],
                     "selected_risk_per_family": raw["final"]["final"]["risk_per_family"],
                     "passing_trials": len(passing), "rejected_trials": len(trials) - len(passing),
                     "rejection_pattern": sorted({k for t in trials for k in t["rejection_items"]}),
                     "original_alpha_one_historical_only": raw["historical_alpha_one_not_a_new_candidate"],
                     "cost": raw["cost_including_all_checkpoints"],
                     "branch_wall_seconds": raw["wall_seconds_including_all_checkpoints"],
                     "branch_CPU_seconds": raw["CPU_seconds_including_all_checkpoints"],
                     "prior_conditional_all_listed_wall_seconds": old_rows[raw["point"]][
                         "conditional_original_GN_plus_new_diagnostic_and_listed_sidecars_seconds"],
                     "initial_checkpoint": raw["initial"]["checkpoint"],
                     "final_checkpoint": raw["final"]["checkpoint"]})
    assert len(trial_rows) == 40 and sum(t["joint_accepted"] for t in trial_rows) == 15
    cost = returned["cost_including_summary_io"]
    for name, count in {"attempted_A": 40, "completed_solves": 40, "attempted_rank_svd": 40,
                        "attempted_qr": 40, "objective_evaluations": 88, "selected_points": 3,
                        "joint_trial_rejected": 25, "joint_point_numeric_stops": 0}.items():
        assert cost[name] == count
    sidecars = []
    for name, wall, cpu_field in [
        ("JOINT_STEP_INPUTS_PREPARATION.json", "wall_seconds", "CPU_seconds"),
        ("JOINT_STEP_READER_PREFLIGHT.json", "wall_seconds", None),
        ("JOINT_STEP_DRIVER_PREFLIGHT.json", "wall_seconds", None),
        ("JOINT_STEP_SOURCE_PACKET.json", "wall_seconds", "CPU_seconds"),
        ("JOINT_STEP_TIMING_PREFLIGHT_V2.json", "wall_seconds", None),
        ("JOINT_STEP_SOURCE_PACKET_V2.json", "wall_seconds", "CPU_seconds"),
        ("JOINT_STEP_ARCHIVE_PREFLIGHT.json", "wall_seconds", None),
        ("joint_step_operation_v1/LOCAL_PRESERVATION.json", "seconds", None),
        ("joint_step_evidence_v1/LOCAL_RECOVERY.json", "wall_seconds", "CPU_seconds")]:
        d = read(name)
        sidecars.append({"path": name, "sha256": reads[-1]["sha256"], "wall_seconds": d[wall],
                         "CPU_seconds": d[cpu_field] if cpu_field else "MISSING"})
    sidecar_wall = sum(s["wall_seconds"] for s in sidecars)
    shared_wall = wrapper["wrapper_seconds_before_receipt"] - sum(r["branch_wall_seconds"] for r in rows)
    shared_cpu = returned["CPU_seconds_including_summary_io"] - sum(r["branch_CPU_seconds"] for r in rows)
    assert shared_wall > 0 and shared_cpu > 0
    for r in rows:
        r["allocated_new_wrapper_wall_seconds"] = r["branch_wall_seconds"] + shared_wall / 8
        r["allocated_new_driver_CPU_seconds"] = r["branch_CPU_seconds"] + shared_cpu / 8
        r["conditional_inclusive_all_listed_wall_seconds"] = (r["prior_conditional_all_listed_wall_seconds"]
            + r["allocated_new_wrapper_wall_seconds"]
            + (archive["wall_seconds_including_metadata_and_fsync"] + sidecar_wall) / 8)
    comparisons = []
    for h, o in zip(rows[::2], rows[1::2]):
        comparisons.append({"seed": h["seed"], "model_seed": h["model"].split("__")[0],
                            "H_baseline": h["baseline"], "H_selected_or_held": h["selected_or_held"],
                            "ordinary_baseline_and_held": o["baseline"],
                            "H_over_ordinary_by_metric": {k: h["selected_or_held"][k] / o["baseline"][k] for k in METRICS},
                            "H_over_ordinary_by_family": [a / b for a, b in zip(
                                h["selected_risk_per_family"], o["baseline_risk_per_family"])]})
    backend = {}
    for b in ("hcsn", "ordinary_linear"):
        group = [r for r in rows if r["backend"] == b]
        backend[b] = {"points": 4, "A_fits": 20, "passing_trials": sum(r["passing_trials"] for r in group),
                      "selected_points": sum(r["selected_alpha"] is not None for r in group),
                      "branch_wall_seconds": sum(r["branch_wall_seconds"] for r in group),
                      "branch_CPU_seconds": sum(r["branch_CPU_seconds"] for r in group),
                      "allocated_wrapper_wall_seconds": sum(r["allocated_new_wrapper_wall_seconds"] for r in group),
                      "allocated_driver_CPU_seconds": sum(r["allocated_new_driver_CPU_seconds"] for r in group),
                      "prior_conditional_all_listed_wall_seconds": sum(r["prior_conditional_all_listed_wall_seconds"] for r in group),
                      "conditional_inclusive_all_listed_wall_seconds": sum(r["conditional_inclusive_all_listed_wall_seconds"] for r in group)}
    return {"schema": "hepta.original-gn-joint-step-scalar-collection.v1", "source_commit": result["source_commit"],
            "source_manifest_sha256": result["source_manifest_sha256"], "all_eight_points": rows,
            "all_forty_trials": trial_rows, "paired_absolute_quality": comparisons, "backend_cost": backend,
            "raw_input_audit": result["input_audit"], "raw_cost": cost, "execution": wrapper,
            "driver_wall_seconds": returned["wall_seconds_including_summary_io"],
            "driver_CPU_seconds": returned["CPU_seconds_including_summary_io"], "maxrss_kib": returned["maxrss_kib"],
            "archive": archive, "local_recovery": recovery, "listed_sidecars": sidecars,
            "listed_sidecar_wall_seconds": sidecar_wall,
            "allocation": "Observed point costs; equally allocate shared wrapper remainder and archive/listed sidecars among all 8. Conditional accounting, not separate runs or equal compute.",
            "cumulative_named_predictive_fits": {"before": 792, "new_including_rejected": 40, "after": 832},
            "cumulative_block_fits": {"before": 384, "new_including_rejected": 40, "after": 424},
            "old_GN_BCD_cost_reference": {"path": "GN_BCD_COLLECTION.json", "all_16_retained": True,
                "GN_only_cache_cost_remains_inclusive": True, "BCD_branch_seconds": old["old_complete_GN_BCD_cost_reference"]["retained_BCD_branch_seconds"],
                "historical_curvature": old_gn["historical_curvature_cost"], "historical_QR": old_gn["historical_QR_bound_cost"]},
            "zero_new": ["future", "teacher", "encoder_or_kernel", "scientific_cohort", "direction", "gradient_or_curvature"],
            "authority": "UNANCHORED", "adoption": "HOLD", "retention": "NOT_ASSESSED",
            "original_UNKNOWN_execution_effect_and_cost": result["original_unknown_execution_effect_and_cost"],
            "old_K3_step_timings": result["old_K3_step_timings"],
            "old_clock": {"observed": result["old_clock_observed"], "unknown": result["old_clock_unknown"]},
            "whole_project_or_equal_compute_or_system_gain_claim": False, "interval_certificate": False,
            "collector_NPZ_opened": 0, "collector_fits": 0, "collector_new_objectives": 0,
            "metadata_reads": reads, "collector_source_sha256": hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),
            "collection_wall_seconds_before_encoding": time.monotonic() - started,
            "collection_CPU_seconds_before_encoding": time.process_time() - cpu}


if __name__ == "__main__":
    output = ROOT / "JOINT_STEP_COLLECTION.json"
    collected = collect()
    with output.open("x") as handle:
        json.dump(collected, handle, indent=2, ensure_ascii=False, allow_nan=False)
        handle.write("\n")
    raw = output.read_bytes()
    print(json.dumps({"path": str(output), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}))
