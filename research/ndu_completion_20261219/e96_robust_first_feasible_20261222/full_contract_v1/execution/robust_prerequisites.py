"""Only the actual new32 cases on this complete freeze can admit the new branch."""
from pathlib import Path
from e96_prerequisites import need, terminal


def state_check(root, frozen, source_pin, receipt, read, policy):
    row = receipt["robust_qualification"]
    need(type(row) is dict and set(row) == {"result", "H"}
         and row["result"]["path"] == str(Path(frozen["locations"]["robust_qualification_output"]) / "RESULT.json")
         and type(row["result"]["bytes"]) is int and 0 < row["result"]["bytes"] <= 1 << 20,
         "fixed_new_robust_qualification_result")
    public = terminal(row["H"])
    result, pin = read(Path(row["result"]["path"]), row["result"])
    plan, unused = read(root / "ROBUST_BOUNDARY_PLAN.json", frozen["files"]["ROBUST_BOUNDARY_PLAN.json"])
    runtime, unused = read(root / "RUNTIME_BINDINGS.json", frozen["files"]["RUNTIME_BINDINGS.json"])
    names = plan["case_names"]
    need(plan["schema"] == "hepta.e96.robust-first-feasible.boundary-plan.v1"
         and len(names) == len(set(names)) == 32 and names == policy["robust_case_names"],
         "new_complete_finite_boundary_menu")
    need(result["schema"] == "hepta.e96.robust-first-feasible.boundary-result.v1"
         and result["passed"] is True and result["failure"] is None
         and result["source_manifest_sha256"] == source_pin["sha256"]
         and result["source_files"] == frozen["files"]
         and result["runtime_identity"] == policy["robust_runtime"]
         and result["runtime_files"] == runtime["files"]
         and result["expected_names"] == names
         and [v["name"] for v in result["cases"]] == names and len(result["cases"]) == 32
         and all(v["passed"] is True for v in result["cases"])
         and result["synthetic_scalars_words_and_states_only"] is True
         and result["fixture_statistics_are_not_actual_model_NPZ_or_dense_work"] is True
         and result["complete_source_freeze_contains_this_entry"] is True
         and result["old_ten_case_qualification_rerun"] is False
         and result["external_runtime_RNG_semantics_proved"] is False
         and result["physical_acceptance_proved"] is False
         and result["real_gzip_inputs_are_synthetic_memory_only"] is True
         and result["expected_new_cases"] == 32
         and all(type(result[k]) is int and result[k] == 0 for k in
            ("model_calls", "reverse_API_calls", "LP_solves", "NPZ_decodes", "original_inputs_read",
             "real_endpoint_calls", "exp_log_calls", "actual_origin_artifacts_opened")),
         "actual_thirty_two_cases_do_not_replace_real_origin_or_science")
    return dict(schema="hepta.e96.robust-first-feasible.actual-boundaries.v1",
        result=pin, actual_H=public, case_names=names, physical_acceptance_proved=False,
        synthetic_fixture_work_is_not_physical_work=True,
        actual_runtime_determinism_proved=False, old_ten_case_result_substituted=False)
