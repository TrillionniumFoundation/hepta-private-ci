"""Read-only audit of sealed calibration measurements. No model, arrays, or oracle."""
import argparse
import ast
import hashlib
import json
import math
import pathlib
import time
import traceback

PINS = {
    "original": "b903770e3d9222eb1700563d1f2c2380af3c85a6741f57f65997953ee6cf7ad8",
    "original_audit": "c581e783745f207d29c3d5dc966894c16d65acb7eec6f614a04614726e8e6007",
    "original_freeze": "ce7543fa51df8ec93caa5b76aaedd9d88370eae8eec3d71e5aed8e1b7aad1c91",
    "confirmation_freeze": "42bef774bfcdc8e0f7fb01e65ed63ef4912507fb10139dd15e5ed385973a5467",
    "training": "72fd3223a840b26ee5c46737a07a1a0b5f37ec712214cd2f2451eabed9eca774",
    "newton_freeze": "36cd0fee8c9191e7e7335d54159bc8c7744a8de7c009c8db525fbfc1e2388cba",
    "training_audit": "d76227f97755da4fce98d9a3765b5f61f91da284a65066360522977157ffccc3",
    "qualification": "2a437f88bf17527f9c88762c9966121495d6157c211bf22721a431df760d5b21",
    "input": "793add3cdab303f79082c033ebb512a5d89e3cd78492c9f42db59b79f14e8e74",
    "fit_source": "4383e085391587ce082fd6836aff9de31e9b168303286d9bcf6734e638c90b32",
}
GRID = [(r, b) for r in (1e-6, 1e-3, .1) for b in (1, 16, 256)]


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load(path, expected, observed):
    path = pathlib.Path(path).resolve()
    actual = sha(path)
    if actual != expected:
        raise ValueError("SHA mismatch: " + str(path))
    observed[str(path)] = actual
    return json.loads(path.read_text())


def need(condition, reason):
    if not condition:
        raise ValueError(reason)


def cross_recompute(d_index, n_index):
    rows = []
    for rho, beta in GRID:
        for mode in ("ideal", "installed"):
            row = {"rho": rho, "beta": beta, "mode": mode, "available": False,
                   "cross_bounds_pass": False, "not_interval_certificate": True}
            d, n = (index[(rho, beta)].get(mode + "_diagnostics") for index in (d_index, n_index))
            if d and n:
                values = (d["JD"], n["JD"], d["JB"], n["JB"],
                          d["D_suboptimality_bound"], n["B_suboptimality_bound"])
                if all(type(x) in (int, float) and math.isfinite(x) for x in values):
                    jd_d, jd_n, jb_d, jb_n, bd, bn = values
                    tau = 1e-10 * max(1., abs(jd_d), abs(jd_n), abs(jb_d), abs(jb_n))
                    rd, rn = jd_d - jd_n - bd, jb_n - jb_d - bn
                    row.update({"available": True, "JD_D": jd_d, "JD_N": jd_n, "JB_D": jb_d,
                                "JB_N": jb_n, "D_bound": bd, "N_bound": bn,
                                "D_cross_bound_residual": rd, "N_cross_bound_residual": rn,
                                "floating_comparison_tolerance": tau,
                                "cross_bounds_pass": bd >= 0 and bn >= 0 and rd <= tau and rn <= tau})
            rows.append(row)
    return rows


def audit(args):
    tick = time.perf_counter()
    observed = {}
    report = {"schema": "pft.newton-confirmation.calibration-selection-independent-audit.v1",
              "passed": False, "newton_selection_sha256": args.selection_sha256,
              "calibration_directory": str(pathlib.Path(args.calibration_dir).resolve()),
              "remote_calibration_directory": args.remote_calibration_dir,
              "model_executed": False, "additional_oracle_evaluations": 0,
              "candidate_npz_arrays_loaded": False, "final_test_loaded": False,
              "audit_scope": "Recompute choices, scalar cross-bounds and ledger from hash-pinned existing records; no inference or new numerical objective evaluation."}
    try:
        base = pathlib.Path(args.evidence_root)
        root = pathlib.Path(args.calibration_dir)
        original = load(base / "pft-original-fit-recovery/original_fit/SELECTION_FROZEN.json", PINS["original"], observed)
        training = load(base / "pft-newton-target/NEWTON_TRAINING_FROZEN.json", PINS["training"], observed)
        training_audit = load(base / "pft-newton-target/NEWTON_TRAINING_INDEPENDENT_AUDIT.json", PINS["training_audit"], observed)
        qualification = load(base / "pft-newton-target/QUALIFICATION.json", PINS["qualification"], observed)
        freeze = load(base / "pft-confirmation-workspace/NEWTON_CONFIRMATION_SOURCE_FREEZE.json", PINS["confirmation_freeze"], observed)
        selection = load(root / "NEWTON_SELECTION_FROZEN.json", args.selection_sha256, observed)
        fit_source = base / "pft-v5-sources/natural_fit.py"
        need(sha(fit_source) == PINS["fit_source"], "original eligibility source changed")
        observed[str(fit_source.resolve())] = PINS["fit_source"]
        tree = ast.parse(fit_source.read_text())
        function = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "eligible")
        namespace = {}
        exec(compile(ast.Module(body=[function], type_ignores=[]), str(fit_source), "exec"), namespace)
        eligible = namespace["eligible"]
        exact = {"profile": freeze["profile"], "phase": "actual-head-calibration-only",
                 "confirmation_source_manifest_sha256": PINS["confirmation_freeze"],
                 "original_selection_sha256": PINS["original"], "original_selection_audit_sha256": PINS["original_audit"],
                 "original_source_freeze_sha256": PINS["original_freeze"],
                 "newton_source_freeze_sha256": PINS["newton_freeze"],
                 "newton_training_sha256": PINS["training"], "newton_qualification_sha256": PINS["qualification"],
                 "newton_training_independent_audit_sha256": PINS["training_audit"],
                 "input_manifest_sha256": PINS["input"], "new_full_backbone_scientific_forward_calls": 0,
                 "new_scientific_backbone_input_token_visits": 0,
                 "final_test_loaded_in_this_calibration_process": False,
                 "original_final_results_read_in_this_calibration_process": False,
                 "installed_gradient_used_as_new_eligibility_gate": False,
                 "training_observations_sha256": original["training_observations_sha256"],
                 "calibration_observations_sha256": original["calibration_observations_sha256"],
                 "predeclared_parent_repeat_absolute_tolerance": 1e-6,
                 "declared_additional_final_token_maximum": 274560,
                 "declared_cumulative_scientific_token_maximum": 1200512}
        need(all(selection.get(k) == v for k, v in exact.items()), "calibration lineage or stage differs")
        for key in ("original_sources", "parent_calibration", "classes"):
            original_key = "sources" if key == "original_sources" else key
            need(selection[key] == original[original_key], "original data/metadata changed: " + key)
        need(selection["independent_training_audit_preserved"] == training_audit, "training audit was rewritten")
        need(selection["newton_target_qualification_preserved"] == qualification, "target qualification was rewritten")
        n_index = {(r["rho"], r["beta"]): r for r in selection["records"]}
        d_index = {(r["rho"], r["beta"]): r for r in original["records"] if r["method"] == "D"}
        need(len(selection["records"]) == 9 and set(n_index) == set(GRID), "new grid is incomplete/duplicated")
        need(len(d_index) == 9 and set(d_index) == set(GRID), "original D grid differs")
        prior = {r["id"]: r for r in training["records"]}
        audits = {r["id"]: r for r in training_audit["candidate_checks"]}
        need([r["id"] for r in selection["records"]] == [r["id"] for r in training["records"]], "training order changed")
        artifact_hashes = {}
        if args.artifact_manifest:
            manifest = load(args.artifact_manifest, args.artifact_manifest_sha256, observed)
            artifact_hashes = {r["path"]: r["sha256"] for r in manifest["artifacts"]}
        candidate_checks = []
        for record in selection["records"]:
            key = record["id"]
            need(key == "N_rho" + format(record["rho"], ".0e") + "_beta" + str(record["beta"]), "candidate ID mismatch")
            need(record["method"] == "N", "candidate method differs")
            raw = load(root / (key + ".json"), record["report_sha256"], observed)
            need(raw == {k: v for k, v in record.items() if k != "report_sha256"}, "candidate original JSON mismatch")
            need(record["training_record_preserved"] == prior[key], "training original rewritten")
            need(record["training_report_sha256"] == prior[key]["report_sha256"], "training report pin differs")
            need(record["training_converged_preserved"] == prior[key]["converged"], "training convergence rewritten")
            need(record.get("ideal_diagnostics") == prior[key].get("ideal_diagnostics"), "ideal diagnosis rewritten")
            failed = "failure" in record
            expected_fit = prior[key]["converged"] and not failed
            need(record["fit"]["converged"] == expected_fit, "confirmation fit flag differs")
            expected_eligible = eligible(record, selection["parent_calibration"]) if not failed else False
            need(record["eligible"] == expected_eligible, "eligibility differs from frozen original code")
            attempted = record["installed_objective_postcheck_attempts"]
            need(type(attempted) is int and attempted in (0, 1), "installed CE attempt count differs")
            additional = audits[key]["additional_independent_audit_evaluations"]
            need(prior[key]["all_actual_oracle_calls_so_far"]
                 == prior[key]["fit"]["core_oracle_calls"] + prior[key]["original_objective_postchecks_consumed"],
                 "sealed training core/external postcheck ledger differs")
            consumed = prior[key]["all_actual_oracle_calls_so_far"] + additional + attempted
            need(record["additional_independent_audit_evaluations"] == additional == 1, "independent audit cost missing")
            need(record["remaining_reserved_installed_objective_postchecks"] == 1 - attempted, "reserved CE ledger differs")
            need(record["all_actual_oracle_calls_after_calibration"] == consumed <= 10000, "actual oracle budget differs")
            need(record["oracle_count_available"] is True and record["within_original_candidate_oracle_budget"] is True,
                 "known oracle budget reported inconsistently")
            artifact_verified = False
            artifact_path, artifact_sha = None, None
            if "artifact" in record:
                artifact = record["artifact"]
                need(pathlib.Path(artifact["file"]).name == artifact["file"], "artifact basename invalid")
                artifact_path = str(pathlib.Path(args.remote_calibration_dir) / artifact["file"])
                artifact_sha = artifact["sha256"]
                local = root / artifact["file"]
                if local.is_file():
                    need(sha(local) == artifact_sha, "candidate NPZ bytes differ")
                    observed[str(local.resolve())] = artifact_sha
                    artifact_verified = True
                elif artifact_path in artifact_hashes:
                    need(artifact_hashes[artifact_path] == artifact_sha, "remote candidate NPZ hash differs")
                    artifact_verified = True
            elif not failed:
                raise ValueError("completed candidate lacks its installed artifact")
            if "installation" in record:
                install = record["installation"]
                need(install["restored_parent_head_sha256"] == install["parent_head_sha256"]
                     == original["model"]["parent_head_sha256"], "parent installation/restoration hash differs")
                need(install["immutable_parameters_sha256"] == original["model"]["immutable_parameters_sha256"],
                     "immutable parameter identity differs")
                peer = d_index[(record["rho"], record["beta"])]["installation"]
                need(install["immutable_head_complement_sha256"] == peer["immutable_head_complement_sha256"],
                     "non-writable row identity differs")
            for role, rows in (("adaptation", 512), ("protection", 128)):
                if role in record.get("calibration", {}):
                    metric = record["calibration"][role]
                    need(metric["rows"] == rows and metric["full_vocabulary_size"] == 50304, "calibration row/vocabulary count differs")
            if "installed_diagnostics" in record:
                need(record["installed_gradient_is_diagnostic_only"] is True, "installed gradient became a new gate")
            candidate_checks.append({"id": key, "report_sha256": record["report_sha256"],
                "training_converged": prior[key]["converged"], "confirmation_failed": failed,
                "eligible_recomputed": expected_eligible, "training_oracle_calls": prior[key]["all_actual_oracle_calls_so_far"],
                "independent_audit_calls": additional, "installed_postcheck_attempts": attempted,
                "all_consumed_oracle_calls": consumed, "artifact_path": artifact_path, "artifact_sha256": artifact_sha,
                "artifact_bytes_or_pinned_remote_hash_checked": artifact_verified})
        candidates = [r for r in selection["records"] if r["eligible"]]
        candidates.sort(key=lambda r: (r["calibration"]["adaptation"]["nll"],
                                       r["installation"]["installed_delta_frobenius"], -r["rho"], -r["beta"]))
        chosen = candidates[0]["id"] if candidates else "parent"
        need(selection["chosen"] == {"N": chosen}, "frozen choice differs from original tie-break")
        cross = cross_recompute(d_index, n_index)
        need(selection["cross_bounds_D_vs_N"] == cross, "eighteen recorded cross-bounds differ")
        need(len(cross) == 18 and selection["all_eighteen_D_N_cross_bounds_pass"]
             == all(row["cross_bounds_pass"] for row in cross), "cross-bound summary differs")
        need(selection["all_nine_N_training_converged"] == all(r["converged"] for r in training["records"]),
             "training stop summary differs")
        need(selection["all_nine_N_confirmation_records_converged"] == all(r["fit"]["converged"] for r in selection["records"]),
             "confirmation outcome summary differs")
        for key, old_key in (("all_nine_D_converged", "all_nine_D_converged"),
                             ("all_nine_original_B_converged_preserved", "all_nine_B_converged"),
                             ("original_chosen_preserved", "chosen"),
                             ("original_method_search_seconds_preserved", "method_search_seconds"),
                             ("original_feature_acquisition_seconds_preserved", "common_feature_seconds"),
                             ("original_statistics_seconds_preserved", "common_statistics_seconds")):
            need(selection[key] == original[old_key], "original result/cost was changed: " + key)
        need(selection["original_failed_B_search_seconds_preserved"] == original["method_search_seconds"]["B"],
             "original failed B search cost missing")
        need(selection["newton_training_costs_preserved"] == {k: training[k] for k in
            ("shared_reconstruction_and_parent_oracle_seconds", "supplement_training_candidate_seconds",
             "total_training_supplement_seconds", "cost_scope")}, "Newton training costs differ")
        need(selection["newton_calibration_candidate_seconds"] == sum(r["calibration_candidate_seconds"] for r in selection["records"]),
             "candidate calibration cost sum differs")
        need(selection["shared_parent_oracle_objective_gradient_evaluations_separate"] == 2, "shared parent oracle count missing")
        loader = selection["loader_qualification_work"]
        need(loader["attempted_invocations"] == loader["completed_invocations"] == 1
             and loader["completed_probe_input_token_visits"] == 32
             and loader["planned_probe_input_token_visits_per_successful_invocation"] == 32,
             "loader accounting differs")
        work = selection["head_readout_work"]
        for record in selection["records"]:
            for role, rows, batches in (("adaptation", 512, 32), ("protection", 128, 8)):
                entry = work.get(record["id"] + "_" + role)
                if entry is None:
                    need("failure" in record, "completed candidate omitted readout work")
                    continue
                need(0 <= entry["completed_rows"] <= entry["attempted_rows"] <= rows
                     and 0 <= entry["completed_batches"] <= entry["attempted_batches"] <= batches,
                     "readout failed/successful work counts differ")
                if "failure" not in record:
                    need(entry["completed_rows"] == entry["attempted_rows"] == rows
                         and entry["completed_batches"] == entry["attempted_batches"] == batches,
                         "completed candidate did not execute its full calibration readout")
        need(set(work) <= {r["id"] + "_" + role for r in selection["records"] for role in ("adaptation", "protection")},
             "undeclared readout stage exists")
        for group in ("files", "documents"):
            for name, pin in freeze[group].items():
                path = base / "pft-confirmation-workspace" / name
                need(sha(path) == pin["sha256"], "frozen confirmation source changed: " + name)
                observed[str(path.resolve())] = pin["sha256"]
        started_path = root / "NEWTON_CALIBRATION_STARTED.json"
        started = json.loads(started_path.read_text())
        observed[str(started_path.resolve())] = sha(started_path)
        need(all(selection.get(k) == value for k, value in started.items()), "stage STARTED and final seal differ")
        need(selection["all_N_candidate_oracle_counts_within_original_budget"] is True, "budget summary differs")
        for key in ("parent_parameter_sha256", "parent_head_sha256", "immutable_parameters_sha256",
                    "stored_model_sha256", "head_shape", "python", "numpy", "torch", "transformers",
                    "safetensors", "dtype", "device", "threads", "interop_threads", "attention"):
            need(selection["model"][key] == original["model"][key], "actual parent/environment differs: " + key)
        receipt = load(args.execution_receipt, args.execution_receipt_sha256, observed)
        need(receipt["schema"] == "pft.frozen-confirmation.execution-receipt.v1"
             and receipt["successful"] is True and receipt["exit_code"] == 0
             and receipt["process_started"] is True and receipt["failure"] is None
             and receipt["source_and_inputs_unchanged"] is True, "execution receipt is incomplete/failed")
        plan = receipt["plan"]
        need(receipt["pins_before"] == plan["immutable_inputs_sha256"] == receipt["pins_after"],
             "wrapper before/after provenance differs")
        command = plan["scientific_command"]
        need(sum(pathlib.Path(v).name == "confirm_newton_calibration.py" for v in command) == 1,
             "receipt is not the frozen calibration command")
        for flag, value in (("--confirmation-manifest-sha256", PINS["confirmation_freeze"]),
                            ("--newton-training-sha256", PINS["training"]),
                            ("--newton-training-audit-sha256", PINS["training_audit"]),
                            ("--original-selection-sha256", PINS["original"]),
                            ("--out", args.remote_calibration_dir)):
            need(command.count(flag) == 1 and command[command.index(flag) + 1] == value,
                 "execution argv differs: " + flag)
        need(plan["scientific_output_directory"] == args.remote_calibration_dir, "actual output directory differs")
        final = receipt["final_artifacts"]["NEWTON_SELECTION_FROZEN.json"]
        need(final["present"] is True and final["sha256"] == args.selection_sha256
             and final["bytes"] == (root / "NEWTON_SELECTION_FROZEN.json").stat().st_size,
             "execution receipt does not bind this complete selection")
        need(receipt["child_wall_seconds"] + 1e-6 >= selection["total_newton_calibration_worker_seconds"],
             "child wall omits scientific worker time")
        for path, expected_sha in observed.items():
            need(sha(path) == expected_sha, "input changed during audit: " + path)
        report.update({
            "passed": True, "original_selection_sha256": PINS["original"],
            "confirmation_source_freeze_sha256": PINS["confirmation_freeze"],
            "newton_training_sha256": PINS["training"], "execution_receipt_sha256": args.execution_receipt_sha256,
            "candidate_count": 9, "candidate_checks": candidate_checks,
            "chosen_recomputed": {"N": chosen}, "eligible_count": len(candidates),
            "eligible_rank_order": [r["id"] for r in candidates],
            "all_eighteen_cross_bounds_match": True,
            "cross_bound_pass_count": sum(row["cross_bounds_pass"] for row in cross),
            "cross_bounds_recomputed": cross,
            "all_consumed_candidate_oracles": sum(row["all_consumed_oracle_calls"] for row in candidate_checks),
            "maximum_consumed_candidate_oracles": max(row["all_consumed_oracle_calls"] for row in candidate_checks),
            "shared_calibration_parent_oracle_evaluations_preserved": 2,
            "artifact_integrity_coverage_complete": all(row["artifact_bytes_or_pinned_remote_hash_checked"]
                for row in candidate_checks if row["artifact_sha256"] is not None),
            "artifact_integrity_scope": "NPZ bytes hashed only when local; otherwise a supplied hash-pinned remote manifest. No NPZ arrays or objective were loaded.",
            "original_failed_B_seconds_preserved": selection["original_failed_B_search_seconds_preserved"],
            "original_B_converged_preserved": selection["all_nine_original_B_converged_preserved"],
            "original_chosen_preserved": selection["original_chosen_preserved"],
            "scientific_new_backbone_input_token_visits": 0, "loader_probe_input_token_visits": 32,
            "readout_completed_rows": sum(r["completed_rows"] for r in work.values()),
            "readout_attempted_rows": sum(r["attempted_rows"] for r in work.values()),
            "worker_seconds": selection["total_newton_calibration_worker_seconds"],
            "wrapper_child_wall_seconds": receipt["child_wall_seconds"],
            "wrapper_child_cpu_user_seconds": receipt["child_cpu_user_seconds"],
            "wrapper_child_cpu_system_seconds": receipt["child_cpu_system_seconds"],
            "heldout_quality_or_end_to_end_speed_claim": False,
        })
    except BaseException as error:
        report["failure"] = type(error).__name__ + ": " + str(error)
        report["traceback"] = traceback.format_exc()
    report["input_files_sha256"] = observed
    report["auditor_source_sha256"] = sha(__file__)
    report["audit_wall_seconds"] = time.perf_counter() - tick
    path = pathlib.Path(args.out)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x") as handle:
        json.dump(report, handle, sort_keys=True, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps({"passed": report["passed"], "audit_report_sha256": sha(path),
                      "additional_oracle_evaluations": 0}))
    if not report["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("evidence-root", "calibration-dir", "remote-calibration-dir", "selection-sha256",
                 "execution-receipt", "execution-receipt-sha256", "out"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--artifact-manifest")
    parser.add_argument("--artifact-manifest-sha256")
    audit(parser.parse_args())
