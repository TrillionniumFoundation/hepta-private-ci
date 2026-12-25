"""Consume closed qualification and capture originals. This module runs no checks or models."""
import json
from single_path_support import ORDER, need


def closed_H(value):
    fields = {"job_id", "request_digest", "exit_code", "complete", "durable",
              "terminal_confirmed", "stdout_eof", "stderr_eof"}
    need(type(value) is dict and set(value) == fields and type(value["job_id"]) is str
         and bool(value["job_id"]) and type(value["request_digest"]) is str
         and len(value["request_digest"]) == 64
         and all(c in "0123456789abcdef" for c in value["request_digest"])
         and type(value["exit_code"]) is int and value["exit_code"] == 0
         and all(value[n] is True for n in fields - {"job_id", "request_digest", "exit_code"}),
         "closed_prerequisite_actual_H")
    return value


def same_epoch(record):
    need(record["runtime_preflight_status"] == "complete_in_this_H",
         "prerequisite_runtime_preflight_completed")
    epoch = record["current_epoch"]
    first, last = epoch["snapshots"]["before"], epoch["snapshots"]["after"]
    need(first["complete"] is last["complete"] is True
         and first["files"] == last["files"] and first["modules"] == last["modules"]
         and first["maps"]["files"] == last["maps"]["files"]
         and first["maps"]["kernel_executable"] == last["maps"]["kernel_executable"]
         and epoch["cleanup_errors"] == []
         and all(row["cleanup_errors"] == [] for row in epoch["readers"])
         and all(record[n]["cleanup_errors"] == [] for n in
             ("named_IO_before_RESULT", "readback_IO_before_RESULT", "output_IO_before_RESULT")),
         "prerequisite_complete_numeric_epoch_and_cleanup")


def unchanged_source(record, prior, current, excluded):
    need(record["source_before"] == record["source_after"] == prior["source_files"]
         and record["source_freeze"] == prior["source_freeze"]
         and record["source_manifest"] == prior["source_manifest"], "prerequisite_original_source_identity")
    for name, value in prior["source_files"].items():
        if name not in excluded:
            need(current[name] == value, "exact_reused_prerequisite_source:" + name)


def qualification(raw, manifest_raw, binding, prior, current):
    need(type(binding) is dict and set(binding) == {"actual_H", "result", "manifest"},
         "filled_actual_single_path_v2_qualification")
    actual = closed_H(binding["actual_H"])
    need(json.loads(manifest_raw) == {"RESULT.json": binding["result"]},
         "complete_single_path_qualification_inventory")
    r = json.loads(raw)
    need(r["schema"] == "hepta.single-path.qualification-owner-result.v2"
         and r["source_revision"] == 2 and r["stage"] == "qualification"
         and r["output"] == prior["output"] and r["passed"] is True
         and r["first_error"] is None and r["final_errors"] == []
         and r["study"] is None and r["outputs"] == {}
         and r["input_before"] == r["input_after"] == {}, "closed_nonzero_qualification_result")
    unchanged_source(r, prior, current, {"run_single_path_checks.py", "EXECUTION_PLAN.json"})
    cases, expected = r["qualification_cases"], prior["expected"]
    need(cases["schema"] == "hepta.single-path.qualification.v2"
         and cases["passed"] is True and cases["first_error"] is None
         and [row["name"] for row in cases["cases"]] == prior["names"]
         and len(cases["cases"]) == 16
         and all(row["status"] == "passed" and row["error"] is None for row in cases["cases"])
         and len(cases["path_calls"]) == expected["generate_calls"]
         and sum(row["returned"] for row in cases["path_calls"]) == expected["generate_returned"]
         and sum(row["error"] is not None for row in cases["path_calls"]) == expected["generate_rejected"]
         and cases["path_totals"] == prior["path_totals"]
         and cases["reference_calls"] == expected["paid_reference_tree"]
         and cases["reference_attempted_mac"] == cases["reference_returned_mac"] == 646432
         and cases["path_totals"]["linear_mac"] + cases["reference_returned_mac"]
             == cases["expected_total_linear_MAC"] == expected["total_linear_MAC"]
         and cases["independent_reference_nodes"] == 17 and cases["independent_reference_width"] == 107
         and cases["feature_export_records"] == 15 and len(cases["reference_comparisons"]) == 5
         and cases["reference_observation"]["exports_attempted"]
             == cases["reference_observation"]["exports_returned"] == 36
         and cases["reference_observation"]["values_attempted"]
             == cases["reference_observation"]["values_returned"] == 1611
         and cases["actual_reverse_calls"] == cases["training_updates"] == 0
         and cases["final"]["parameters_have_no_grad"] is True,
         "closed_sixteen_names_nonzero_words_and_original_work")
    same_epoch(r)
    return dict(actual_H=actual, result=binding["result"], manifest=binding["manifest"],
                cases=16, replayed=False, scope="finite nonzero synthetic qualification only")


def capture(raw, manifest_raw, prior, current, inputs):
    actual = closed_H(prior["actual_H"])
    inventory, r = json.loads(manifest_raw), json.loads(raw)
    need(len(inventory) == 13 and inventory["RESULT.json"] == prior["result"]
         and inventory == prior["inventory"], "original_closed_capture_inventory")
    need(r["schema"] == "hepta.internal-soft-law.owner-result.v1" and r["source_revision"] == 1
         and r["stage"] == "capture" and r["output"] == prior["output"]
         and r["passed"] is True and r["first_error"] is None and r["final_errors"] == []
         and r["input_before"] == r["input_after"] == prior["inputs"]
         and r["outputs"] == {n: p for n, p in inventory.items() if n != "RESULT.json"},
         "closed_capture_original_result")
    unchanged_source(r, prior, current, {"run_internal_law.py", "EXECUTION_PLAN.json"})
    work = r["study"]["capture"]
    need(tuple(r["study"]["completed"]) == tuple(work["attempted"]) == tuple(work["completed"]) == ORDER
         and work["first_error"] is None and len(work["full_score_calls"]) == 51
         and work["full_summary_contexts"] == 3234
         and work["identity_reserved"] == work["identity_returned"] == 719184
         and all(row["returned"] and row["work"]["completed"] and row["work"]["first_error"] is None
                 for row in work["full_score_calls"]), "complete_original_three_policy_capture")
    for column in inputs["expected_columns"]:
        row = work["endpoints"][column["name"]]
        need(row["complete"] is True and row["failure"] is None
             and row["parameter_before"] == row["parameter_after"] == column["parameter_identity"]
             and row["buffers_before"] == row["buffers_after"] == column["buffers"],
             "actual_capture_full_weight_identity:" + column["name"])
    same_epoch(r)
    return dict(actual_H=actual, result=prior["result"], manifest=prior["manifest"],
        endpoint_parameter_count=18, endpoint_buffer_count=3, policies=list(ORDER),
        replayed=False, snapshots_consumed=False, saved_leaf_images_available=False,
        scope="Capture authenticates fixed checkpoint identities; new B=1 image/path comparisons remain unexecuted.")
