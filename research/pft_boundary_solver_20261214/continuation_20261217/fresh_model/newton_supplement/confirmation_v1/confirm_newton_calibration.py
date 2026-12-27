"""Install and calibrate a sealed Newton grid; never open a final-test split."""
import argparse
import pathlib
import time
import traceback
import numpy as np
from confirmation_common import (
    PROFILE, ORIGINAL_SELECTION, ORIGINAL_AUDIT, ORIGINAL_FREEZE, INPUT_MANIFEST,
    NEWTON_FREEZE, NEWTON_TRAINING, NEWTON_QUALIFICATION, NEWTON_AUDIT, SCOPE,
    PARENT_REPEAT_ATOL, ADDITIONAL_TOKEN_MAXIMUM, CUMULATIVE_TOKEN_MAXIMUM,
    add_base_arguments, original_context, training_context, sha, json_new, remember,
    named_artifact, grid_index, check_pins, installed_postcheck_budget,
    choose, cross_bounds, counted_readout,
)


def frozen_arrays(path, shapes):
    with np.load(path, allow_pickle=False) as data:
        if set(data.files) != set(shapes):
            raise ValueError("unexpected frozen cache fields")
        arrays = {key: data[key].copy() for key in shapes}
    for key, shape in shapes.items():
        value = arrays[key]
        if value.shape != shape or value.dtype.kind not in "iuf" or not np.isfinite(value).all():
            raise ValueError("nonfinite or wrong-shaped cache: " + key)
    return arrays


def calibration_labels(args, context, role, rows):
    """Read only labels from the hash-pinned calibration NPZ, never contexts/test."""
    info = context["inputs"]["splits"][role + "_calibration"]
    path = remember(context["pins"], pathlib.Path(args.inputs) / info["file"], info["sha256"])
    with np.load(path, allow_pickle=False) as data:
        labels = data["labels"].copy()
    if labels.shape != (rows,) or labels.dtype.kind not in "iu" or labels.min() < 0 or labels.max() >= 50304:
        raise ValueError("calibration label schema differs")
    return labels


def finite_diagnostics(values):
    return all(type(value) is not float or np.isfinite(value) for value in values.values())


def run(args):
    tick = time.perf_counter()
    context = training_context(args, original_context(args))
    rt = context["runtime"]
    fit = context["modules"]["natural_fit"]
    objective = context["modules"]["natural_objectives"]
    rt.set_threads()
    original = context["original"]
    training = context["training"]
    pins = context["pins"]
    original_root = context["original_root"]
    training_path = remember(pins, original_root / "TRAINING_OBSERVATIONS.npz", original["training_observations_sha256"])
    calibration_path = remember(pins, original_root / "CALIBRATION_OBSERVATIONS.npz", original["calibration_observations_sha256"])
    out = pathlib.Path(args.out)
    out.mkdir(parents=True, exist_ok=False)
    start_record = {
        "profile": PROFILE, "phase": "actual-head-calibration-only",
        "confirmation_source_manifest_sha256": args.confirmation_manifest_sha256,
        "original_selection_sha256": ORIGINAL_SELECTION, "original_selection_audit_sha256": ORIGINAL_AUDIT,
        "original_source_freeze_sha256": ORIGINAL_FREEZE, "newton_source_freeze_sha256": NEWTON_FREEZE,
        "newton_training_sha256": NEWTON_TRAINING, "newton_qualification_sha256": NEWTON_QUALIFICATION,
        "newton_training_independent_audit_sha256": NEWTON_AUDIT,
        "input_manifest_sha256": INPUT_MANIFEST, "original_sources": context["sources"],
        "training_observations_sha256": sha(training_path), "calibration_observations_sha256": sha(calibration_path),
        "final_test_loaded_in_this_calibration_process": False,
        "original_final_results_read_in_this_calibration_process": False,
        "new_full_backbone_scientific_forward_calls": 0, "scope": SCOPE,
        "calibration_selection_rule": "Original natural_fit.eligible and unchanged four-field tie-break",
        "installed_gradient_used_as_new_eligibility_gate": False,
        "declared_additional_final_token_maximum": ADDITIONAL_TOKEN_MAXIMUM,
        "declared_cumulative_scientific_token_maximum": CUMULATIVE_TOKEN_MAXIMUM,
        "predeclared_parent_repeat_absolute_tolerance": PARENT_REPEAT_ATOL,
    }
    json_new(out / "NEWTON_CALIBRATION_STARTED.json", start_record)
    loader = {"attempted_invocations": 0, "completed_invocations": 0,
              "planned_probe_input_token_visits_per_successful_invocation": 32,
              "completed_probe_input_token_visits": 0, "failed_invocation_actual_probe_token_visits": None}
    readout_work, records, identity = {}, [], None
    current_candidate, current_candidate_started = None, None
    try:
        shared_start = time.perf_counter()
        observed = frozen_arrays(training_path, {
            "hidden": (2048, 128), "protected_hidden": (256, 128), "class_logits": (2048, 846),
            "rest_logsumexp": (2048,), "maximum_logits": (2048,), "own_logits": (2048,),
            "parent_nll": (2048,), "parent_gradient": (128, 846), "classes": (846,), "labels": (2048,),
        })
        cached = frozen_arrays(calibration_path, {
            "adaptation_hidden": (512, 128), "adaptation_logits": (512, 50304),
            "protection_hidden": (128, 128), "protection_logits": (128, 50304),
        })
        classes = context["classes"]
        if (not np.array_equal(observed["classes"], classes) or observed["labels"].dtype.kind not in "iu"
            or not np.array_equal(np.unique(observed["labels"]), classes)):
            raise ValueError("training writable class union changed")
        labels = {role: calibration_labels(args, context, role, rows)
                  for role, rows in (("adaptation", 512), ("protection", 128))}
        stats = objective.statistics(observed["hidden"], observed["protected_hidden"], observed["labels"],
                                     observed["maximum_logits"], observed["own_logits"])
        if not np.array_equal(stats["classes"], classes):
            raise ValueError("reconstructed statistics changed the writable rows")
        ce = objective.CrossEntropy(stats, observed["class_logits"], observed["rest_logsumexp"])
        oracle = ce.verify_parent(observed["parent_nll"], observed["parent_gradient"])
        parent_cal = {role: rt.measures(cached[role + "_logits"], labels[role])[0]
                      for role in ("adaptation", "protection")}
        if parent_cal != original["parent_calibration"]:
            raise ValueError("cached parent calibration differs from original sealed values")
        shared_seconds = time.perf_counter() - shared_start
        loader["attempted_invocations"] += 1
        model, model_meta = rt.load_model(args)
        loader["completed_invocations"] += 1
        loader["completed_probe_input_token_visits"] += model_meta["canonical_last_readout_parity"]["input_token_visits"]
        if loader["completed_probe_input_token_visits"] != 32:
            raise ValueError("loader qualification probe changed")
        if (model_meta["parent_parameter_sha256"] != original["model"]["parent_parameter_sha256"]
            or model_meta["head_shape"] != [50304, 128]):
            raise ValueError("physical parent differs from the original model")
        identity = rt.ParentIdentity(model, classes)
        # Preserve the actual training order; no refit, new grid, or hidden retry.
        for ordinal, prior in enumerate(training["records"]):
            candidate_start = time.perf_counter()
            current_candidate_started = candidate_start
            key = prior["id"]
            audit_calls = context["training_audit_checks"][key]["additional_independent_audit_evaluations"]
            prior_calls = prior.get("all_actual_oracle_calls_so_far")
            record = {
                "id": key, "method": "N", "rho": prior["rho"], "beta": prior["beta"],
                "training_report_sha256": prior["report_sha256"], "training_record_preserved": prior,
                "training_converged_preserved": prior["converged"],
                "fit": {"converged": prior["converged"], "source": "sealed original-objective Newton training"},
                "eligible": False, "installed_objective_postcheck_attempts": 0,
                "additional_independent_audit_evaluations": audit_calls,
                "remaining_reserved_installed_objective_postchecks": 1,
                "all_actual_oracle_calls_after_calibration": prior_calls + audit_calls if type(prior_calls) is int else None,
            }
            current_candidate = record
            if "ideal_diagnostics" in prior:
                record["ideal_diagnostics"] = prior["ideal_diagnostics"]
            try:
                if "artifact" not in prior:
                    raise ValueError("training retained failure has no update to physically install")
                maximum_after_attempt = installed_postcheck_budget(prior, audit_calls)
                artifact_path = named_artifact(context["training_root"], prior["artifact"], pins)
                artifact = frozen_arrays(artifact_path, {"delta": (128, 846), "classes": (846,)})
                delta = artifact["delta"]
                if delta.dtype != np.float64 or not np.array_equal(artifact["classes"], classes):
                    raise ValueError("frozen Newton update dtype or class union changed")
                with identity.install(delta) as (installed, installation):
                    record["installation"] = installation
                    diagnostic_tick = time.perf_counter()
                    # Increment before the CE call; failure still consumes this reserved attempt.
                    record["installed_objective_postcheck_attempts"] = 1
                    record["remaining_reserved_installed_objective_postchecks"] = 0
                    record["all_actual_oracle_calls_after_calibration"] = maximum_after_attempt
                    diagnostic = fit.diagnostics(stats, ce, installed, prior["rho"], prior["beta"])
                    record["installed_diagnostic_seconds"] = time.perf_counter() - diagnostic_tick
                    if not finite_diagnostics(diagnostic):
                        record["nonfinite_installed_diagnostic_representation"] = repr(diagnostic)
                        raise ValueError("nonfinite installed diagnostics")
                    record["installed_diagnostics"] = diagnostic
                    record["installed_vs_ideal_gradient_B_frobenius_difference"] = (
                        diagnostic["gradient_B_frobenius"] - prior["ideal_diagnostics"]["gradient_B_frobenius"])
                    record["installed_gradient_is_diagnostic_only"] = True
                    record["calibration"] = {}
                    calibration_tick = time.perf_counter()
                    for role in ("adaptation", "protection"):
                        logits, seconds = counted_readout(rt, model, cached[role + "_hidden"],
                                                          key + "_" + role, readout_work)
                        metric, _ = rt.measures(logits, labels[role],
                                              cached[role + "_logits"] if role == "protection" else None)
                        metric["actual_head_seconds"] = seconds
                        record["calibration"][role] = metric
                    record["calibration_seconds"] = time.perf_counter() - calibration_tick
                    record["eligible"] = fit.eligible(record, parent_cal)
                artifact_out = out / (key + ".npz")
                record["artifact"] = {"file": artifact_out.name, "sha256": rt.save_npz(
                    artifact_out, delta=delta, installed_delta=installed, classes=classes)}
            except (RuntimeError, ValueError, KeyError, np.linalg.LinAlgError) as error:
                record["failure"] = type(error).__name__ + ": " + str(error)
                record["traceback"] = traceback.format_exc()
                record["eligible"] = False
                record["fit"]["converged"] = False
                identity.check_parent()
            record["calibration_candidate_seconds"] = time.perf_counter() - candidate_start
            count = record["all_actual_oracle_calls_after_calibration"]
            record["oracle_count_available"] = type(count) is int
            record["within_original_candidate_oracle_budget"] = bool(type(count) is int and 0 <= count <= 10000)
            json_new(out / (key + ".json"), record)
            record["report_sha256"] = sha(out / (key + ".json"))
            records.append(record)
            current_candidate, current_candidate_started = None, None
            print({"calibration_candidate_complete": ordinal + 1, "id": key,
                   "training_converged": prior["converged"], "eligible": record["eligible"]}, flush=True)
        n_index = grid_index(records, "N")
        cross = cross_bounds(context["original_d"], n_index)
        chosen = choose(records)
        identity.check_parent()
        check_pins(pins)
        if rt.verify_sources(args.original_source_freeze) != context["sources"]:
            raise ValueError("original sources/environment changed during calibration")
        result = dict(start_record)
        result.update({
            "model": model_meta, "classes": classes.tolist(), "parent_calibration": parent_cal,
            "chosen": {"N": chosen}, "original_chosen_preserved": original["chosen"], "records": records,
            "cross_bounds_D_vs_N": cross,
            "all_eighteen_D_N_cross_bounds_pass": len(cross) == 18 and all(r["cross_bounds_pass"] for r in cross),
            "all_nine_N_training_converged": training["all_nine_supplementary_newton_converged"],
            "all_nine_N_confirmation_records_converged": all(r["fit"]["converged"] for r in records),
            "all_nine_D_converged": original["all_nine_D_converged"],
            "all_nine_original_B_converged_preserved": original["all_nine_B_converged"],
            "all_N_candidate_oracle_counts_within_original_budget": all(r["within_original_candidate_oracle_budget"] for r in records),
            "shared_cached_parent_oracle": oracle,
            "shared_reconstruction_parent_oracle_and_cache_validation_seconds": shared_seconds,
            "shared_parent_oracle_objective_gradient_evaluations_separate": 2,
            "newton_training_costs_preserved": {k: training[k] for k in (
                "shared_reconstruction_and_parent_oracle_seconds", "supplement_training_candidate_seconds",
                "total_training_supplement_seconds", "cost_scope")},
            "independent_training_audit_preserved": context["training_audit"],
            "newton_target_qualification_preserved": context["qualification"],
            "newton_calibration_candidate_seconds": sum(r["calibration_candidate_seconds"] for r in records),
            "original_method_search_seconds_preserved": original["method_search_seconds"],
            "original_failed_B_search_seconds_preserved": original["method_search_seconds"]["B"],
            "original_feature_acquisition_seconds_preserved": original["common_feature_seconds"],
            "original_statistics_seconds_preserved": original["common_statistics_seconds"],
            "head_readout_work": readout_work, "loader_qualification_work": loader,
            "new_scientific_backbone_input_token_visits": 0, "dependency_files_sha256": pins,
            "total_newton_calibration_worker_seconds": time.perf_counter() - tick,
            "conclusion_scope": "Pre-test installed candidate selection only; no held-out quality or end-to-end speed result.",
        })
        json_new(out / "NEWTON_SELECTION_FROZEN.json", result)
        print({"newton_selection_sha256": sha(out / "NEWTON_SELECTION_FROZEN.json"),
               "chosen": result["chosen"], "final_test_loaded_in_this_calibration_process": False}, flush=True)
    except BaseException as error:
        # Unexpected exceptions may escape before the current candidate is appended.
        # Keep its already-consumed oracle ledger separate from completed reports.
        active = current_candidate if (current_candidate is not None
            and not any(record is current_candidate for record in records)) else None
        failure = {"profile": PROFILE, "complete": False, "failure": type(error).__name__ + ": " + str(error),
                   "traceback": traceback.format_exc(), "records_completed": records,
                   "current_candidate_incomplete": active,
                   "current_candidate_seconds_until_failure": (
                       time.perf_counter() - current_candidate_started if active is not None else None),
                   "loader_qualification_work": loader, "head_readout_work": readout_work,
                   "new_scientific_backbone_input_token_visits": 0,
                   "total_worker_seconds_until_failure": time.perf_counter() - tick,
                   "final_test_loaded_in_this_calibration_process": False}
        if identity is not None:
            try:
                identity.check_parent()
                failure["parent_restoration_verified"] = True
            except BaseException as restoration_error:
                failure["parent_restoration_verified"] = False
                failure["restoration_failure"] = repr(restoration_error)
        json_new(out / "NEWTON_CALIBRATION_FAILED.json", failure)
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    add_base_arguments(parser)
    for name in ("newton-source", "newton-source-freeze", "newton-qualification",
                 "newton-qualification-sha256", "newton-training", "newton-training-sha256",
                 "newton-training-audit", "newton-training-audit-sha256"):
        parser.add_argument("--" + name, required=True)
    run(parser.parse_args())
