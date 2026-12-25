"""Admit the preserved negative 30-path experiment; it is not a passed numeric gate."""
import json
from single_path_support import ORDER, need
from path_comparison_admission import same_epoch, unchanged_source


def original_comparison(result_raw, manifest_raw, comparisons_raw, prior, current, inputs, public_pins):
    actual = prior["actual_H"]
    fields = {"job_id", "request_digest", "exit_code", "complete", "durable",
              "terminal_confirmed", "stdout_eof", "stderr_eof"}
    need(type(actual) is dict and set(actual) == fields
         and actual["job_id"] == "1a2ae5054c3-d253-28690"
         and actual["request_digest"] == "f838e1e35428270f0ccd7df489c0528b560510c1a65b5105831b6cb19a6f9c5e"
         and type(actual["exit_code"]) is int and actual["exit_code"] == 1
         and all(actual[k] is True for k in fields - {"job_id", "request_digest", "exit_code"}),
         "closed_original_negative_H_not_success")
    inventory = json.loads(manifest_raw)
    need(inventory == prior["inventory"]
         and inventory == {"COMPARISONS.json": prior["comparisons"], "RESULT.json": prior["result"]},
         "whole_negative_inventory")
    record, comparison = json.loads(result_raw), json.loads(comparisons_raw)
    need(record["schema"] == "hepta.single-path.actual-comparison-owner-result.v1"
         and record["source_revision"] == 1 and record["stage"] == "comparison"
         and record["output"] == prior["output"]
         and record["passed"] is False and record["first_error"] is None
         and record["final_errors"] == []
         and record["outputs"] == {"COMPARISONS.json": prior["comparisons"]}
         and record["input_before"] == record["input_after"] == prior["inputs"],
         "closed_original_negative_owner_record")
    unchanged_source(record, prior, current, {"run_actual_paths.py", "EXECUTION_PLAN.json"})
    same_epoch(record)
    need(comparison["schema"] == "hepta.single-path.actual-weight-comparison.v1"
         and comparison["prepared"] is comparison["completed"] is True
         and comparison["strict_equivalent"] is False
         and comparison["first_error"] is None and comparison["final_errors"] == []
         and comparison["actual_path_calls"] == 30 and comparison["normal_exact_cost"] is True
         and comparison["total_forward_mac_returned"] == 4214208
         and comparison["total_forward_mac_reserved"] == 4313472
         and comparison["training_updates"] == comparison["reverse_calls"]
             == comparison["random_draws"] == 0
         and comparison["public_before"] == comparison["public_after"] == public_pins
         and comparison["identity_reserved"] == comparison["identity_returned"] == 719184,
         "complete_original_thirty_diagnostic")
    for key in ("schema", "prepared", "completed", "strict_equivalent", "first_error",
                "final_errors", "identities", "public_before", "public_after",
                "identity_reserved", "identity_returned", "data_join", "actual_path_calls",
                "normal_exact_cost", "total_forward_mac_reserved", "total_forward_mac_returned"):
        need(record["study"][key] == comparison[key], "original_summary_detail:" + key)
    need(record["study"]["detail_artifact"] == "COMPARISONS.json"
         and len(comparison["groups"]) == 6, "original_detail_artifact")
    strict = 0
    for index, group in enumerate(comparison["groups"]):
        need(group["policy"] == ORDER[index // 2] and group["index"] == index % 2
             and group["identity"] == public_pins[index % 2]["identity"]
             and group["status"] == "comparison_complete"
             and len(group["paths"]) == len(group["reference"]) == 5,
             "original_six_fixed_groups")
        for path, reference in zip(group["paths"], group["reference"]):
            need(path["error"] is None and path["work"]["completed"] is True
                 and path["work"]["first_error"] is None
                 and path["work"]["attempted"] == path["work"]["returned"]
                 and path["leaf_index"] == reference["leaf_index"]
                 and path["route"] == reference["route"]
                 and path["status"] in ("strict_equal", "word_or_structure_mismatch")
                 and (path["status"] == "strict_equal") == path["comparison"]["all_equal"],
                 "original_completed_path_status")
            strict += int(path["comparison"]["all_equal"])
    need(strict == 8, "original_eight_of_thirty_unchanged")
    for column in inputs["expected_columns"]:
        values = comparison["identities"][column["name"]]
        need(values["parameter_before"] == values["parameter_after"] == column["parameter_identity"]
             and values["buffers_before"] == values["buffers_after"] == column["buffers"],
             "original_true_parameter_and_buffer_identity")
    report = dict(actual_H=actual, result=prior["result"], manifest=prior["manifest"],
        comparisons=prior["comparisons"], original_strict_passed=8, original_cases=30,
        original_exit_code=1, original_passed=False, source_and_epoch_closed=True,
        old_reference_recomputed=False, old_failure_preserved=True,
        scope="Closed negative original accepted as data, not as numerical equivalence or physical feasibility.")
    return comparison, report
