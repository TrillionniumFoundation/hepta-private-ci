"""One actual pure qualifier covers identical code in both independently frozen ray profiles."""
from pathlib import Path
from e96_prerequisites import need, terminal


def state_check(root, frozen, source_pin, receipt, read, policy):
    row = receipt["ray_qualification"]
    need(type(row) is dict and set(row) == {"result","H"}
        and row["result"]["path"] == str(Path(frozen["locations"]["ray_qualification_output"])/"RESULT.json")
        and type(row["result"]["bytes"]) is int and 0 < row["result"]["bytes"] <= 1<<20,
        "fixed_actual_ray_interface_result")
    public = terminal(row["H"])
    result,pin = read(Path(row["result"]["path"]),row["result"])
    plan,plan_pin = read(root/"RAY_BOUNDARY_PLAN.json",frozen["files"]["RAY_BOUNDARY_PLAN.json"])
    runtime,unused = read(root/"RUNTIME_BINDINGS.json",frozen["files"]["RUNTIME_BINDINGS.json"])
    config,unused = read(root/"RAY_INPUTS.json",frozen["files"]["RAY_INPUTS.json"])
    profile,names = config["coefficient_profile"],plan["case_names"]
    need(plan["schema"] == "ndu.fixed-training-ray.interface-plan.v1"
        and len(names) == len(set(names)) == 12 and names == policy["ray_case_names"]
        and plan["runtime_identity"] == policy["ray_runtime"]
        and plan["profiles"] == ["old","sharp_quarter"] and plan["qualifier_runs"] == 1
        and plan["profile_source_exceptions"] == policy["ray_profile_source_exceptions"],
        "fixed_twelve_new_format_cases_and_two_profiles")
    profiles = result["source_profiles"]
    need(set(profiles) == {"old","sharp_quarter"}
        and profiles[profile] == dict(root=str(root),source_manifest_sha256=source_pin["sha256"],
                                      source_files=frozen["files"])
        and result["complete_both_profile_source_closure"] is True
        and result["shared_source_exceptions"] == policy["ray_profile_source_exceptions"],
        "this_complete_profile_freeze_was_actually_qualified")
    shared = policy["ray_profile_source_exceptions"]
    need({n:p for n,p in profiles["old"]["source_files"].items() if n not in shared} ==
         {n:p for n,p in profiles["sharp_quarter"]["source_files"].items() if n not in shared}
        and set(profiles["old"]["source_files"]) == set(profiles["sharp_quarter"]["source_files"])
        and profiles["old"]["root"] != profiles["sharp_quarter"]["root"],
        "identical_whole_shared_source_not_an_old_qualification_substitute")
    need(result["schema"] == "ndu.fixed-training-ray.interface-result.v1"
        and result["passed"] is True and result["failure"] is None
        and result["runtime_identity"] == policy["ray_runtime"] and result["runtime_files"] == runtime["files"]
        and result["expected_names"] == names and [v["name"] for v in result["cases"]] == names
        and result["expected_new_cases"] == 12 and result["fixture_work"]["completed_cases"] == 12
        and all(v["passed"] is True and v["failure"] is None
            and v["expected_error"] == plan["expected_errors"].get(v["name"])
            and (v["rejection"] is None if v["expected_error"] is None else
                 v["rejection"] == dict(type="ValueError",message=v["expected_error"]))
            for v in result["cases"])
        and result["physical_acceptance_proved"] is False
        and result["fixture_statistics_are_not_actual_model_work"] is True
        and result["complete_source_freeze_contains_this_entry"] is True
        and result["old_32_case_qualification_rerun"] is result["old_external_24_cases_rerun"] is False
        and all(type(result[k]) is int and result[k] == 0 for k in
            ("model_calls","reverse_API_calls","LP_solves","original_inputs_read",
             "real_endpoint_calls","exp_log_calls","actual_training_archives_opened")),
        "new_formats_only_not_actual_training_or_physical_endpoint_pass")
    work = result["fixture_work"]
    need(work["attempts"] == dict(training_decode=7,ray_H=3,inventory=2)
        and work["returned"] == dict(training_decode=1,ray_H=1,inventory=2)
        and work["fixture_archives_created"] == result["synthetic_NPZ_decode_attempts"] == 7
        and len(work["training_reports"]) == 7
        and 0 < work["fixture_archive_bytes"] <= plan["maximum_synthetic_archive_bytes"]
        and 0 < work["total_widen_returns"] <= work["total_widen_attempts"] <= plan["maximum_widen_attempts"]
        and type(work["checkpoint_calls"]) is int and work["checkpoint_calls"] > 0,
        "actual_finite_fixture_work_not_model_work")
    return dict(schema="ndu.fixed-training-ray.actual-interfaces.v1",result=pin,actual_H=public,
        profile=profile,plan=plan_pin,case_names=names,source_profiles=profiles,
        physical_acceptance_proved=False,old_32_and_external_24_substituted=False)
