"""Read only public candidate results; never run or retry scientific work."""
import argparse
import hashlib
import json
from pathlib import Path
from retention_gate import adoption_records, measured

PROFILES = {
    "hepta.structured-retention-training.v2": dict(version="v2", updates=3, trials=6,
        freeze="fcc783be96f56f9b77e52b22c1038ecabc3aac6c3004d03a9e30ccd514223af1"),
    "hepta.structured-retention-training.v3": dict(version="v3", updates=2, trials=9,
        freeze="1c21825d36cdb94c9f5705b5f00901d298a83433157fe91a962feeefe3807e4b"),
}
ARMS = ("original_mean", "original_ndu", "structured_mean", "structured_ndu")
PER_PASS = {"original": (79265792, 11776, 2498560),
            "structured_context_v1": (85295104, 11776, 2498560)}


def inspect(result_path):
    raw = result_path.read_bytes()
    if len(raw) > 4 * 1024 * 1024:
        raise ValueError("bounded public result required")
    report = json.loads(raw)
    if report.get("schema") not in PROFILES:
        raise ValueError("exact new experiment schema required")
    profile = PROFILES[report["schema"]]
    output = dict(schema="hepta.structured-retention-actual-readback." + profile["version"],
        source_result=dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest()),
        expected_source_freeze_sha256=profile["freeze"],
        scope="Public scalar/accounting projection; no private tensor audit",
        new_model_calls=0, new_training_calls=0, new_root_calls=0,
        actual_execution_status=report["status"], actual_execution_complete=report["execution_complete"],
        actual_functional_passed=report["passed"], actual_work=report["actual_work"],
        active_computation_seconds=report.get("active_computation_seconds"),
        production_adoption_authorized=False, checks=[], arms=[])

    def check(name, condition):
        output["checks"].append(dict(name=name, passed=bool(condition)))

    if not report["execution_complete"]:
        output.update(readback_complete=False, partial_execution_preserved=True,
            error_type=report.get("error_type"), completed_arm_count=sum(
                arm.get("completed", False) for arm in report.get("arms", [])))
        return output
    check("exact_four_arm_order", tuple(arm["arm"] for arm in report["arms"]) == ARMS)
    check("source_input_rng_unchanged", all(report[key] for key in
          ("sources_unchanged", "inputs_unchanged", "rng_unchanged")))
    check("no_production_adoption", report.get("production_adoption_authorized") is False)
    check("no_evidence_retention_errors", not report["evidence"]["retention_errors"])
    total_updates, total_trials = 0, 0
    totals = dict.fromkeys(report["actual_work"], 0)
    for arm in report["arms"]:
        name, updates = arm["arm"], arm["updates"]
        trials = [row for step in updates for row in step["trials"]]
        val_attempts = sum(row["per_modality_validation_retention"]["attempted"] for row in trials)
        accepted = sum(step["accepted"] for step in updates)
        check(name + ".bounded_updates", 1 <= len(updates) <= profile["updates"] and accepted == arm["accepted_updates"]
              and all(step["accepted"] for step in updates[:-1]))
        check(name + ".initial_validation_tensor_preserved",
              arm["initial"]["validation"]["initial_output_tensor_preservation"]["passed"])
        check(name + ".initial_train_law_preserved",
              updates[0]["initial_train_continuation_preservation"]["passed"])
        check(name + ".test_final_only", arm["test_evaluated_only_after_training"] and
              not arm["test_used_for_step_selection"] and
              arm["initial"]["test"]["phase"] == "initial_after_training")
        for step in updates:
            prefix = name + ".step." + str(step["step"])
            if step["status"] == "LINE_SEARCH_EXHAUSTED":
                rejection_name = ".paid_six_rejections" if profile["trials"] == 6 else ".paid_nine_rejections"
                check(prefix + rejection_name, len(step["trials"]) == profile["trials"] and
                      not any(row["accepted"] for row in step["trials"]) and step["rollback_verified"]
                      and step["all_attempt_work_retained"])
            for row in step["trials"]:
                if row["accepted"]:
                    check(prefix + ".trial." + str(row["trial"]) + ".all_frozen_gates",
                          row["per_modality_train_retention"]["passed"] and
                          row["per_modality_validation_retention"]["passed"] and
                          row["observed_F_gain"] >= row["required_F_gain"] and row["observed_U_gain"] > 0)
                else:
                    check(prefix + ".trial." + str(row["trial"]) + ".rollback", row.get("rollback_verified"))
        if accepted == 0:
            check(name + ".zero_update_preserved_all_values",
                  arm["initial_parameter_identities"] == arm["final_parameter_identities"] and
                  arm["status"] == "COMPLETED_NO_ACCEPTABLE_UPDATE")
        passes = 4 + 2 * len(updates) + len(trials) + val_attempts
        expected = dict(prediction_attempts=16 * passes, prediction_completed=16 * passes,
            model_backward_attempts=16 * len(updates), model_backward_completed=16 * len(updates))
        expected.update(zip(("dense_macs", "block_events", "output_bytes"),
                            (passes * value for value in PER_PASS[arm["architecture"]])))
        check(name + ".all_measured_neural_work_accounted", expected == arm["actual_work"])
        for key, value in arm["actual_work"].items():
            totals[key] += value
        total_updates += len(updates)
        total_trials += len(trials)
        row = dict(arm=name, status=arm["status"], accepted_updates=accepted,
            attempted_updates=len(updates), candidate_trials=len(trials),
            validation_trials=val_attempts, actual_work=arm["actual_work"],
            train_gate_rejections=sum(not r["per_modality_train_retention"]["passed"] for r in trials),
            validation_gate_rejections=sum(r["per_modality_validation_retention"]["attempted"] and
                not r["per_modality_validation_retention"]["passed"] for r in trials), splits={})
        for split in ("validation", "test"):
            initial, final = arm["initial"][split], arm["final"][split]
            row["splits"][split] = dict(initial_common_U=initial["common_ndu_objective"]["value"],
                final_common_U=final["common_ndu_objective"]["value"],
                initial_mse=measured(initial["content"]), final_mse=measured(final["content"]))
        row["final_train"] = dict(common_U=arm["final_train"]["common_ndu_objective"]["value"],
                                   mse=measured(arm["final_train"]["content"]))
        output["arms"].append(row)
    check("all_arm_work_sums_to_actual_total", totals == report["actual_work"])
    check("actual_scalar_calls_accounted", report["implicit_forward_attempts"] == 39 + total_updates + total_trials
          and report["implicit_backward_attempts"] == 4 + total_updates)
    quality = adoption_records(report["arms"], report["baselines"])
    check("final_quality_comparison_recomputed", quality == report["per_modality_final_quality"])
    output.update(readback_complete=True, all_checks_passed=all(row["passed"] for row in output["checks"]),
        check_count=len(output["checks"]), final_quality=quality,
        actual_recorded_accepted_updates=report["recorded_accepted_updates"],
        actual_implicit_forward_attempts=report["implicit_forward_attempts"],
        actual_implicit_backward_attempts=report["implicit_backward_attempts"])
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--result", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = inspect(args.result)
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({key: value for key, value in result.items()
                     if key not in ("checks", "arms", "final_quality")}, indent=2))
