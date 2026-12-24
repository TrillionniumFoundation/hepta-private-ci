"""Finite prerequisite joins for reused modules and mixed word math; no science import."""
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
    need(request["schema"]=="hepta.e96.endpoint.actual-prerequisites.v1"
         and set(request["stages"])=={"baseline115","mixed20"},"two_existing_qualification_stages")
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
    word=policy["mixed24"]
    word_H=H(request["actual_mixed24_H"])
    need(word_H["job_id"]==word["job_id"] and word_H["request_digest"]==word["request_digest"]
         and local[word["result_relative"]]==word["result_pin"]
         and local[word["manifest_relative"]]==word["manifest_pin"],"separate_actual_24_word_H_and_pins")
    stage,pin=read(root/word["result_relative"],word["result_pin"])
    worker=stage["worker"]
    need(stage["schema"]=="hepta.e96.mixed96.saved-stage.v1" and stage["passed"] is True
         and stage["failure"] is None and not stage["cleanup_failures"]
         and stage["source_before"]==stage["source_after"] and stage["runtime_before"]==stage["runtime_after"]
         and {k:stage["source_manifest"][k] for k in ("bytes","sha256")}==word["source_manifest_pin"]
         and worker["passed"] is worker["all_slots_qualified"] is True
         and worker["failure"] is None and not worker["cleanup_failures"]
         and worker["form_attempts"]==worker["form_returns"]==worker["verify_attempts"]==worker["verify_returns"]==24,
         "complete_actual_24_words_not_new_endpoint")
    found["mixed24"]=dict(actual_H=word_H,result=pin,all24_qualified=True)
    need(set(policy["baseline_reused_targets"]).isdisjoint(policy["not_covered_by_baseline115"]),
         "honest_qualified_source_scope")
    return dict(stages=found,baseline_reused_targets=policy["baseline_reused_targets"],
        mixed_math_targets=policy["mixed_math_targets"],
        not_covered_by_baseline115=policy["not_covered_by_baseline115"],
        qualification_does_not_establish_new_endpoint_success=True,new_scientific_calls=0)
