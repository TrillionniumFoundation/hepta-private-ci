"""One predeclared T8 online guard study; no work happens on import."""
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import resource
import statistics
import sys
import time

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
from t7.interior_worlds import catalog, worlds
from rules import run_fit, summarize, score, GUARDED_ARM
from guard_session import clocks, elapsed, durable_append, close_guard_state
from native_journal import JournaledNativeUpdates
from interval_model import fixed_checks as binary64_fixed_checks

BASELINE = "monotone_backtracking"
FIXED = "fixed_monotone_gate"
METHODS = [BASELINE, GUARDED_ARM, FIXED]
NUMERICAL_CANDIDATE_FIELDS = (
    "candidate_index", "step_q32", "next_step_q32", "parameters_q32",
    "candidate_parameters_q32", "next_parameters_q32", "raw_gradient",
    "normalization_scale", "normalized_direction", "reference_gradient",
    "gradient_dot_reference", "reference_dot_actual_candidate", "native_wrapper_input",
    "native_delta_q32", "training_before", "training_candidate", "observed_candidate_change",
    "accepted", "decision_reason", "accepted_state_change", "current_interval",
    "candidate_interval", "acceptance",
)


def save(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate(protocol):
    if protocol["id"] != "cells-ndu-T8-online-armijo-A-guard-20261227-v1":
        raise ValueError("Unexpected protocol identity")
    if protocol["replicate_seeds"] != list(range(278001, 278025)) or any(type(seed) is not int for seed in protocol["replicate_seeds"]):
        raise ValueError("Unexpected fresh predeclared seeds")
    if protocol["methods"] != METHODS:
        raise ValueError("Unexpected three arms")
    if protocol["family_catalog_order"] != {
        "absolute_center_numerators": [9, 27, 53], "signs": [-1, 1],
        "q_denominators": [64, 32], "gamma_binary64": [-0.125, -0.15],
        "nested_order": ["absolute_center_numerator", "sign", "q_denominator", "gamma"],
    }:
        raise ValueError("Unexpected complete catalog")
    fields = ["horizon", "training_worlds", "assessment_worlds", "max_candidate_proposals_per_fit",
              "initial_step_q32", "delta_bound_q32", "minimum_step_q32", "parameter_bound_q32",
              "maximum_native_calls", "training_seed_offset", "assessment_seed_offset",
              "center_denominator", "jitter_denominator", "gradient_absolute_limit"]
    expected = [10, 12, 32, 48, 134217728, 134217728, 1, 3865470566, 6912,
                19000000, 57000000, 128, 1024, 12]
    if any(type(protocol[name]) is not int for name in fields) or [protocol[name] for name in fields] != expected:
        raise ValueError("Unexpected model or candidate budget")
    if protocol["initial_parameters_q32"] != [0, 0] or any(type(x) is not int for x in protocol["initial_parameters_q32"]):
        raise ValueError("Unexpected exact initial state")
    if protocol["jitter_numerators"] != [-1, 0, 1]:
        raise ValueError("Unexpected three-point support")
    guard = protocol["guard"]
    if (guard["name"] != "whole_box_Armijo_A_only" or guard["precision_decimal_digits"] != 80
            or guard["maximum_guard_checks"] != 1152 or guard["maximum_unique_world_propagations"] != 72
            or guard["maximum_world_propagations_per_fit"] != 3
            or guard["maximum_second_AD_layers"] != 720 or guard["subintervals"] != 1
            or Fraction(guard["factor_numerator"], guard["factor_denominator"]) != Fraction(9, 16)
            or guard["historical_results_loaded"] is not False):
        raise ValueError("Unexpected online proof budget or rule")
    rule = protocol["adaptive_acceptance"]
    if (Fraction(rule["armijo_fraction_numerator"], rule["armijo_fraction_denominator"]) != Fraction(1, 4)
            or Fraction(rule["strict_improvement_floor_decimal"]) != Fraction(1, 10**12)):
        raise ValueError("Unexpected exact acceptance constants")
    if protocol["limits"] != {"address_space_bytes": 1073741824, "child_cpu_seconds": 240,
                              "child_wall_seconds": 300, "file_bytes": 33554432}:
        raise ValueError("Unexpected execution limits")
    if protocol["native_image_sha256"] != "89f1f72ae942c163dc481579fb56ccaf75512ae69a81641d7c512f514d27f099":
        raise ValueError("Unexpected actual native image")


def compare_paths(protocol, fits, curves):
    by_key = {(fit["seed"], fit["arm"]): fit for fit in fits}
    histories = {(seed, arm): [] for seed in protocol["replicate_seeds"] for arm in METHODS}
    for candidate in curves:
        histories[candidate["seed"], candidate["arm"]].append(candidate)
    results = []
    for seed in protocol["replicate_seeds"]:
        baseline, guarded = by_key[seed, BASELINE], by_key[seed, GUARDED_ARM]
        base_history, guard_history = histories[seed, BASELINE], histories[seed, GUARDED_ARM]
        base_accepts = [protocol["initial_parameters_q32"]] + [row["next_parameters_q32"] for row in base_history if row["accepted"]]
        guard_accepts = [protocol["initial_parameters_q32"]] + [row["next_parameters_q32"] for row in guard_history if row["accepted"]]
        prefix_equal = len(guard_history) <= len(base_history) and all(
            all(left[key] == right[key] for key in NUMERICAL_CANDIDATE_FIELDS)
            for left, right in zip(guard_history, base_history))
        suffix = base_history[len(guard_history):]
        true_stop = guarded["guard"]["true_stops"] == 1
        no_suffix_accepts = not any(row["accepted"] for row in suffix)
        suffix_same_state = all(row["parameters_q32"] == guarded["parameters_q32"]
                                and row["next_parameters_q32"] == guarded["parameters_q32"] for row in suffix)
        row = {"seed": seed, "same_final_q32": baseline["parameters_q32"] == guarded["parameters_q32"],
               "same_accepted_state_sequence": base_accepts == guard_accepts,
               "guard_candidates_identical_baseline_prefix": prefix_equal,
               "true_guard_stop": true_stop, "baseline_suffix_accepted": sum(row["accepted"] for row in suffix),
               "baseline_suffix_same_guard_endpoint": suffix_same_state,
               "baseline_native_calls": baseline["native_calls"], "guard_native_calls": guarded["native_calls"],
               "actual_native_calls_avoided": baseline["native_calls"] - guarded["native_calls"],
               "baseline_candidate_proposals": baseline["candidate_proposals"],
               "guard_candidate_proposals": guarded["candidate_proposals"],
               "baseline_stop_reason": baseline["stop_reason"], "guard_stop_reason": guarded["stop_reason"],
               "guard_parameters_q32": guarded["parameters_q32"],
               "baseline_parameters_q32": baseline["parameters_q32"]}
        row["all_primary_behavior_checks_pass"] = (
            row["same_final_q32"] and row["same_accepted_state_sequence"] and prefix_equal
            and (not true_stop or (no_suffix_accepts and suffix_same_state)))
        results.append(row)
    return {"families": results, "primary_behavior_passed_families": sum(r["all_primary_behavior_checks_pass"] for r in results),
            "true_guard_stop_families": sum(r["true_guard_stop"] for r in results),
            "all_families_retained": len(results) == 24,
            "actual_native_calls_avoided": sum(r["actual_native_calls_avoided"] for r in results),
            "comparison_fields": list(NUMERICAL_CANDIDATE_FIELDS)}


def main():
    protocol = json.loads((ROOT / "PROTOCOL.json").read_text())
    validate(protocol)
    output = Path.cwd() / "results"
    output.mkdir(exist_ok=False)
    process_start = clocks()
    common_costs = {}
    phase = clocks()
    save(output / "CHILD_ENVIRONMENT.json", {
        "python": sys.version,
        "launch_mode_label": os.environ.get("HEPTA_T8_LAUNCH_MODE", "direct-local-process"),
        "provider_identity_source": "External owned router lifecycle for cloud runs; label is not provider proof.",
        "limits": {name: list(resource.getrlimit(getattr(resource, name)))
                   for name in ("RLIMIT_CORE", "RLIMIT_CPU", "RLIMIT_AS", "RLIMIT_FSIZE")},
        "arithmetic_helper_preimported": "guard_curvature" in sys.modules,
    })
    if "guard_curvature" in sys.modules:
        raise RuntimeError("Online guard import cost would be outside its fit")
    save(output / "INTERVAL_CHECKS.json", binary64_fixed_checks())
    common_costs["environment_and_binary64_checks"] = elapsed(phase)
    phase = clocks()
    specs = catalog(protocol)
    training = {seed: worlds(spec, seed + protocol["training_seed_offset"],
                            protocol["training_worlds"], protocol)
                for seed, spec in specs.items()}
    save(output / "TRAINING_INPUTS.json", {"families": specs, "worlds": training,
                                         "same_catalog_fresh_draws": True, "unconditional_generation": True})
    common_costs["training_generation_and_persistence"] = elapsed(phase)
    phase = clocks()
    native_config = {"learning_rate_q32": protocol["initial_step_q32"],
                     "delta_bound_q32": protocol["delta_bound_q32"],
                     "gradient_absolute_limit": protocol["gradient_absolute_limit"],
                     "native_image_sha256": protocol["native_image_sha256"]}
    native = JournaledNativeUpdates(native_config, output / "NATIVE_CALLS.jsonl")
    common_costs["native_initialization"] = elapsed(phase)
    guard_state = {"output": output, "proofs": None, "checks": None}
    proof_budget = {"world_propagations": 0, "guard_checks": 0}
    fits, final_costs = [], []
    close_cost = None
    try:
        with (output / "CANDIDATE_CURVES.jsonl").open("x") as curves, (output / "FIT_RESULTS.jsonl").open("x") as completed, (output / "FIT_COSTS.jsonl").open("x") as cost_log:
            for index, seed in enumerate(protocol["replicate_seeds"]):
                offset = index % len(METHODS)
                for arm in METHODS[offset:] + METHODS[:offset]:
                    fit_start = clocks()
                    sequence_before = native.sequence
                    fitted = run_fit("constructed_interior_families", seed, arm, training[seed],
                                     protocol, native, curves, guard_state, proof_budget)
                    if fitted["arm"] != arm or fitted["seed"] != seed:
                        raise AssertionError("Algorithm/report arm identity mismatch")
                    fitted["algorithm_rule"] = BASELINE if arm == GUARDED_ARM else arm
                    fitted["native_sequence_start"] = sequence_before + 1
                    fitted["native_sequence_end"] = native.sequence
                    fitted["native_range_empty"] = native.sequence == sequence_before
                    if native.sequence - sequence_before != fitted["native_calls"]:
                        raise AssertionError("Fit/native report mapping differs")
                    curves.flush()
                    os.fsync(curves.fileno())
                    native.stream.flush()
                    os.fsync(native.stream.fileno())
                    if arm == GUARDED_ARM:
                        for name in ("proofs", "checks"):
                            guard_state[name].flush()
                            os.fsync(guard_state[name].fileno())
                    durable_append(completed, fitted)
                    durable_cost = elapsed(fit_start)
                    cost_row = {"seed": seed, "arm": arm, "algorithm_rule": fitted["algorithm_rule"],
                                "native_sequence_start": fitted["native_sequence_start"],
                                "native_sequence_end": fitted["native_sequence_end"],
                                "native_calls": fitted["native_calls"],
                                "through_fit_summary_fsync": durable_cost,
                                "engine_cpu_seconds": fitted["training_cpu_seconds_including_all_diagnostics"],
                                "engine_wall_seconds": fitted["training_wall_seconds_including_all_diagnostics"],
                                "scope": "Outer measured fit plus all associated log/summary fsync; own cost record IO follows."}
                    cost_start = clocks()
                    durable_append(cost_log, cost_row)
                    cost_record_io = elapsed(cost_start)
                    complete_cost = elapsed(fit_start)
                    final_costs.append({**cost_row, "cost_record_io": cost_record_io,
                                        "complete_fit_through_cost_record_fsync": complete_cost})
                    fits.append(fitted)
            expected = {(seed, arm) for seed in protocol["replicate_seeds"] for arm in METHODS}
            if len(fits) != 72 or {(f["seed"], f["arm"]) for f in fits} != expected:
                raise AssertionError("All72 exact seed/arm fits must complete")
            if native.calls > protocol["maximum_native_calls"] or native.calls != sum(f["native_calls"] for f in fits):
                raise AssertionError("Actual native accounting differs")
            phase = clocks()
            save(output / "FIT_RESULTS.json", fits)
            save(output / "FIT_COSTS_FINAL.json", final_costs)
            save(output / "NATIVE_RECEIPT.json", native.receipt())
            common_costs["final_fit_cost_and_receipt_files"] = elapsed(phase)
    finally:
        close_cost = close_guard_state(guard_state)
        native.close()
    common_costs["guard_final_close_attributed_to_guard"] = close_cost
    phase = clocks()
    curves = [json.loads(line) for line in (output / "CANDIDATE_CURVES.jsonl").read_text().splitlines()]
    comparison = compare_paths(protocol, fits, curves)
    save(output / "TRAINING_PATH_COMPARISON.json", comparison)
    common_costs["postfit_path_comparison_and_persistence"] = elapsed(phase)
    barrier_files = (
        "TRAINING_INPUTS.json", "FIT_RESULTS.json", "FIT_RESULTS.jsonl",
        "FIT_COSTS.jsonl", "FIT_COSTS_FINAL.json", "NATIVE_RECEIPT.json",
        "CANDIDATE_CURVES.jsonl", "NATIVE_CALLS.jsonl",
        "CURVATURE_PROOFS.jsonl", "GUARD_CHECKS.jsonl", "TRAINING_PATH_COMPARISON.json")
    phase = clocks()
    if (output / "ASSESSMENT_INPUTS.json").exists():
        raise AssertionError("Assessment already exists before the fit barrier")
    save(output / "PREASSESSMENT_BARRIER.json", {
        "completed_fits": len(fits), "expected_fits": 72,
        "exact_seed_arm_coverage": [[seed, arm] for seed, arm in sorted(expected)],
        "files": {name: digest(output / name) for name in barrier_files},
        "proof_budget_actual": proof_budget,
        "assessment_generated": False, "all_fit_paths_retained_regardless_of_outcome": True,
    })
    common_costs["preassessment_barrier"] = elapsed(phase)
    # This is the first call that creates any assessment world.
    phase = clocks()
    assessment = {seed: worlds(spec, seed + protocol["assessment_seed_offset"],
                              protocol["assessment_worlds"], protocol)
                  for seed, spec in specs.items()}
    save(output / "ASSESSMENT_INPUTS.json", assessment)
    common_costs["assessment_generation_and_persistence"] = elapsed(phase)
    summarize_result(protocol, output, specs, fits, final_costs, comparison, assessment,
                     proof_budget, common_costs, process_start)


def summarize_result(protocol, output, specs, fits, final_costs, comparison, assessment,
                     proof_budget, common_costs, process_start):
    phase = clocks()
    by_key = {(row["seed"], row["arm"]): row for row in fits}
    cost_by_key = {(row["seed"], row["arm"]): row for row in final_costs}
    comparison_by_seed = {row["seed"]: row for row in comparison["families"]}
    families = []
    for seed in protocol["replicate_seeds"]:
        initial = score([0, 0], assessment[seed], protocol["horizon"])
        row = {"seed": seed, "catalog": specs[seed], "initial_assessment_ndu": initial,
               "primary_behavior": comparison_by_seed[seed], "arms": {}}
        for arm in METHODS:
            fitted = by_key[seed, arm]
            value = score(fitted["parameters_q32"], assessment[seed], protocol["horizon"])
            row["arms"][arm] = {"assessment_ndu": value, "assessment_gain": value - initial,
                               "final_q32": fitted["parameters_q32"],
                               "actual_native_calls": fitted["native_calls"],
                               "complete_fit_cost": cost_by_key[seed, arm]["complete_fit_through_cost_record_fsync"]}
        row["guard_minus_baseline_assessment"] = row["arms"][GUARDED_ARM]["assessment_ndu"] - row["arms"][BASELINE]["assessment_ndu"]
        row["guard_minus_fixed_gate_assessment"] = row["arms"][GUARDED_ARM]["assessment_ndu"] - row["arms"][FIXED]["assessment_ndu"]
        row["guard_minus_baseline_cost"] = {
            clock: row["arms"][GUARDED_ARM]["complete_fit_cost"][clock] - row["arms"][BASELINE]["complete_fit_cost"][clock]
            for clock in ("cpu_seconds", "wall_seconds")}
        families.append(row)
    summaries = {}
    for arm in METHODS:
        selected = [fit for fit in fits if fit["arm"] == arm]
        gains = [row["arms"][arm]["assessment_gain"] for row in families]
        costs = {clock: sum(cost_by_key[seed, arm]["complete_fit_through_cost_record_fsync"][clock]
                            for seed in protocol["replicate_seeds"])
                 for clock in ("cpu_seconds", "wall_seconds")}
        close = common_costs["guard_final_close_attributed_to_guard"] if arm == GUARDED_ARM else {"cpu_seconds": 0.0, "wall_seconds": 0.0}
        summaries[arm] = {**summarize(selected), "complete_fits_cost": costs,
                          "guard_final_close_cost": close,
                          "measured_arm_cost_including_guard_close": {clock: costs[clock] + close[clock] for clock in costs},
                          "mean_assessment_ndu": statistics.mean(row["arms"][arm]["assessment_ndu"] for row in families),
                          "mean_assessment_gain": statistics.mean(gains), "worst_assessment_gain": min(gains),
                          "improved_families": sum(g > 0 for g in gains), "worsened_families": sum(g < 0 for g in gains),
                          "equal_families": sum(g == 0 for g in gains)}
    common_costs["assessment_scoring_and_summary_construction_before_save"] = elapsed(phase)
    result = {"schema": "hepta.cell.ndu-T8-results.v1", "protocol": protocol["id"], "scope": protocol["scope"],
              "status": "completed_all_primary_behavior_checks" if comparison["primary_behavior_passed_families"] == 24 else "completed_with_primary_behavior_failures",
              "families": families, "arms": summaries, "primary_comparison": comparison,
              "proof_budget_actual": proof_budget, "common_costs": common_costs,
              "native": json.loads((output / "NATIVE_RECEIPT.json").read_text()),
              "maximum_native_calls": protocol["maximum_native_calls"],
              "all_fits_completed_before_assessment_generation": True,
              "additional_assessment_world_scores": 24 * 32 * 4,
              "child_cost_before_result_persistence": elapsed(process_start),
              "complete_process_cost_source": "External supervisor through child exit; includes this report and subsequent IO.",
              "independent_data_custody": False, "true_model_known": True,
              "same_catalog_fresh_draws": True, "posterior_savings_reported_as_measured": False,
              **protocol["production_claims"]}
    save(output / "RESULT.json", result)
    print(json.dumps({"status": result["status"], "primary_behavior_passed_families": comparison["primary_behavior_passed_families"],
                      "true_guard_stop_families": comparison["true_guard_stop_families"],
                      "actual_native_calls_avoided": comparison["actual_native_calls_avoided"],
                      "arms": {arm: {"native_calls": summaries[arm]["native_calls"],
                                     "measured_cost": summaries[arm]["measured_arm_cost_including_guard_close"]}
                               for arm in METHODS}}, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
