"""Read-only accounting review of the frozen full-parameter inverse JSON.

No model, NumPy archive, scientific module, remote process, or training is run.
The JSON on stdout is a consistency review, not independent tensor readback.
"""

import argparse
from decimal import Decimal, localcontext
import hashlib
import json
import math
from pathlib import Path
import re
import sys


BUNDLE = Path(__file__).resolve().parent
MANIFEST_SHA = "73b9b18072c755c39c5ec501aaadbccf1f1c88953821c4dbc9e567dbcaa33f9f"
PROTOCOL_SHA = "be4b483efe384abbb07a9c3698aa38b7816aa5ec4e06777fad7682423d29265f"


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key: " + key)
        result[key] = value
    return result


def reject_constant(value):
    raise ValueError("nonfinite JSON constant: " + value)


def read_json(path, expected_sha=None):
    path = Path(path)
    if not path.is_file() or path.stat().st_size > 64 * 1024 * 1024:
        raise ValueError("JSON must be a file of at most 64 MiB")
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if expected_sha is not None and digest != expected_sha:
        raise ValueError("external SHA mismatch: " + path.name)
    value = json.loads(data, object_pairs_hook=unique_object, parse_constant=reject_constant)
    stack = [value]
    while stack:
        item = stack.pop()
        if isinstance(item, dict):
            stack.extend(item.values())
        elif isinstance(item, list):
            stack.extend(item)
        elif isinstance(item, float) and not math.isfinite(item):
            raise ValueError("nonfinite JSON number")
    return value, {"filename": path.name, "bytes": len(data), "sha256": digest}


def near(a, b, relative=1e-9, absolute=1e-12):
    if isinstance(a, list) or isinstance(b, list):
        return isinstance(a, list) and isinstance(b, list) and len(a) == len(b) and all(
            near(x, y, relative, absolute) for x, y in zip(a, b))
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    return math.isclose(float(a), float(b), rel_tol=relative, abs_tol=absolute)


def vector(value):
    if not isinstance(value, list) or len(value) != 2 or any(type(x) not in (int, float) for x in value):
        raise ValueError("expected a two-component finite numeric vector")
    return [float(x) for x in value]


def norm(value):
    return math.sqrt(math.fsum(x * x for x in value))


def subtract(a, b):
    return [x - y for x, y in zip(a, b)]


def matrix_vector(matrix, value):
    return [math.fsum(a * b for a, b in zip(row, value)) for row in matrix]


def spectrum(matrix):
    with localcontext() as context:
        context.prec = 80
        a, b, d = (Decimal.from_float(float(x)) for x in (matrix[0][0], matrix[0][1], matrix[1][1]))
        center = (a + d) / 2
        radius = (((a - d) / 2) ** 2 + b * b).sqrt()
        return [float(center - radius), float(center + radius)]


def review(result, protocol, manifest, launch=None, admission=None, admission_sha=None, outer=None, result_identity=None):
    checks = []

    def check(name, okay, observed=None):
        item = {"check": name, "passed": bool(okay)}
        if not okay:
            item["observed"] = observed
        checks.append(item)

    experiment = result["experiment"]
    state = experiment["state_identity"]
    parameters = experiment["per_parameter_gram"]
    names = [item["name"] for item in parameters]
    elements = sum(item["parameter_elements"] for item in parameters)
    gram = [vector(row) for row in experiment["gram"]]
    parent = vector(experiment["parent_log_probs"])
    counts = experiment["counts"]
    check("protocol_and_frozen_manifest", result["protocol_id"] == protocol["id"] and result["source_manifest_sha256"] == MANIFEST_SHA)
    check("both_procedures_complete", result["complete"] is True and experiment["complete"] is True)
    check("full_parent_state_restored", result["parent_parameters_and_buffers_restored"] is True and experiment["full_parent_state_restored"] is True)
    for key in ("model_files_modified", "final_data_loaded", "fresh_holdout_claim", "historical_weight_recovery_claim",
                "global_optimum_claim", "uniform_hessian_or_jacobian_error_bound_claim", "decentralized_speedup_claim",
                "standard_multistep_backprop_training_speed_comparison", "historical_runtime_qualification_transferred"):
        check("scope/" + key, result[key] is False)
    check("fixed_rows", experiment["observation_rows"] == [0, 1] and experiment["protection_rows"] == list(range(16)))
    check("complete_parameter_count", len(set(names)) == len(names) == state["canonical_parameter_tensors"] and elements == state["canonical_parameter_elements"])
    check("parameter_shapes", all(math.prod(item["shape"]) == item["parameter_elements"] for item in parameters))
    check("aliases_cover_coordinates", set(state["aliases"]["parameter"].values()) == set(names)
          and len(set(state["aliases"]["buffer"].values())) == state["buffer_tensors"])
    check("F32_parent_and_two_F64_J_rows", state["parent_parameter_bytes"] == 4 * elements and experiment["F64_jacobian_bytes"] == 16 * elements)
    check("snapshot_bytes", experiment["parent_snapshot_bytes"] == state["parent_parameter_bytes"] + state["parent_buffer_bytes"])
    artifacts = experiment["jacobian_artifacts"]
    check("all_J_blocks_reported_readback", [a["name"] for a in artifacts] == names and all(a["exact_readback_verified"] is True for a in artifacts))
    check("J_block_shapes_and_array_hashes", all(a["shape"] == [2] + p["shape"] and a["array_sha256"] == p["jacobian_sha256"] for a, p in zip(artifacts, parameters)))
    check("parent_artifact_reported_readback", experiment["parent_artifact"]["exact_readback_verified"] is True)
    recomputed_gram = [[math.fsum(p["gram_contribution"][i][j] for p in parameters) for j in range(2)] for i in range(2)]
    check("Gram_sum_and_symmetry", gram[0][1] == gram[1][0] and near(gram, recomputed_gram))
    eigenvalues = spectrum(gram)
    rank_threshold = protocol["rank_relative_tolerance"] * max(0.0, eigenvalues[-1])
    rank = sum(x > rank_threshold for x in eigenvalues)
    condition = eigenvalues[-1] / eigenvalues[0] if eigenvalues[0] > 0 else None
    admitted = rank == 2 and condition is not None and condition <= protocol["condition_limit"]
    decision = experiment["gram_admission"]
    check("Gram_eigenvalues", near(decision["eigenvalues"], eigenvalues))
    check("registered_Gram_thresholds", decision["rank_relative_tolerance"] == protocol["rank_relative_tolerance"] and decision["condition_limit"] == protocol["condition_limit"])
    check("Gram_rank_condition_admission", decision["numerical_rank"] == rank and decision["admitted"] is admitted
          and near(decision["rank_threshold"], rank_threshold)
          and (decision["condition_number"] is condition if condition is None else near(decision["condition_number"], condition)))
    autograd = counts["autograd"]
    check("two_full_VJPs", autograd["calls_started"] == autograd["calls_completed"] == 2 and autograd["parameter_blocks_requested"] == 2 * len(names))
    lookup = {p["name"]: p for p in parameters}
    check("unused_gradient_slots_explicit_zero", all(x["output_row"] in (0, 1) and x["name"] in lookup
          and lookup[x["name"]]["nonzero_gradient_elements"][x["output_row"]] == 0 for x in autograd["unused_blocks_materialized_as_zero"]))
    check("gradient_counts_bounded", all(len(p["nonzero_gradient_elements"]) == 2 and all(type(n) is int and 0 <= n <= p["parameter_elements"] for n in p["nonzero_gradient_elements"]) for p in parameters))
    identities = result["input_and_source_identities"]
    identity_hashes = {v["sha256"] for v in identities.values()}
    expected_hashes = set(manifest["files"].values()) | {MANIFEST_SHA, result["external_source_admission_sha256"],
        protocol["model_sha256"], protocol["config_sha256"], protocol["input_manifest_sha256"]}
    expected_hashes.update(v["sha256"] for v in protocol["calibration_splits"].values())
    check("registered_sources_and_inputs_present", expected_hashes <= identity_hashes)
    check("only_two_calibration_npz_inputs", {Path(k).name for k in identities if k.lower().endswith(".npz")} == {"adaptation_calibration.npz", "protection_calibration.npz"})
    check("pinned_model_and_runtime", result["model"]["stored_model_sha256"] == protocol["model_sha256"]
          and result["environment"]["torch"] == protocol["required_torch"] and result["model"]["transformers"] == protocol["required_transformers"]
          and result["environment"]["threads"] == 4 and result["model"]["head_shape"] == [50304, 128])
    arm_names = [a["name"] + "__" + method for a in protocol["arms"] for method in protocol["methods"]]
    check("six_preregistered_arms_present", set(experiment["arms"]) == set(arm_names))
    summaries, evaluated, expected_stages = [], [], {"parent_protection_forward": (16, False), "full_parameter_jacobian": (2, True)}
    for registered in protocol["arms"]:
        epsilon = registered["epsilon"]
        requested = [epsilon, epsilon]
        target = [x + epsilon for x in parent]
        target_valid = all(math.isfinite(x) and x < 0 for x in target)
        for method in protocol["methods"]:
            name = registered["name"] + "__" + method
            arm = experiment["arms"][name]
            prefix = name + "/"
            check(prefix + "fixed_target", arm["method"] == method and arm["epsilon"] == epsilon
                  and arm["requested_change"] == registered["r"] == requested
                  and near(arm["target_admission"]["target"], target)
                  and arm["target_admission"]["admitted"] is target_valid)
            kr = matrix_vector(gram, requested)
            numerator = math.fsum(x * y for x, y in zip(requested, kr))
            denominator = math.fsum(x * x for x in kr)
            method_valid = admitted if method == "inverse" else denominator > 0 and numerator >= 0
            check(prefix + "registered_admission", arm["gram_admission"] == decision
                  and arm["method_admission"]["admitted"] is method_valid
                  and arm["evaluated"] is (target_valid and method_valid))
            if not arm["evaluated"]:
                check(prefix + "rejection_not_replaced", arm["status"] == "not_admitted" and "installation" not in arm)
                summaries.append({"name": name, "evaluated": False, "target_admission": arm["target_admission"], "method_admission": arm["method_admission"]})
                continue
            evaluated.append(name)
            expected_stages[name + "/observation_forward"] = (2, False)
            expected_stages[name + "/protection_forward"] = (16, False)
            coefficients = vector(arm["coefficients"])
            prediction = matrix_vector(gram, coefficients)
            coefficient_residual = subtract(prediction, requested)
            check(prefix + "Gram_prediction_residual", near(arm["gram_prediction_residual"], coefficient_residual))
            if method == "inverse":
                arithmetic_scale = norm([x for row in gram for x in row]) * norm(coefficients) + norm(requested)
                check(prefix + "inverse_linear_equation", norm(coefficient_residual) <= 256 * sys.float_info.epsilon * arithmetic_scale)
                check(prefix + "one_linear_solve", arm["method_admission"]["two_by_two_linear_solves"] == 1)
            else:
                scale = numerator / denominator
                check(prefix + "gradient_ray_scale", near(coefficients, [scale * x for x in requested])
                      and near(arm["method_admission"]["scale"], scale, absolute=1e-24)
                      and near(arm["method_admission"]["scale_numerator"], numerator)
                      and near(arm["method_admission"]["scale_denominator"], denominator)
                      and arm["method_admission"]["two_by_two_linear_solves"] == 0)
            installation = arm["installation"]
            summary = installation["summary"]
            blocks = summary["per_parameter"]
            check(prefix + "same_parent_and_restoration", arm["parent_log_probs"] == parent
                  and arm["parent_restoration_verified"] is True and installation["restoration_verified"] is True
                  and installation["arm"] == name and installation["status"] == "installed")
            check(prefix + "all_parameter_words_read_back", [x["name"] for x in blocks] == names
                  and all(x["exact_word_readback_verified"] is True for x in blocks)
                  and summary["elements"] == elements and summary["parameter_tensors"] == len(names))
            count_keys = ("elements", "changed_storage_words", "changed_numeric_elements")
            check(prefix + "installation_counts", all(summary[k] == sum(x[k] for x in blocks) for k in count_keys)
                  and summary["changed_parameter_tensors"] == sum(x["changed_storage_words"] > 0 for x in blocks)
                  and all(0 <= x["changed_numeric_elements"] <= x["changed_storage_words"] <= x["elements"] for x in blocks)
                  and summary["backbone_changed_storage_words"] == sum(x["changed_storage_words"] for x in blocks if x["name"] != "embed_out.weight")
                  and summary["head_changed_storage_words"] == sum(x["changed_storage_words"] for x in blocks if x["name"] == "embed_out.weight"))
            squared_keys = ("ideal_norm_squared", "effective_norm_squared", "installation_error_norm_squared")
            check(prefix + "parameter_norm_accounting", all(near(summary[k], math.fsum(x[k] for x in blocks), absolute=1e-24) for k in squared_keys)
                  and all(near(summary[k[:-8]], math.sqrt(summary[k]), absolute=1e-24) for k in squared_keys)
                  and near(summary["ideal_norm_squared"], math.fsum(x * y for x, y in zip(coefficients, prediction)), absolute=1e-24)
                  and summary["maximum_installation_error"] == max(x["maximum_installation_error"] for x in blocks))
            linear_keys = ("ideal_linear_change", "effective_linear_change", "installation_linear_error")
            check(prefix + "linear_block_aggregation", all(near(summary[k], [math.fsum(x[k][i] for x in blocks) for i in range(2)]) for k in linear_keys)
                  and near(summary["ideal_linear_change"], prediction)
                  and near(subtract(summary["effective_linear_change"], summary["ideal_linear_change"]), summary["installation_linear_error"]))
            actual = vector(arm["actual_log_probs"])
            change = subtract(actual, parent)
            ideal = vector(summary["ideal_linear_change"])
            effective = vector(summary["effective_linear_change"])
            errors = {"actual_change": change, "requested_change": requested,
                "linear_fit_error": subtract(ideal, requested),
                "installation_linear_error": vector(summary["installation_linear_error"]),
                "measured_remainder_after_effective_linear_prediction": subtract(change, effective),
                "actual_target_residual": subtract(change, requested)}
            diagnostic = arm["diagnostics"]
            check(prefix + "residual_vectors_and_norms", all(near(diagnostic[k], v) and near(diagnostic["norms"][k], norm(v)) for k, v in errors.items()))
            check(prefix + "predictions", near(diagnostic["ideal_linear_prediction"], [p + d for p, d in zip(parent, ideal)])
                  and near(diagnostic["effective_linear_prediction"], [p + d for p, d in zip(parent, effective)]))
            three_terms = [errors[k] for k in ("linear_fit_error", "installation_linear_error", "measured_remainder_after_effective_linear_prediction")]
            decomposition_error = norm(subtract(errors["actual_target_residual"], [sum(v[i] for v in three_terms) for i in range(2)]))
            check(prefix + "three_term_decomposition", near(diagnostic["decomposition_roundoff_norm"], decomposition_error)
                  and decomposition_error <= 256 * sys.float_info.epsilon * max(1.0, norm(parent)))
            check(prefix + "no_uniform_error_bound_claim", diagnostic["uniform_hessian_or_jacobian_error_bound_claim"] is False)
            panel = arm["protection"]
            check(prefix + "fixed_exposed_protection_panel", panel["rows"] == 16 and panel["full_vocabulary"] == 50304
                  and panel["fresh_holdout_claim"] is False and panel["labels_source"] == "previously exposed calibration"
                  and 0 <= panel["top1_changes"] <= 16 and 0 <= panel["top1_accuracy"] <= 1
                  and near(panel["nll_change"], panel["nll"] - experiment["parent_protection"]["nll"]))
            check(prefix + "artifact_reported_readback", arm["artifact"]["exact_readback_verified"] is True)
            check(prefix + "nonnegative_arm_cost", all(arm[k] >= 0 and 0 <= arm["coefficient_cost"][k] <= arm[k] for k in ("wall_seconds", "cpu_seconds")))
            summaries.append({"name": name, "epsilon": epsilon, "method": method, "evaluated": True,
                "parent_log_probs": parent, "actual_log_probs": actual, "actual_change": change,
                "actual_target_residual": errors["actual_target_residual"],
                "actual_residual_norm": norm(errors["actual_target_residual"]),
                "relative_residual_norm": norm(errors["actual_target_residual"]) / norm(requested),
                "linear_fit_error_norm": norm(errors["linear_fit_error"]),
                "installation_linear_error_norm": norm(errors["installation_linear_error"]),
                "actual_forward_minus_effective_linear_norm": norm(errors["measured_remainder_after_effective_linear_prediction"]),
                "decomposition_roundoff_norm_recomputed": decomposition_error,
                "installation": {k: v for k, v in summary.items() if k != "per_parameter"},
                "protection": panel, "wall_seconds": arm["wall_seconds"], "cpu_seconds": arm["cpu_seconds"],
                "coefficient_cost": arm["coefficient_cost"]})
    check("all_arms_flag_matches_records", experiment["all_registered_arms_evaluated"] is (len(evaluated) == 6))
    stages = counts["forward_stages"]
    check("registered_forward_stage_set", set(stages) == set(expected_stages))
    check("each_forward_started_and_completed_once", all(stages[n]["calls_started"] == stages[n]["calls_completed"] == 1
          and stages[n]["prompts_started"] == rows and stages[n]["input_token_visits_started"] == rows * 128
          and stages[n]["autograd_graph"] is graph for n, (rows, graph) in expected_stages.items()))
    total_keys = ("calls_started", "calls_completed", "prompts_started", "input_token_visits_started")
    totals = {k: sum(s[k] for s in stages.values()) for k in total_keys}
    expected_totals = {"calls_started": 2 + 2 * len(evaluated), "calls_completed": 2 + 2 * len(evaluated),
                       "prompts_started": 18 * (1 + len(evaluated)), "input_token_visits_started": 2304 * (1 + len(evaluated))}
    check("actual_totals_match_stages_and_accepted_arms", totals == counts["probe_forward_totals"] == expected_totals)
    check("loader_probe_count_separate", counts["loader_probe"]["backbone_calls"] == 2 and counts["loader_probe"]["input_token_visits"] == 32)
    reasons = ["after_parent_protection", "after_full_parameter_jacobian"] + ["after_arm:" + n for n in evaluated] + ["outer_probe_finally"]
    restores = state["restorations"]
    check("complete_restoration_sequence", [x["reason"] for x in restores] == reasons
          and all(x["verified"] is True and x["errors"] == [] and x["full_parameter_buffer_sha256"] == state["full_parameter_buffer_sha256"] for x in restores)
          and re.fullmatch(r"[0-9a-f]{64}", state["full_parameter_buffer_sha256"]) is not None)
    check("same_six_installation_records", state["installations"] == [experiment["arms"][n]["installation"] for n in evaluated])
    parent_panel = experiment["parent_protection"]
    check("parent_protection_scope", parent_panel["rows"] == 16 and parent_panel["full_vocabulary"] == 50304 and parent_panel["fresh_holdout_claim"] is False)
    check("cost_scope_and_order", all(result["cost"][k] >= experiment[k] >= math.fsum(a[k] for a in experiment["arms"].values() if a["evaluated"]) for k in ("wall_seconds", "cpu_seconds")))
    check("admitted_input_byte_accounting", result["cost"]["admitted_file_bytes"] == sum(x["bytes"] for x in identities.values()))
    if launch is not None:
        check("launcher_success_and_identity", launch["child_returncode"] == 0 and launch["source_manifest_sha256"] == MANIFEST_SHA
              and launch["source_admission_sha256"] == result["external_source_admission_sha256"])
        check("launcher_wall_encloses_child_scope", launch["wall_seconds"] >= result["cost"]["wall_seconds"])
    if admission is not None:
        check("external_source_admission_identity", admission_sha == result["external_source_admission_sha256"]
              and admission["schema"] == "pft.full-parameter-inverse.source-admission.v1"
              and admission["manifest_sha256"] == MANIFEST_SHA and admission["verification_before_ml_interpreter_start"] is True
              and set(admission["files"]) == set(manifest["files"])
              and all(admission["files"][k]["sha256"] == h for k, h in manifest["files"].items()))
    outer_cost = None
    if outer is not None:
        execution = outer["execution"]
        check("outer_result_identity", outer["schema"] == "pft.full-parameter-inverse.outer-supervision.v1"
              and outer["result_sha256"] == result_identity["sha256"] and outer["result_bytes"] == result_identity["bytes"])
        check("outer_success_and_owned_group_stop", outer["complete"] is True
              and outer["all_registered_arms_evaluated"] is experiment["all_registered_arms_evaluated"]
              and execution["state"] == "succeeded" and execution["returncode"] == 0 and execution["owned_process_group_stopped"] is True
              and outer["automatic_retry"] is False and outer["signal_received"] is None)
        check("outer_exact_scientific_sources", outer["source_freeze_sha256"] == MANIFEST_SHA
              and outer["source_checked_before_ml_launch"] is True and set(outer["source_files"]) == set(manifest["files"])
              and all(outer["source_files"][k]["sha256"] == h for k, h in manifest["files"].items()))
        check("nested_outer_wall_order", outer["wall_seconds"] >= execution["wall_seconds"] >= result["cost"]["wall_seconds"])
        outer_cost = {"outer_wall_seconds": outer["wall_seconds"], "supervised_wall_seconds": execution["wall_seconds"],
            "wait4_cpu_user_seconds": execution["wait4_cpu_user_seconds"], "wait4_cpu_system_seconds": execution["wait4_cpu_system_seconds"],
            "wait4_cpu_total_seconds": execution["wait4_cpu_user_seconds"] + execution["wait4_cpu_system_seconds"],
            "wait4_peak_rss_bytes": execution["wait4_peak_rss_bytes"], "sampled_group_rss_peak_bytes": execution["sampled_group_rss_peak_bytes"],
            "sampled_group_rss_scope": execution["sampled_group_rss_scope"], "supervisor_cpu_seconds": outer["supervisor_cpu_seconds"]}
    failed = [x for x in checks if not x["passed"]]
    return {"schema": "pft.full-parameter-inverse.independent-json-review.v1",
        "review_status": "record_consistent" if not failed else "record_inconsistency",
        "checks_count": len(checks), "failed_checks": failed, "checks": checks,
        "protocol_id": protocol["id"], "evaluated_arms": len(evaluated), "all_registered_arms_evaluated": len(evaluated) == 6,
        "parameter_field": {k: state[k] for k in ("canonical_parameter_tensors", "canonical_parameter_elements", "buffer_tensors", "parent_parameter_bytes", "parent_buffer_bytes", "full_parameter_buffer_sha256")},
        "F64_jacobian_bytes": experiment["F64_jacobian_bytes"], "parent_snapshot_bytes": experiment["parent_snapshot_bytes"],
        "gram": gram, "recomputed_eigenvalues": eigenvalues, "recomputed_rank": rank,
        "recomputed_condition": condition, "registered_gram_admission": decision,
        "parent_log_probs": parent, "parent_protection": parent_panel, "arms": summaries,
        "actual_counts": totals, "autograd": autograd, "loader_probe_separate": counts["loader_probe"],
        "restoration_count": len(restores), "recorded_full_state_restored": experiment["full_parent_state_restored"],
        "cost": result["cost"], "probe_cost": {k: experiment[k] for k in ("wall_seconds", "cpu_seconds")},
        "forward_stage_cost_sum": {k: math.fsum(s[k] for s in stages.values()) for k in ("wall_seconds", "cpu_seconds")},
        "launcher_receipt_observed": launch is not None, "source_admission_receipt_observed": admission is not None,
        "outer_receipt_observed": outer is not None, "outer_cost": outer_cost,
        "launcher_cost": None if launch is None else {"wall_seconds": launch["wall_seconds"], "scope": launch.get("scope")},
        "execution_mode_caveat": {"parent_observation_with_autograd_graph": True,
            "candidate_observations_inference_mode": True, "all_model_modules_in_evaluation_mode_by_frozen_source": True,
            "same_parent_same_rows_zero_step_inference_control_in_original_protocol": False,
            "measured_remainder_includes_nonlinearity_derivative_error_and_execution_numerics": True,
            "measured_quotient_is_not_a_uniform_Hessian_bound": True},
        "review_limits": ["No model rerun or raw tensor/Jacobian/NPZ artifact reacquisition; readback flags are frozen-runner reports.",
            "Numeric crosschecks audit serialization and accounting, not rigorous floating-point enclosures or new admission gates.",
            "All canonical parameters are covered; not every coordinate must numerically change after F32 storage.",
            "Six fixed arms are reported; no winner selection, fresh holdout, global weight recovery, or training-speed conclusion.",
            "All clocks describe nested scopes; do not sum arm, probe, child, and launcher times."]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("result", help="explicit FULL_PARAMETER_INVERSE_RESULT.json path")
    parser.add_argument("--expected-sha256", help="independently obtained original-result digest")
    parser.add_argument("--launch-result", help="optional original launch_registered.py LAUNCH_RESULT.json")
    parser.add_argument("--source-admission", help="optional original SOURCE_ADMISSION.json")
    parser.add_argument("--outer-result", help="optional original outer-supervision receipt")
    args = parser.parse_args()
    try:
        result, result_identity = read_json(args.result, args.expected_sha256)
        protocol, _ = read_json(BUNDLE / "PROTOCOL.json", PROTOCOL_SHA)
        manifest, _ = read_json(BUNDLE / "SOURCE_FREEZE.json", MANIFEST_SHA)
        if not all(hashlib.sha256((BUNDLE / name).read_bytes()).hexdigest() == expected for name, expected in manifest["files"].items()):
            raise ValueError("reviewed local frozen source bytes changed")
        launch = read_json(args.launch_result)[0] if args.launch_result else None
        admission, admission_identity = read_json(args.source_admission) if args.source_admission else (None, None)
        outer, outer_identity = read_json(args.outer_result) if args.outer_result else (None, None)
        summary = review(result, protocol, manifest, launch, admission, None if admission_identity is None else admission_identity["sha256"], outer, result_identity)
        summary["input_result"] = result_identity
        summary["input_outer_receipt"] = outer_identity
        summary["external_result_digest_checked"] = args.expected_sha256 is not None
        summary["review_script_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
        summary["frozen_scientific_source_manifest_sha256"] = MANIFEST_SHA
        print(json.dumps(summary, ensure_ascii=False, indent=2, allow_nan=False))
        return 0 if not summary["failed_checks"] else 2
    except (ValueError, KeyError, TypeError, OSError, OverflowError) as error:
        print(json.dumps({"review_status": "unreadable_or_malformed_record", "error": str(error),
                          "scientific_execution_performed": False}, ensure_ascii=False))
        return 2


if __name__ == "__main__":
    sys.exit(main())
