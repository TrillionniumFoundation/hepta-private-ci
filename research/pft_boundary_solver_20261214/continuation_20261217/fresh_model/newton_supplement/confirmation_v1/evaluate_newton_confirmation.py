"""Evaluate exactly parent and frozen N, with a separate extra inference budget."""
import argparse
import pathlib
import time
import traceback
import numpy as np
from confirmation_common import (
    PROFILE, ORIGINAL_PROFILE, ORIGINAL_PROTOCOL, ORIGINAL_SELECTION, ORIGINAL_AUDIT,
    ORIGINAL_FREEZE, INPUT_MANIFEST, NEWTON_FREEZE, NEWTON_TRAINING, NEWTON_AUDIT,
    NEWTON_QUALIFICATION, SCOPE, PARENT_REPEAT_ATOL, FIT_TOKEN_VISITS,
    ORIGINAL_SCIENTIFIC_TOKEN_MAXIMUM, ARM_TOKEN_MAXIMUM, ADDITIONAL_TOKEN_MAXIMUM,
    CUMULATIVE_TOKEN_MAXIMUM, add_base_arguments, original_context, training_context,
    sha, json_new, strict_json, remember, named_artifact, validate_report_files,
    grid_index, choose, cross_bounds, check_pins, retained, attempted_observer, begin_then_load,
)


def selection_context(args):
    context = training_context(args, original_context(args))
    path = remember(context["pins"], args.newton_selection, args.newton_selection_sha256)
    selection = strict_json(path)
    exact = {
        "profile": PROFILE, "confirmation_source_manifest_sha256": args.confirmation_manifest_sha256,
        "original_selection_sha256": ORIGINAL_SELECTION, "original_selection_audit_sha256": ORIGINAL_AUDIT,
        "original_source_freeze_sha256": ORIGINAL_FREEZE, "newton_source_freeze_sha256": NEWTON_FREEZE,
        "newton_training_sha256": NEWTON_TRAINING, "newton_qualification_sha256": NEWTON_QUALIFICATION,
        "newton_training_independent_audit_sha256": NEWTON_AUDIT, "input_manifest_sha256": INPUT_MANIFEST,
        "final_test_loaded_in_this_calibration_process": False,
        "original_final_results_read_in_this_calibration_process": False,
        "installed_gradient_used_as_new_eligibility_gate": False,
        "predeclared_parent_repeat_absolute_tolerance": PARENT_REPEAT_ATOL,
    }
    if any(selection.get(k) != v for k, v in exact.items()):
        raise ValueError("new calibration selection profile/lineage/stage differs")
    if (selection["original_sources"] != context["sources"]
        or selection["classes"] != context["original"]["classes"]
        or selection["model"]["parent_parameter_sha256"] != context["original"]["model"]["parent_parameter_sha256"]):
        raise ValueError("calibration parent/source/writable classes differ")
    for dependency, expected in selection["dependency_files_sha256"].items():
        remember(context["pins"], dependency, expected)
    index = grid_index(selection["records"], "N")
    validate_report_files(path.parent, selection["records"], context["pins"])
    for grid, record in index.items():
        if record["training_record_preserved"] != context["newton_records"][grid]:
            raise ValueError("calibration rewrote the original Newton training record")
        expected_eligible = False
        if "failure" not in record and "calibration" in record and "installation" in record:
            expected_eligible = context["modules"]["natural_fit"].eligible(record, selection["parent_calibration"])
        if record["eligible"] != expected_eligible:
            raise ValueError("calibration eligibility differs from the original rule")
    if selection["chosen"] != {"N": choose(selection["records"])}:
        raise ValueError("frozen Newton selection differs from the original tie-break")
    cross = cross_bounds(context["original_d"], index)
    if selection["cross_bounds_D_vs_N"] != cross:
        raise ValueError("frozen eighteen cross-bound diagnostics differ")
    checks = {
        "all_eighteen_D_N_cross_bounds_pass": all(row["cross_bounds_pass"] for row in cross),
        "all_nine_N_training_converged": all(row["converged"] for row in context["newton_records"].values()),
        "all_nine_N_confirmation_records_converged": all(row["fit"]["converged"] for row in index.values()),
        "all_nine_D_converged": all(row["fit"]["converged"] for row in context["original_d"].values()),
        "all_N_candidate_oracle_counts_within_original_budget": all(
            type(row["all_actual_oracle_calls_after_calibration"]) is int
            and 0 <= row["all_actual_oracle_calls_after_calibration"] <= 10000 for row in index.values()),
    }
    if any(selection.get(k) != v for k, v in checks.items()):
        raise ValueError("calibration convergence/budget summary mismatch")
    context.update({"selection": selection, "selection_path": path})
    return context


def frozen_newton_delta(context):
    selection, rt = context["selection"], context["runtime"]
    if selection["chosen"]["N"] == "parent":
        return np.zeros((128, 846), dtype=np.float64), None
    record = next(r for r in selection["records"] if r["id"] == selection["chosen"]["N"])
    path = named_artifact(context["selection_path"].parent, record["artifact"], context["pins"])
    with np.load(path, allow_pickle=False) as data:
        if set(data.files) != {"delta", "installed_delta", "classes"}:
            raise ValueError("installed artifact fields differ")
        delta, installed, classes = (data[name].copy() for name in ("delta", "installed_delta", "classes"))
    if (delta.shape != (128, 846) or installed.shape != delta.shape or delta.dtype != np.float64
        or not np.isfinite(delta).all() or not np.isfinite(installed).all()
        or not np.array_equal(classes, context["classes"])
        or rt.array_sha(installed) != record["installation"]["installed_delta_sha256"]):
        raise ValueError("installed Newton artifact schema/hash mismatch")
    return delta, record["installation"]["installed_delta_sha256"]


def parent_repeat(old, current, old_arrays, arrays):
    checks, numeric = {}, {}
    for role in ("adaptation", "protection"):
        for name in ("labels", "row_ids"):
            key = role + "_" + name
            checks[key + "_identical"] = bool(np.array_equal(old_arrays[key], arrays[key]))
        for name in ("nll", "top1"):
            key = "parent_" + role + "_" + name
            a, b = np.asarray(old_arrays[key]), np.asarray(arrays[key])
            if a.shape != b.shape:
                checks[key] = False
            elif name == "top1":
                checks[key] = bool(np.array_equal(a, b))
            else:
                delta = float(np.max(np.abs(a - b)))
                numeric[key + "_maximum_absolute_difference"] = delta
                checks[key] = bool(np.isfinite(a).all() and np.isfinite(b).all() and delta <= PARENT_REPEAT_ATOL)
        for key in ("nll", "top1_accuracy"):
            delta = abs(old["parent"][role][key] - current["parent"][role][key])
            numeric[role + "_" + key + "_absolute_difference"] = delta
            checks[role + "_" + key] = bool(np.isfinite(delta) and delta <= PARENT_REPEAT_ATOL)
    a, b = old["parent"], current["parent"]
    for key in ("indices", "generated_ids", "maximum_tokens", "eos_ids"):
        checks["generation_" + key] = a["generation"][key] == b["generation"][key]
    for key in ("indices", "main_batch_starts", "batch1_top1", "batch16_top1", "main_top1",
                "batch1_vs_batch16_top1_changes", "batch16_vs_main_top1_changes"):
        checks["batch_audit_" + key] = a["batch_audit"][key] == b["batch_audit"][key]
    for key in ("batch1_vs_batch16_maximum_abs_logit_difference", "batch16_vs_main_maximum_abs_logit_difference"):
        delta = abs(a["batch_audit"][key] - b["batch_audit"][key])
        numeric["batch_audit_" + key + "_absolute_difference"] = delta
        checks["batch_audit_" + key] = bool(np.isfinite(delta) and delta <= PARENT_REPEAT_ATOL)
    return {"passed": all(checks.values()), "absolute_tolerance": PARENT_REPEAT_ATOL,
            "relative_tolerance": 0., "checks": checks, "numeric_differences": numeric,
            "full_parent_logits_unavailable_in_original_per_example_artifact": True,
            "logits_hashes_identical_diagnostic": {role: a[role]["logits_sha256"] == b[role]["logits_sha256"]
                                                 for role in ("adaptation", "protection")},
            "failure_changes_neither_selection_nor_thresholds": True}


def cross_arm_batch_effects(old, current):
    """Compare D and N changes on the same 16 examples in all three batch executions."""
    d, n = old["D"]["batch_audit"], current["N"]["batch_audit"]
    old_parent, new_parent = old["parent"]["batch_audit"], current["parent"]["batch_audit"]
    indices = d["indices"]
    aligned = bool(len(indices) == 16 and len(set(indices)) == 16 and all(
        row["indices"] == indices and row["main_batch_starts"] == d["main_batch_starts"]
        for row in (n, old_parent, new_parent)))
    result = {"aligned_indices_and_main_batch_starts": aligned, "indices": indices,
              "main_batch_starts": d["main_batch_starts"], "modes": {},
              "next_token_only": True, "diagnostic_not_additional_quality_threshold": True}
    if not aligned:
        return result
    for mode in ("batch1", "batch16", "main"):
        key = mode + "_top1"
        values = [np.asarray(row[key]) for row in (d, n, old_parent, new_parent)]
        if any(value.shape != (16,) or value.dtype.kind not in "iu" for value in values):
            result["aligned_indices_and_main_batch_starts"] = False
            result["invalid_prediction_schema"] = mode
            return result
        d_top, n_top, dp, np_ = values
        result["modes"][mode] = {
            "D_top1": d_top.tolist(), "N_top1": n_top.tolist(),
            "D_vs_N_top1_changes": int(np.sum(d_top != n_top)),
            "D_changes_from_own_parent": (d_top != dp).tolist(),
            "N_changes_from_own_parent": (n_top != np_).tolist(),
            "D_change_count_from_parent": int(np.sum(d_top != dp)),
            "N_change_count_from_parent": int(np.sum(n_top != np_)),
            "change_mask_disagreements": int(np.sum((d_top != dp) != (n_top != np_))),
        }
    for left, right in (("batch1", "batch16"), ("batch16", "main")):
        a, b = result["modes"][left], result["modes"][right]
        result[left + "_vs_" + right] = {
            "D_change_mask_changes": sum(x != y for x, y in zip(a["D_changes_from_own_parent"], b["D_changes_from_own_parent"])),
            "N_change_mask_changes": sum(x != y for x, y in zip(a["N_changes_from_own_parent"], b["N_changes_from_own_parent"])),
            "D_vs_N_difference_count_change": a["D_vs_N_top1_changes"] - b["D_vs_N_top1_changes"],
        }
    return result


def validate_scientific_work(counts, results):
    total = 0
    for method in ("parent", "N"):
        expected = {
            method + "_adaptation_test": (32, 512, 65536),
            method + "_protection_test": (8, 128, 16384),
            method + "_audit_batch1": (16, 16, 2048),
            method + "_audit_batch16": (1, 16, 2048),
        }
        sequences = results[method]["generation"]["generated_ids"]
        if len(sequences) != 32 or any(not 1 <= len(row) <= 12 for row in sequences):
            raise ValueError("generation workload differs from its frozen limits")
        steps = sum(map(len, sequences))
        generated_tokens = sum(sum(range(128, 128 + len(row))) for row in sequences)
        expected[method + "_generation"] = (steps, steps, generated_tokens)
        arm = 0
        for stage, work in expected.items():
            actual = counts.get(stage, {})
            if tuple(actual.get(k) for k in ("batches", "prompts", "input_token_visits")) != work:
                raise ValueError("actual final forward workload differs: " + stage)
            arm += actual["input_token_visits"]
        if arm > ARM_TOKEN_MAXIMUM:
            raise ValueError("one final arm exceeded its declared token budget")
        total += arm
    if len(counts) != 10 or total > ADDITIONAL_TOKEN_MAXIMUM:
        raise ValueError("additional final inference budget differs")
    return total


def comparison_gates(selection, original, results, old, repeat, batch_effects=None):
    d_benefit = (retained(old["results"]["D"])
                 and old["results"]["D"]["adaptation"]["nll"]
                 <= old["results"]["parent"]["adaptation"]["nll"] - .001)
    return {
        "all_nine_D_converged": selection["all_nine_D_converged"],
        "all_nine_N_training_converged": selection["all_nine_N_training_converged"],
        "all_nine_N_confirmation_records_converged": selection["all_nine_N_confirmation_records_converged"],
        "all_eighteen_D_N_cross_bounds_pass": selection["all_eighteen_D_N_cross_bounds_pass"],
        "all_N_oracle_budgets_accounted": selection["all_N_candidate_oracle_counts_within_original_budget"],
        "D_selection_is_nonparent": original["chosen"]["D"] != "parent",
        "N_selection_is_nonparent": selection["chosen"]["N"] != "parent",
        "D_observed_adaptation_benefit_and_retention": bool(d_benefit),
        "N_retention": retained(results["N"]),
        "D_noninferior_to_N_by_point01_nll": bool(old["results"]["D"]["adaptation"]["nll"]
                                                <= results["N"]["adaptation"]["nll"] + .01),
        "repeated_parent_consistency": repeat["passed"],
        "cross_arm_batch_indices_aligned": bool(batch_effects is not None
                                               and batch_effects["aligned_indices_and_main_batch_starts"]),
    }


def read_original_comparison(args, context, results, arrays):
    old_path = remember(context["pins"], args.original_final_results, args.original_final_results_sha256)
    old = strict_json(old_path)
    if (old.get("profile") != ORIGINAL_PROFILE or old.get("protocol_blob") != ORIGINAL_PROTOCOL
        or old.get("selection_sha256") != ORIGINAL_SELECTION or old.get("input_manifest_sha256") != INPUT_MANIFEST
        or old.get("sources") != context["sources"] or set(old.get("results", {})) != {"parent", "D", "B", "C"}
        or old.get("model", {}).get("parent_parameter_sha256") != context["original"]["model"]["parent_parameter_sha256"]):
        raise ValueError("original four-arm final result provenance mismatch")
    if old["per_example_results_sha256"] != args.original_per_example_sha256:
        raise ValueError("original final/per-example result pins disagree")
    for key in ("python", "torch", "numpy", "transformers", "safetensors", "device",
                "dtype", "threads", "interop_threads", "attention", "head_shape"):
        if old["model"][key] != context["selection"]["model"][key]:
            raise ValueError("original final/calibration execution profile mismatch: " + key)
    if old["chosen"] != context["original"]["chosen"]:
        raise ValueError("original final results used a different original selection")
    path = remember(context["pins"], args.original_per_example, args.original_per_example_sha256)
    with np.load(path, allow_pickle=False) as data:
        prior_arrays = {key: data[key].copy() for key in data.files}
    for role, length in (("adaptation", 512), ("protection", 128)):
        for method in ("parent", "D", "B", "C"):
            for measure in ("nll", "top1"):
                value = prior_arrays[method + "_" + role + "_" + measure]
                if value.shape != (length,) or not np.isfinite(value).all():
                    raise ValueError("original per-example result schema differs")
        for name in ("row_ids", "labels"):
            if prior_arrays[role + "_" + name].shape != (length,):
                raise ValueError("original example identity schema differs")
    repeat = parent_repeat(old["results"], results, prior_arrays, arrays)
    batch_effects = cross_arm_batch_effects(old["results"], results)
    gates = comparison_gates(context["selection"], context["original"], results, old, repeat, batch_effects)
    paired = all(np.array_equal(prior_arrays[role + "_" + name], arrays[role + "_" + name])
                 for role in ("adaptation", "protection") for name in ("labels", "row_ids"))
    if paired:
        arrays["D_original_minus_N_adaptation_nll"] = prior_arrays["D_adaptation_nll"] - arrays["N_adaptation_nll"]
    return old, {"available": True, "original_final_results_sha256": args.original_final_results_sha256,
                 "original_per_example_sha256": args.original_per_example_sha256,
                 "parent_repeat": repeat, "cross_arm_batch_effects": batch_effects, "gates": gates,
                 "same_quality_grid_cost_comparison_eligible": all(gates.values()),
                 "observed_D_minus_N_adaptation_nll": old["results"]["D"]["adaptation"]["nll"] - results["N"]["adaptation"]["nll"],
                 "paired_per_example_difference_available": paired,
                 "original_D_vs_B_comparison_eligibility_preserved": old["same_quality_grid_cost_comparison_eligible"],
                 "read_after_new_selection_sealed_and_new_two_arm_predictions_complete": True}


def run(args):
    started = time.perf_counter()
    context = selection_context(args)
    rt = context["runtime"]
    original_eval = context["modules"]["natural_evaluate"]
    rt.set_threads()
    selection, original = context["selection"], context["original"]
    n_delta, n_installed_hash = frozen_newton_delta(context)
    old_arguments = (args.original_final_results, args.original_final_results_sha256,
                     args.original_per_example, args.original_per_example_sha256)
    if any(old_arguments) and not all(old_arguments):
        raise ValueError("all four original-result path/SHA arguments must be supplied together")
    out = pathlib.Path(args.out)
    start_record = {
        "profile": PROFILE, "phase": "parent-plus-frozen-Newton-final-evaluation",
        "confirmation_source_manifest_sha256": args.confirmation_manifest_sha256,
        "newton_selection_sha256": args.newton_selection_sha256, "original_selection_sha256": ORIGINAL_SELECTION,
        "input_manifest_sha256": INPUT_MANIFEST, "original_sources": context["sources"],
        "new_selection_and_all_sources_verified_before_test_load": True,
        "predeclared_parent_repeat_absolute_tolerance": PARENT_REPEAT_ATOL,
        "additional_scientific_token_upper_bound": ADDITIONAL_TOKEN_MAXIMUM,
        "cumulative_scientific_token_upper_bound": CUMULATIVE_TOKEN_MAXIMUM,
        "original_final_results_sha256_to_read_after_predictions": args.original_final_results_sha256,
        "original_per_example_sha256_to_read_after_predictions": args.original_per_example_sha256,
        "original_final_results_read_before_new_selection_verification": False, "scope": SCOPE,
    }
    observer, identity = None, None
    results, arrays, arm_costs, completed_arms = {}, {}, {}, []
    per_example_sha, paired_artifact = None, None
    active_arm, arm_started, active_installation = None, None, None
    loader = {"attempted_invocations": 0, "completed_invocations": 0,
              "planned_probe_input_token_visits_per_successful_invocation": 32,
              "completed_probe_input_token_visits": 0, "failed_invocation_actual_probe_token_visits": None}
    stage = {"created": False, "test_split_load_attempted": False, "loaded_roles": []}

    def load_tests():
        stage["created"] = True
        test = {}
        for role in ("adaptation", "protection"):
            stage["test_split_load_attempted"] = True
            test[role] = rt.load_split(args.inputs, context["inputs"], role + "_test")
            stage["loaded_roles"].append(role)
            info = context["inputs"]["splits"][role + "_test"]
            remember(context["pins"], pathlib.Path(args.inputs) / info["file"], info["sha256"])
        return test

    try:
        test = begin_then_load(out, "NEWTON_EVALUATION_STARTED.json", start_record, load_tests)
        loader["attempted_invocations"] += 1
        model, model_meta = rt.load_model(args)
        loader["completed_invocations"] += 1
        loader["completed_probe_input_token_visits"] += model_meta["canonical_last_readout_parity"]["input_token_visits"]
        if (loader["completed_probe_input_token_visits"] != 32
            or model_meta["parent_parameter_sha256"] != selection["model"]["parent_parameter_sha256"]):
            raise ValueError("evaluation parent or loader qualification differs")
        observer = attempted_observer(rt, model)
        identity = rt.ParentIdentity(model, context["classes"])
        generation_indices = original_eval.uniform_indices(len(test["protection"]["labels"]), 32)
        audit_indices = original_eval.uniform_indices(len(test["adaptation"]["labels"]), 16)
        configured_eos = model.config.eos_token_id
        eos = set() if configured_eos is None else (
            {int(configured_eos)} if isinstance(configured_eos, int) else set(map(int, configured_eos)))
        parent_logits, parent_sequences = None, None
        for method in ("parent", "N"):
            active_arm, arm_started = method, time.perf_counter()
            delta = np.zeros((128, 846), dtype=np.float64) if method == "parent" else n_delta
            expected_hash = None if method == "parent" else n_installed_hash
            with identity.install(delta) as (installed, installation):
                active_installation = installation
                if expected_hash is not None and rt.array_sha(installed) != expected_hash:
                    raise ValueError("physical final update differs from frozen calibration installation")
                _, adapt_z = observer.collect(test["adaptation"]["contexts"], method + "_adaptation_test")
                _, protect_z = observer.collect(test["protection"]["contexts"], method + "_protection_test")
                if method == "parent":
                    parent_logits = protect_z.copy()
                adaptation, adapt_arrays = rt.measures(adapt_z, test["adaptation"]["labels"])
                protection, protect_arrays = rt.measures(protect_z, test["protection"]["labels"], parent_logits)
                for key, value in adapt_arrays.items():
                    arrays[method + "_adaptation_" + key] = value
                for key, value in protect_arrays.items():
                    arrays[method + "_protection_" + key] = value
                sequences = [original_eval.trajectory(
                    observer, test["protection"]["contexts"][i], method + "_generation", eos)
                    for i in generation_indices]
                if method == "parent":
                    parent_sequences = sequences
                divergence = []
                for reference, current in zip(parent_sequences, sequences):
                    if reference == current:
                        divergence.append(None)
                    else:
                        common = min(len(reference), len(current))
                        divergence.append(next((j for j in range(common) if reference[j] != current[j]), common))
                audit_contexts = test["adaptation"]["contexts"][audit_indices]
                _, batch1 = observer.collect(audit_contexts, method + "_audit_batch1", batch_size=1)
                _, batch16 = observer.collect(audit_contexts, method + "_audit_batch16", batch_size=16)
                main = adapt_z[audit_indices]
                audit = {
                    "indices": audit_indices.tolist(), "independent_batch1_executed": True,
                    "independent_batch16_executed": True, "next_token_only": True,
                    "main_batch_starts": ((audit_indices // 16) * 16).tolist(),
                    "batch1_vs_batch16_top1_changes": int(np.sum(batch1.argmax(1) != batch16.argmax(1))),
                    "batch16_vs_main_top1_changes": int(np.sum(batch16.argmax(1) != main.argmax(1))),
                    "batch1_vs_batch16_maximum_abs_logit_difference": float(np.max(np.abs(batch1.astype(np.float64) - batch16))),
                    "batch16_vs_main_maximum_abs_logit_difference": float(np.max(np.abs(batch16.astype(np.float64) - main))),
                    "batch1_top1": batch1.argmax(1).tolist(), "batch16_top1": batch16.argmax(1).tolist(),
                    "main_top1": main.argmax(1).tolist(),
                    "batch1_logits_sha256": rt.array_sha(batch1), "batch16_logits_sha256": rt.array_sha(batch16),
                }
                results[method] = {
                    "adaptation": adaptation, "protection": protection, "installation": installation,
                    "generation": {"indices": generation_indices.tolist(), "generated_ids": sequences,
                                   "first_divergence_from_parent": divergence,
                                   "changed_sequences": sum(x is not None for x in divergence),
                                   "maximum_tokens": 12, "eos_ids": sorted(eos)}, "batch_audit": audit,
                }
            arm_costs[method] = time.perf_counter() - arm_started
            json_new(out / (method + "_RESULT.json"), results[method])
            completed_arms.append(method)
            active_arm, active_installation = None, None
            print({"arm_complete": method, "adaptation_nll": adaptation["nll"],
                   "protection_nll_increase": protection["nll_increase"],
                   "protection_mean_kl": protection["mean_kl_parent_to_candidate"],
                   "seconds": arm_costs[method]}, flush=True)
        arrays["N_minus_parent_adaptation_nll"] = arrays["N_adaptation_nll"] - arrays["parent_adaptation_nll"]
        for role in ("adaptation", "protection"):
            arrays[role + "_labels"] = test[role]["labels"]
            arrays[role + "_row_ids"] = test[role]["row_ids"]
        evaluation_tokens = validate_scientific_work(observer.counts, results)
        for stage_name, attempted in observer.attempts.items():
            completed = observer.counts[stage_name]
            if any(attempted[k] != completed[k] for k in ("batches", "prompts", "input_token_visits")):
                raise ValueError("completed evaluation contains unaccounted failed forward attempts")
        fit_tokens = sum(row["input_token_visits"] for row in original["observer_counts"].values())
        if fit_tokens != FIT_TOKEN_VISITS:
            raise ValueError("original feature acquisition workload changed")
        # Preserve observations before attempting comparison with an external old result.
        per_example_sha = rt.save_npz(out / "PER_EXAMPLE_RESULTS.npz", **arrays)
        old = None
        comparison = {"available": False, "same_quality_grid_cost_comparison_eligible": False,
                      "reason": "Original four-arm results absent; no D/N comparison is made."}
        if all(old_arguments):
            old, comparison = read_original_comparison(args, context, results, arrays)
            if comparison["paired_per_example_difference_available"]:
                paired_name = "D_N_PAIRED_NLL.npz"
                paired_artifact = {"file": paired_name, "sha256": rt.save_npz(
                    out / paired_name, D_minus_N_nll=arrays["D_original_minus_N_adaptation_nll"],
                    row_ids=arrays["adaptation_row_ids"], labels=arrays["adaptation_labels"])}
        identity.check_parent()
        check_pins(context["pins"])
        if rt.verify_sources(args.original_source_freeze) != context["sources"]:
            raise ValueError("original environment/source changed during final evaluation")
        original_evaluation_tokens, cumulative_tokens, original_evaluation_loader = None, None, None
        if old is not None:
            original_evaluation_tokens = sum(row["input_token_visits"] for row in old["evaluation_observer_counts"].values())
            original_total = fit_tokens + original_evaluation_tokens
            if (old["scientific_input_token_visits"] != original_total
                or old["scientific_input_token_upper_bound"] != ORIGINAL_SCIENTIFIC_TOKEN_MAXIMUM
                or original_total > ORIGINAL_SCIENTIFIC_TOKEN_MAXIMUM):
                raise ValueError("original final scientific token accounting differs")
            cumulative_tokens = original_total + evaluation_tokens
            if cumulative_tokens > CUMULATIVE_TOKEN_MAXIMUM:
                raise ValueError("combined original and supplemental scientific budget exceeded")
            original_evaluation_loader = old["model"]["canonical_last_readout_parity"]["input_token_visits"]
            if original_evaluation_loader != 32 or old["loader_qualification_input_token_visits_separate"] != 64:
                raise ValueError("original loader accounting differs")
        original_fit_loader = original["model"]["canonical_last_readout_parity"]["input_token_visits"]
        calibration_loader = selection["loader_qualification_work"]["completed_probe_input_token_visits"]
        if original_fit_loader != 32 or calibration_loader != 32:
            raise ValueError("frozen fit or new calibration loader accounting differs")
        loader_cost = {
            "original_fit_completed_probe_tokens": original_fit_loader,
            "original_four_arm_evaluation_completed_probe_tokens": original_evaluation_loader,
            "new_calibration_completed_probe_tokens": calibration_loader,
            "new_two_arm_evaluation_completed_probe_tokens": loader["completed_probe_input_token_visits"],
            "known_completed_probe_token_total": (original_fit_loader + calibration_loader
                                                  + loader["completed_probe_input_token_visits"]
                                                  + (original_evaluation_loader or 0)),
            "original_evaluation_probe_unknown_when_original_result_not_supplied": old is None,
        }
        total = dict(start_record)
        total.update({
            "complete": True, "model": model_meta, "chosen": selection["chosen"],
            "original_chosen_preserved": original["chosen"], "results": results,
            "per_example_results_sha256": per_example_sha, "paired_D_N_artifact": paired_artifact,
            "all_heldout_examples_in_primary_metric": True,
            "heldout_targets_outside_writable_classes": int(np.sum(
                ~np.isin(test["adaptation"]["labels"], context["classes"]))),
            "N_retention_threshold_pass": retained(results["N"]),
            "N_observed_adaptation_benefit_threshold_pass": bool(
                retained(results["N"]) and results["N"]["adaptation"]["nll"]
                <= results["parent"]["adaptation"]["nll"] - .001),
            "D_N_comparison": comparison,
            "same_quality_grid_cost_comparison_eligible": comparison["same_quality_grid_cost_comparison_eligible"],
            "original_all_nine_B_converged_preserved": original["all_nine_B_converged"],
            "evaluation_observer_counts": observer.counts, "evaluation_attempted_work": observer.attempts,
            "scientific_input_token_visits_this_supplement": evaluation_tokens,
            "original_fit_scientific_input_token_visits": fit_tokens,
            "original_four_arm_evaluation_scientific_input_token_visits": original_evaluation_tokens,
            "cumulative_scientific_input_token_visits": cumulative_tokens,
            "loader_qualification_work_this_evaluation": loader,
            "loader_qualification_tokens_separate_from_scientific_budget": loader_cost,
            "final_arm_seconds": arm_costs,
            "newton_training_costs_preserved": selection["newton_training_costs_preserved"],
            "newton_independent_training_audit_costs_preserved": {
                key: selection["independent_training_audit_preserved"][key] for key in (
                    "audit_wall_seconds_separate_from_training", "audit_process_cpu_user_seconds",
                    "audit_process_cpu_system_seconds", "candidate_audit_evaluations",
                    "shared_zero_update_audit_evaluations", "cost_scope")},
            "newton_calibration_costs_preserved": {
                key: selection[key] for key in (
                    "total_newton_calibration_worker_seconds", "newton_calibration_candidate_seconds",
                    "shared_reconstruction_parent_oracle_and_cache_validation_seconds",
                    "shared_parent_oracle_objective_gradient_evaluations_separate", "head_readout_work")},
            "original_method_search_seconds_preserved": original["method_search_seconds"],
            "original_failed_B_search_seconds_preserved": original["method_search_seconds"]["B"],
            "original_common_feature_seconds_preserved": original["common_feature_seconds"],
            "original_common_statistics_seconds_preserved": original["common_statistics_seconds"],
            "original_total_fit_worker_seconds_preserved": original["total_fit_worker_seconds"],
            "original_total_four_arm_evaluation_seconds_preserved": (
                old["total_evaluation_worker_seconds"] if old is not None else None),
            "preparation_environment_transfer_and_wrapper_costs": "retained separately in original and supplemental execution receipts",
            "end_to_end_speed_advantage_asserted": False,
            "dependency_files_sha256": context["pins"],
            "total_newton_evaluation_worker_seconds": time.perf_counter() - started,
            "cost_scope": "All original failed B work remains; mixed Newton/HVP/line-search oracle counts are workload categories, not equal-cost CE evaluations.",
        })
        json_new(out / "NEWTON_FINAL_RESULTS.json", total)
        print({"newton_final_results_sha256": sha(out / "NEWTON_FINAL_RESULTS.json"),
               "additional_scientific_input_token_visits": evaluation_tokens,
               "D_N_same_quality_comparison_eligible": comparison["same_quality_grid_cost_comparison_eligible"]}, flush=True)
    except BaseException as error:
        if stage["created"]:
            unfinished = active_arm if active_arm not in completed_arms else None
            failure = {
                "profile": PROFILE, "complete": False,
                "failure": type(error).__name__ + ": " + str(error), "traceback": traceback.format_exc(),
                "newton_selection_sha256": args.newton_selection_sha256,
                "completed_arms": completed_arms, "arm_results_available": results,
                "completed_arm_seconds": arm_costs, "active_uncompleted_arm": unfinished,
                "active_arm_seconds_until_failure": time.perf_counter() - arm_started if unfinished is not None else None,
                "active_installation_record": active_installation if unfinished is not None else None,
                "per_example_results_sha256_if_completed": per_example_sha,
                "loader_qualification_work": loader, "test_acquisition_stage": stage,
                "completed_observer_work": observer.counts if observer is not None else {},
                "attempted_observer_work": observer.attempts if observer is not None else {},
                "failed_forward_partial_hardware_work_unknown_not_zero": True,
                "total_worker_seconds_until_failure": time.perf_counter() - started,
            }
            if identity is not None:
                try:
                    identity.check_parent()
                    failure["parent_restoration_verified"] = True
                except BaseException as restoration_error:
                    failure["parent_restoration_verified"] = False
                    failure["restoration_failure"] = repr(restoration_error)
            json_new(out / "NEWTON_EVALUATION_FAILED.json", failure)
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    add_base_arguments(parser)
    for name in ("newton-source", "newton-source-freeze", "newton-qualification",
                 "newton-qualification-sha256", "newton-training", "newton-training-sha256",
                 "newton-training-audit", "newton-training-audit-sha256",
                 "newton-selection", "newton-selection-sha256"):
        parser.add_argument("--" + name, required=True)
    for name in ("original-final-results", "original-final-results-sha256",
                 "original-per-example", "original-per-example-sha256"):
        parser.add_argument("--" + name)
    run(parser.parse_args())
