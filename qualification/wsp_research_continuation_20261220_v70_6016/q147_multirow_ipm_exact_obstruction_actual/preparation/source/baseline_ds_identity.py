"""SOURCE_ONLY: byte/JSON binding to the completed DS arm, never a second solver."""
import hashlib
import json
DS_KEY="wsp601614-q147-multirow-farkas-20261221-v1"
def need(v,m):
    if not v:raise ValueError(m)
def pin(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def same(b,p):return pin(b)=={k:p[k] for k in ("bytes","sha256")}
def bind_completed_ds(data,write_json,count):
    names=("RESULT","ENTRY_RESULT","PROCESS_RECEIPT","OUTPUT_INDEX",
           "DUAL_ACTUAL_PROBLEM","DUAL_SOLVER_RETURN_ORIGINAL",
           "COST_AND_COUNTS","COMPLETE_BYTE_REVIEW")
    raw={n:data["baseline_DS/"+n+".json"] for n in names}
    v={n:json.loads(b) for n,b in raw.items()}
    r,e,p,ix,problem,returned,cost,br=(v[n] for n in names)
    need(p["scientific_key"]==r["key"]==e["key"]==DS_KEY,"completed DS arm identity")
    need(p["overall_passed"] and p["scientific_completed"] and p["collection_complete"]
      and p["child_launch_attempts"]==1 and p["child_returncode"]==0
      and p["full_scientific_manifest_verified"] and p["ending_source_readback_passed"]
      and not p["timeout"] and not p["unknown_launch_outcome"] and not p["errors"],
      "completed DS parent")
    need(r["scientific_completed"] and not r["errors"] and not r["denied_events"]
      and e["scientific_completed"] and e["entry_exit_code"]==0 and not e["errors"]
      and not e["runtime_denials"] and same(raw["RESULT"],e["result"])
      and same(raw["OUTPUT_INDEX"],r["output_index"]),"complete DS entry/result/index")
    retained={x["relative_path"]:x for x in p["retained_outputs"]}
    for n in names:
        if n in ("PROCESS_RECEIPT","COMPLETE_BYTE_REVIEW"):continue
        need(same(raw[n],retained["scientific/"+n+".json"]),"DS parent original "+n)
    need(br["all_actual_members_and_bytes_verified"] and br["archive"]==p["output_archive"]
      and same(raw["PROCESS_RECEIPT"],br["process"]),"complete original DS byte retention")
    need(cost["counts"]==r["counts"] and r["counts"]["dual_solver_calls_started"]==1
      and r["counts"]["dual_solver_calls_returned"]==1,"DS observed call/cost")
    fields=returned["fields"]
    need(fields["status"]==1 and fields["success"] is False and fields["nit"]==1000
      and fields["crossover_nit"]==0 and fields["x"] is None
      and r["report"]["status"]=="UNRESOLVED_NO_ELIGIBLE_SOLE_FLOAT_SUPPORT",
      "retain original DS iteration-limited unresolved result")
    need(problem["method"]=="highs-ds" and problem["rows_in_original_problem"]==18545
      and problem["coefficient_matrix_shape"]==[148,18545]
      and problem["normalization"]=="sum(lambda)=1" and problem["bounds"]==[0,None]
      and problem["objective"]=="minimize -c_D dot lambda"
      and problem["D_layer_only_for_numerical_proposal"] and problem["original_tau_excluded"],
      "same normalized numerical question")
    for item in problem["equality_rows"]+[problem["objective_array"],problem["rhs_array"]]:
        for part in item["parts"]:
            need(same_descriptor(part,retained["scientific/"+part["name"]]),
                 "every DS array committed by original parent")
    count["baseline_DS_metadata_originals_bound"]=len(names)
    write_json("MATCHED_DS_BASELINE.json",{
      "key":DS_KEY,"actual_sources":{n:pin(b) for n,b in raw.items()},
      "original_fields":fields,"original_counts":r["counts"],
      "original_stage_costs":cost["completed_and_partial_stages"],
      "original_worker_CPU_ns":cost["worker_CPU_ns"],
      "original_child_wait4":p["child_wait4"],
      "original_parent_CPU_after_archive_ns":p["parent_cpu_increment_ns_after_archive"],
      "original_parent_wall_after_archive_ns":p["parent_wall_ns_after_archive"],
      "old_DS_result_or_cost_replaced":False,"old_DS_rerun":False,
      "new_arm_expected_method":"highs-ipm","same_budget_is_not_same_iteration_work":True})
    return problem
def same_descriptor(a,b):
    return all(a[k]==b[k] for k in ("bytes","sha256"))
def compare_problem_before_call(current,expected,write_json,count):
    fields=("rows_in_original_problem","nonnegative_dual_variables","equalities",
      "coefficient_matrix_shape","original_matrix_sign","objective","bounds","normalization",
      "D_layer_only_for_numerical_proposal","old_original_and_E_RHS_not_float_approximated_for_solver",
      "original_tau_excluded","box_rows_retained","equality_rows","objective_array","rhs_array")
    need(all(current[k]==expected[k] for k in fields),"all exact DS numerical input bytes and roles")
    common_options=("presolve","time_limit","maxiter","primal_feasibility_tolerance",
                    "dual_feasibility_tolerance","threads","random_seed")
    need(all(current["options"][k]==expected["options"][k] for k in common_options),
         "same frozen common solver options")
    need(current["method"]=="highs-ipm" and expected["method"]=="highs-ds"
         and current["options"]["run_crossover"]=="on"
         and current["options"]["ipm_optimality_tolerance"]==1e-8,
         "only separately frozen IPM/crossover method")
    arrays=current["equality_rows"]+[current["objective_array"],current["rhs_array"]]
    count["matched_DS_numerical_arrays_by_saved_SHA"]=len(arrays)
    write_json("SAME_DUAL_NUMERICAL_WORDS.json",{
      "arrays":len(arrays),"bytes":sum(a["bytes"] for a in arrays),"all_array_descriptors_equal":True,
      "same_D_objective_equalities_bounds_and_order":True,"same_common_options":list(common_options),
      "new_Fraction_or_dot_or_solver_comparison":False,
      "comparison_completed_before_unique_solver":True})

