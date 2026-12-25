"""Consume the actual new finite-interface result; preserve old component qualification."""
from pathlib import Path
from e96_prerequisites import need, terminal


def state_check(root, frozen, source_pin, receipt, read, policy):
    row = receipt["external_qualification"]
    need(type(row) is dict and set(row) == {"result", "H"}
         and row["result"]["path"] == str(Path(frozen["locations"]["external_qualification_output"])/"RESULT.json")
         and type(row["result"]["bytes"]) is int and 0 < row["result"]["bytes"] <= 1<<20,
         "fixed_external_interface_result")
    public = terminal(row["H"])
    result, pin = read(Path(row["result"]["path"]), row["result"])
    plan, plan_pin = read(root/"EXTERNAL_BOUNDARY_PLAN.json", frozen["files"]["EXTERNAL_BOUNDARY_PLAN.json"])
    runtime, unused = read(root/"RUNTIME_BINDINGS.json", frozen["files"]["RUNTIME_BINDINGS.json"])
    names = plan["case_names"]
    need(plan["schema"] == "ndu.external-fixed-three.interface-plan.v1"
         and len(names) == len(set(names)) == 24 and names == policy["external_case_names"]
         and plan["runtime_identity"] == policy["external_runtime"],
         "fixed_new_interface_menu_and_runtime")
    need(result["schema"] == "ndu.external-fixed-three.interface-result.v1"
         and result["passed"] is True and result["failure"] is None
         and result["source_manifest_sha256"] == source_pin["sha256"]
         and result["source_files"] == frozen["files"]
         and result["runtime_identity"] == policy["external_runtime"]
         and result["runtime_files"] == runtime["files"]
         and result["expected_names"] == names
         and [v["name"] for v in result["cases"]] == names
         and all(v["passed"] is True and v["failure"] is None for v in result["cases"])
         and result["expected_new_cases"] == 24
         and result["fixture_work"]["completed_cases"] == 24
         and result["physical_acceptance_proved"] is False
         and result["fixture_statistics_are_not_actual_model_work"] is True
         and result["complete_source_freeze_contains_this_entry"] is True
         and result["old_32_case_qualification_rerun"] is False
         and all(type(result[k]) is int and result[k] == 0 for k in
             ("model_calls", "reverse_API_calls", "LP_solves", "NPZ_decodes", "original_inputs_read",
              "real_endpoint_calls", "exp_log_calls", "actual_external_archives_opened")),
         "same_source_actual_interface_only_not_model_or_holdout_success")
    work = result["fixture_work"]
    need(set(work["attempts"]) <= set(plan["call_kinds"])
         and set(work["returned"]) <= set(work["attempts"])
         and all(type(v) is int and 0 < v <= 64 for v in work["attempts"].values())
         and all(type(v) is int and 0 <= v <= work["attempts"][k] for k,v in work["returned"].items())
         and type(work["checkpoint_calls"]) is int and work["checkpoint_calls"] > 0,
         "complete_finite_interface_attempt_and_return_counts")
    return dict(schema="ndu.external-fixed-three.actual-interfaces.v1", result=pin,
        actual_H=public, plan=plan_pin, case_names=names,
        physical_acceptance_proved=False, external_population_proved=False,
        synthetic_fixture_work_is_not_physical_work=True, old32_substituted=False)
