"""Only recompute reported scalar arithmetic; no model, exp/log or solver."""
import math
import struct

def same_float(a,b):
    return type(a) in (int,float) and type(b) in (int,float) and struct.pack("<d",float(a))==struct.pack("<d",float(b))

def validate(result,kernel,process,counts,plan,admission,outer,save):
    expected={"unique_parameter_directions":17,"finite_difference_comparisons":19,
        "dynamic_complete_trees":39,"static_complete_trees":3,"complete_tree_vjp_calls":1,
        "identity_refusals":9,"static_checks":3,"fixed_fullchain_cases":31,
        "parameter_words":825327,"batch_size":2,"forward_batched_ticks":12480,
        "forward_sample_ticks":24960,"actual_complete_head_calculations":822,
        "actual_complete_head_blocks":3288,"actual_head_block_examples":6576}
    save("numerical_scope",{"actual":{k:result.get(k) for k in expected},"required":expected},
         result.get("passed") is True and all(result.get(k)==v for k,v in expected.items()))
    save("actual_counts",{"process":process.get("actual_counts"),
        "result":result.get("actual_counts"),"separate_counts":counts},
        result.get("actual_call_totals")==plan["expected_actual_call_totals"]
        and result["actual_counts"]["arithmetic"]==plan["expected_arithmetic"]
        and result["actual_counts"]["logging_errors"]==[]
        and result["actual_counts"]["open_call_ids"]==[]
        and process.get("actual_counts")==result["actual_counts"]
        and counts.get("counts")==result["actual_counts"]
        and counts.get("setup")==process.get("setup_actual"))
    wanted_error={"stage":"recorder_finish","type":"TypeError",
                  "message":"Unsupported frame metadata type"}
    save("original_status",{"process":process,"outer_execution":outer},
         process.get("status")=="FAILED" and process.get("science_returned_passed") is True
         and process.get("error","missing") is None
         and process.get("finalization_errors")==[wanted_error]
         and outer.get("child_returncode")==1 and outer.get("child_terminal") is True
         and outer.get("timed_out") is False and outer.get("science_passed") is False)
    base=dict(kernel);legacy=base.pop("old_qualification_replays")
    save("kernel_to_result",{"kernel_keys":sorted(kernel),"result_keys":sorted(result),
        "legacy_replays":legacy},
        legacy==0 and all(result.get(k)==v for k,v in base.items())
        and result.get("old_input_head_composition_qualifications_replayed")==0
        and "old_qualification_replays" not in result)
    forbidden=("foundation_encoder_calls","old_bank_reads","actual_supervised_target_reads",
               "parameter_updates","actual_reward_calls","rust_executions","hia_calls","codec_calls")
    save("scope_limits",{k:result.get(k) for k in forbidden},
        all(result.get(k)==0 for k in forbidden)
        and result.get("fixed_linear_critic_is_not_the_recursive_NDU_objective") is True
        and result.get("IEEE_global_or_natural_quality_claim") is False)
    if [r.get("case") for r in result.get("fd_cases",[])]!=plan["fd_case_names"]:
        save("fd_case_names",{"actual":result.get("fd_case_names"),"expected":plan["fd_case_names"]},False)
    fd=[]
    for row in result["fd_cases"]:
        name=row["case"];h=2.**(-14 if name.endswith("_half") else -13)
        estimate=(row["plus"]["value"]-row["minus"]["value"])/(2*h)
        absolute=abs(estimate-row["analytic"])
        tolerance=1e-8+2e-5*max(abs(estimate),abs(row["analytic"]))
        scaled=absolute/tolerance
        checks={"h":same_float(row["h"],h),"central":same_float(row["central_difference"],estimate),
            "absolute":same_float(row["absolute_error"],absolute),
            "tolerance":same_float(row["tolerance"],tolerance),
            "scaled":same_float(row["scaled_error"],scaled),
            "finite":math.isfinite(estimate) and math.isfinite(row["analytic"]),
            "within":absolute<=tolerance,"saved_pass":row.get("passed") is True}
        detail={"case":name,"original":row,"reconstructed_scalar_only":{"h":h,"central":estimate,
                "absolute":absolute,"tolerance":tolerance,"scaled":scaled},"checks":checks}
        save("fd_"+name,detail,all(checks.values()));fd.append(detail)
    save("fd_maxima",{"observed_absolute":max(r["absolute_error"] for r in result["fd_cases"]),
        "observed_scaled":max(r["scaled_error"] for r in result["fd_cases"]),
        "reported_absolute":result["max_fd_absolute_error"],"reported_scaled":result["max_fd_scaled_error"]},
        same_float(result["max_fd_absolute_error"],max(r["absolute_error"] for r in result["fd_cases"]))
        and same_float(result["max_fd_scaled_error"],max(r["scaled_error"] for r in result["fd_cases"])))
    scores=[result["base_critic"]]+[r[sign] for r in result["fd_cases"] for sign in ("plus","minus")]
    critic=[]
    for i,score in enumerate(scores):
        total=math.fsum(c["value"] for c in score["components"])
        row={"ordinal":i,"reported":score["value"],"saved_scalar_fsum":total,
             "components":len(score["components"]),"reported_blocks":score["dot_blocks"]}
        save("critic_fsum_%02d"%i,row,len(score["components"])==199
             and score["dot_blocks"]==199 and same_float(total,score["value"])
             and score.get("new_objective_or_codec_evaluation") is False)
        critic.append(row)
    static=result.get("static_cases",[]);refusals=result.get("refusals",[])
    save("static_and_refusal_membership",{"static":static,"refusals":refusals},
         [r.get("case") for r in static]==plan["static_case_names"]
         and [r.get("case") for r in refusals]==plan["refusal_case_names"]
         and result.get("fd_case_names")==plan["fd_case_names"]
         and result.get("static_case_names")==plan["static_case_names"]
         and result.get("refusal_case_names")==plan["refusal_case_names"])
    for row in static:
        good=(row.get("passed") is True)
        if row["case"] in ("static_inactive_words","static_initial_words"):
            good=good and bool(row.get("comparisons")) and all(v is True for v in row["comparisons"].values())
        elif row["case"]=="static_initial_effect":
            good=good and row.get("all_boundary_words_changed") is True and row["max_absolute_difference"]>0
        save("static_"+row["case"],row,good)
    for row in refusals:
        error=row.get("error")
        good=(row.get("passed") is True and type(error) is dict
              and error.get("type") in ("ValueError","TypeError")
              and row["expected_message_fragment"].lower() in error.get("message","").lower()
              and row.get("new_forward_calls")==0 and row.get("new_pullbacks")==0)
        save("refusal_"+row["case"],row,good)
    save("readback_count",{"count":len(result.get("readback_rows",[])),
                          "names":[r.get("capture") for r in result.get("readback_rows",[])]},
         len(result.get("readback_rows",[]))==45
         and len({r["capture"] for r in result["readback_rows"]})==45)
    return {"fd_comparisons_recomputed_from_saved_scalar_values":len(fd),
        "critic_sums_recomputed_from_saved_scalar_components":len(critic),
        "critic_component_values_read":sum(r["components"] for r in critic),
        "saved_static_checks_read":len(static),"saved_identity_refusals_read":len(refusals),
        "max_saved_fd_absolute_error":result["max_fd_absolute_error"],
        "max_saved_fd_scaled_error":result["max_fd_scaled_error"],
        "numeric_tensors_reexecuted":False,"model_or_adjoint_replays":0,
        "exp_log_solver_or_codec_recomputations":0,
        "saved_static_word_comparisons_are_read_not_physics_replayed":True,
        "original_overall_status":"FAILED"}
