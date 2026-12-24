"""Preserve old word qualification; bind the actual new stdlib alpha-zero word stage separately."""
from pathlib import Path

def need(ok,name):
    if not ok:raise ValueError(name)

def H(value):
    need(type(value["exit_code"]) is int and value["exit_code"]==0
         and all(value[k] is True for k in ("output_complete","output_durable",
             "terminal_publication_confirmed","stdout_eof","stderr_eof"))
         and type(value["job_id"]) is str and value["job_id"]
         and type(value["request_digest"]) is str and len(value["request_digest"])==64,
         "actual_completed_H_projection")
    return value

def check(root,request,local,read,policy):
    need(request["schema"]=="hepta.e96.robust-endpoint.actual-prerequisites.v1"
         and set(request["stages"])=={"baseline115","mixed20","word12"},"three_completed_qualification_stages")
    found={}
    for label in ("baseline115","mixed20"):
        row=request["stages"][label];spec=policy["stages"][label]
        need(row["source_manifest"]==spec["source_manifest"]
             and row["result"]["path"]==spec["result_path"],"fixed_prerequisite_origin")
        source,pin=read(Path(spec["source_manifest"]["path"]),spec["source_manifest"])
        result,observed=read(Path(row["result"]["path"]),row["result"])
        need(row["result"]["bytes"]<=1<<20 and result["passed"] is True
             and result["failure"] is None,"actual_prerequisite_passed_RESULT")
        found[label]=dict(source_manifest=pin,result=observed,actual_H=H(row["actual_H"]))
        if label=="baseline115":
            files=source["files"];plan,_=read(root/"BASELINE_BOUNDARY_PLAN.json",local["BASELINE_BOUNDARY_PLAN.json"])
            need(result["schema"]=="hepta.strict-margin.endpoint-boundary-result.v1"
                 and result["source_manifest_sha256"]==pin["sha256"]
                 and result["source_files"]==files
                 and [v["name"] for v in result["cases"]]==plan["case_names"]
                 and len(result["cases"])==len({v["name"] for v in result["cases"]})==115
                 and result["legacy_case_names"]==plan["case_names"][:70]
                 and result["stage_case_names"]==plan["case_names"][70:88]
                 and result["cache_case_names"]==plan["case_names"][88:]
                 and all(v["passed"] is True for v in result["cases"])
                 and all(v["expected"]==("raises_ValueError" if v["name"] in plan["raises_ValueError"]
                                        else "predicate_true") for v in result["cases"])
                 and all(v["expected_error"]==plan["cache_expected_errors"].get(v["name"])
                     and (v["name"] not in plan["cache_expected_errors"] or
                          v["rejection"]["message"]==v["expected_error"]) for v in result["cases"])
                 and all(type(result[k]) is int and result[k]==0 for k in ("model_calls","reverse_API_calls",
                     "LP_solves","NPZ_decodes","original_inputs_read","real_endpoint_calls")),
                 "complete_reused_115_boundaries")
            for destination,origin in policy["baseline_reused_targets"].items():
                need(local[destination]==files[origin],"qualified_reused_source_bytes:"+destination)
        else:
            finite=result["finite_result"]
            plan,_=read(root/"MIXED_BOUNDARY_PLAN.json",local["MIXED_BOUNDARY_PLAN.json"])
            need(result["schema"]=="hepta.e96.mixed96.finite-stage.v1"
                 and result["source_manifest"]==pin and not result["cleanup_failures"]
                 and result["source_before"]==result["source_after"]
                 and result["runtime_before"]==result["runtime_after"]
                 and finite["passed"] is True and finite["failure"] is None
                 and finite["names"]==[v["name"] for v in plan["cases"]]
                 and [v["name"] for v in finite["cases"]]==finite["names"]
                 and len(finite["cases"])==20 and all(v["status"]=="passed" for v in finite["cases"])
                 and (finite["form_attempts"],finite["form_returns"],finite["verify_attempts"],finite["verify_returns"])
                     ==(14,9,14,9) and finite["direct_return_bit_cap_checks"]==1
                 and finite["sparse_checker_calls"]==finite["sparse_checker_returns"]==3
                 and all(type(finite[k]) is int and finite[k]==0 for k in
                     ("sparse_solver_calls","rank_search_calls","LP_calls","models_AD_NPZ_endpoint_calls"))
                 and result["models_AD_NPZ_LP_endpoint_calls"]==0,"complete_twenty_synthetic_word_boundaries")
            for destination,origin in policy["mixed_math_targets"].items():
                need(local[destination]==result["source_before"][origin],
                     "same_actually_qualified_math_bytes:"+destination)
    row=request["stages"]["word12"];spec=policy["stages"]["word12"]
    need(row["source_manifest"]==spec["source_manifest"]
         and row["result"]["path"]==spec["result_path"],"fixed_robust_word_qualification_origin")
    source,pin=read(Path(spec["source_manifest"]["path"]),spec["source_manifest"])
    result,observed=read(Path(row["result"]["path"]),row["result"])
    finite=result["study"]
    need(result["schema"]=="hepta.robust-vertex.word-direct-result.v1"
         and result["stage"]=="qualification" and result["passed"] is True
         and result["failure"] is None and result["source_manifest"]==pin
         and all(result[k]==v for k,v in policy["word_program_manifests"].items())
         and result["source_before_after_equal"] is result["runtime_before_after_equal"] is True
         and result["progress"]["cleanup_failures"]==result["output"]["errors"]==[]
         and finite["schema"]=="hepta.robust-vertex.word-qualification.v1"
         and finite["passed"] is True and finite["expected_outcomes"]==12
         and [v["name"] for v in finite["outcomes"]]==policy["word_case_names"]
         and all(v["passed"] is True for v in finite["outcomes"])
         and finite["expected_APIs"]==19 and finite["complete_full_row_forms"]==3
         and finite["complete_full_row_checks"]==3 and finite["expected_API_rejections"]==4
         and finite["word_primitives"]==5 and finite["matrix_preparations"]==4
         and all(type(result[k]) is int and result[k]==0 for k in
                 ("new_model_calls","new_AD_calls","new_LP_calls","formed_parameter_candidates")),
         "complete_twelve_robust_word_boundaries")
    word_H=terminal(row["actual_H"])
    found["word12"]=dict(source_manifest=pin,result=observed,actual_H=word_H)
    word=policy["actual_words"];public=terminal(request["actual_words_H"])
    need(public==word["H"],"fixed_actual_robust_word_terminal")
    stage,pin=read(Path(word["result"]["path"]),word["result"])
    manifest,manifest_pin=read(Path(word["manifest"]["path"]),word["manifest"])
    need(stage["schema"]=="hepta.e96.pure-interior.stdlib-word-direct-result.v1" and stage["stage"]=="actual"
         and stage["passed"] is True and stage["failure"] is None
         and all(stage[k]==v for k,v in policy["actual_word_program_manifests"].items())
         and stage["source_before_after_equal"] is stage["runtime_before_after_equal"] is True
         and stage["progress"]["cleanup_failures"]==stage["output"]["errors"]==[]
         and stage["qualification"]==dict(result=observed,H=word_H,
             source_manifest=found["word12"]["source_manifest"],
             scope="Actual 12-case/19-API evidence for unchanged word kernels only; not this new caller.",
             new_caller_qualification_claimed=False)
         and manifest["schema"]=="hepta.e96.pure-interior.stdlib-word-files.v1"
         and len(manifest["files"])==65 and manifest["files"]["RESULT.json"]==pin
         and stage["proposal_policy"]==stage["study"]["proposal_policy"]=="predeclared_pure_interior_alpha_zero"
         and stage["alpha"]==stage["study"]["alpha"]==[0,1]
         and stage["study"]["passed"] is stage["study"]["all_three_witnesses_admitted"] is True
         and stage["study"]["completed_independent_interior_checks"]==3
         and stage["study"]["completed_forms"]==stage["study"]["completed_independent_word_checks"]==24
         and len(stage["progress"]["api_calls"])==57
         and all(v["attempted"] is v["returned"] is v["saved"] is True
                 for v in stage["progress"]["api_calls"])
         and all(type(stage[k]) is int and stage[k]==0 for k in
                 ("new_model_calls","new_AD_calls","new_LP_calls")),
         "actual_word_stage_complete_not_physical_endpoint")
    found["actual_words"]=dict(actual_H=public,result=pin,manifest=manifest_pin,
        qualified_slots=stage["study"]["qualified_slots"],all_slots_qualified=stage["study"]["all_slots_qualified"],
        full_66_file_3_alpha_zero_checks_and_24_slot_admission="Each child and parent independently in e96_endpoint_inputs.")
    need(set(policy["baseline_reused_targets"]).isdisjoint(policy["not_covered_by_baseline115"]),
         "honest_qualified_source_scope")
    return dict(stages=found,baseline_reused_targets=policy["baseline_reused_targets"],
        mixed_math_targets=policy["mixed_math_targets"],
        not_covered_by_baseline115=policy["not_covered_by_baseline115"],
        qualification_does_not_establish_new_endpoint_success=True,new_scientific_calls=0)


def terminal(value):
    need(type(value) is dict and set(value)=={"job_id","request_digest","exit_code",
        "complete","durable","terminal_confirmed","stdout_eof","stderr_eof"},
        "exact_actual_H_projection")
    need(type(value["exit_code"]) is int and value["exit_code"]==0
         and all(value[k] is True for k in ("complete","durable","terminal_confirmed","stdout_eof","stderr_eof"))
         and type(value["job_id"]) is str and 1<=len(value["job_id"])<=64
         and type(value["request_digest"]) is str and len(value["request_digest"])==64
         and all(c in "0123456789abcdef" for c in value["request_digest"]),
         "complete_actual_H_not_future_RESULT_boolean")
    return value


def state_check(root,frozen,source_pin,receipt,read,policy):
    row=receipt["state_qualification"]
    need(type(row) is dict and set(row)=={"result","H"}
         and row["result"]["path"]==str(Path(frozen["locations"]["state_qualification_output"])/"RESULT.json")
         and 0<row["result"]["bytes"]<=1<<20,"fixed_separate_state_qualification_result")
    public=terminal(row["H"])
    result,pin=read(Path(row["result"]["path"]),row["result"])
    need(result["schema"]=="hepta.e96.robust-endpoint.state-boundary-result.v1"
         and result["passed"] is True and result["failure"] is None
         and result["source_manifest_sha256"]==source_pin["sha256"]
         and result["source_files"]==frozen["files"]
         and result["runtime_identity"]==policy["state_runtime"]
         and result["expected_names"]==policy["state_case_names"]
         and [v["name"] for v in result["cases"]]==policy["state_case_names"]
         and len(result["cases"])==10 and all(v["passed"] is True for v in result["cases"])
         and result["synthetic_scalars_words_and_states_only"] is True
         and result["fixture_statistics_are_not_actual_model_NPZ_or_dense_work"] is True
         and result["physical_acceptance_proved"] is False
         and all(type(result[k]) is int and result[k]==0 for k in
            ("model_calls","reverse_API_calls","LP_solves","NPZ_decodes","original_inputs_read",
             "real_endpoint_calls","exp_log_calls")),"actual_ten_state_cases_same_physical_source")
    return dict(result=pin,actual_H=public,case_names=policy["state_case_names"],
        physical_acceptance_proved=False,synthetic_fixture_work_is_not_physical_work=True)
