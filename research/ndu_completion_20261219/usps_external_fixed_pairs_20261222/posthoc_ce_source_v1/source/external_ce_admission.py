"""Only the closed external evaluation is a source; all original failures remain recorded."""
import json
from pathlib import Path
from exact_cost import need
from external_ce_rows import TRIALS

ORIGINAL=Path("/home/qian-qi/.cache/ndu-usps-train-external-evaluation-runtime-282018167c22-v1/science_run_v1")
H_JOB="1a2aba86cc6-d253-235a1"
H_DIGEST="6514f14ddf02507cff219aa8b8a7d09d3711d4858a64346ffae48d18ab523079"
METADATA=("MANIFEST.json","RESULT.json","science/RESULT.json","science/DRIVER_RESULT.json",
          "science/MANIFEST.json","science/INPUT_ORDER.json","science/EXTERNAL_BINDINGS.json",
          "science/EXTERNAL_INPUT_ADMISSION.json","PARENT_ARRAY_PLAN.json","PARENT_ARRAY_RESULT.json",
          "PARENT_BASELINE_RESULT.json","PARENT_MIXED_ROLE_RESULT.json","PARENT_ROBUST_RESULT.json",
          "WORK_COMPARISON.json")
TRIAL_FILES=("SUMMARY.json","DECISION.json","TRIAL_RESULT.json","PROPOSAL.json","CANDIDATE_BIAS.npz")


def unique_json(raw):
    def pairs(values):
        answer={}
        for key,value in values:
            need(key not in answer,"unique_saved_JSON_key");answer[key]=value
        return answer
    def bad(word):raise ValueError("nonfinite_saved_JSON:"+word)
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=bad)


def expected_inputs():
    names=set(METADATA)
    for seed,k in TRIALS:
        prefix="science/"+str(seed)+"/k"+str(k)+"/"
        names.update(prefix+name for name in TRIAL_FILES)
        names.update(prefix+"ARRAYS_"+str(start).zfill(3)+".npz" for start in range(0,512,32))
    return names


def admit(plan,observation,read):
    need(plan["schema"]=="ndu.external-saved-posthoc-CE.inputs.v1"
         and plan["original_root"]==str(ORIGINAL) and plan["trials"]==[list(v) for v in TRIALS]
         and set(plan["files"])==expected_inputs() and len(plan["files"])==77
         and plan["new_exp_log_enabled"] is True and plan["original_decisions_rewritten"] is False,
         "fixed_external_posthoc_input_set")
    h=observation["actual_H"]
    need(h["job_id"]==H_JOB and h["request_digest"]==H_DIGEST
         and type(h["exit_code"]) is int and h["exit_code"]==0
         and all(h[key] is True for key in ("output_complete","output_durable",
                 "terminal_status_confirmed","stdout_eof","stderr_eof")),
         "root_observed_closed_external_H0")
    docs={name:unique_json(read(name)) for name in METADATA}
    manifest=docs["MANIFEST.json"]
    need(type(manifest) is dict and len(manifest)==144
         and all(manifest[name]==pin for name,pin in plan["files"].items() if name!="MANIFEST.json"),
         "complete_outer_manifest_exact_selected_paths_and_bytes")
    outer,inner,driver=(docs[name] for name in ("RESULT.json","science/RESULT.json","science/DRIVER_RESULT.json"))
    need(outer["passed"] is True and type(outer["actual_child_exit"]) is int
         and outer["actual_child_exit"]==0 and outer["output_complete"] is True
         and outer["first_error"] is None and outer["errors"]==outer["io_errors"]==[]
         and outer["timed_out"] is False and outer["descendant_cleanup"]["complete"] is True,
         "complete_outer_parent_execution")
    need(outer["identity_before"]==outer["identity_after"]==driver["identity_before"]==driver["identity_after"]
         and outer["identity_before"]["source"]==observation["original_source_wrapper"]
         and driver["passed"] is True and driver["first_error"] is driver["worker_failure"] is None
         and driver["errors"]==[] and driver["science_called"] is True,
         "whole_source_wrapper_and_runtime_identity_stable_in_original_run")
    need(inner["schema"]=="ndu.external-fixed-three.actual-result.v1" and inner["passed"] is True
         and inner["failure"] is None and inner["fixed_pairs"]==[list(v) for v in TRIALS]
         and inner["remaining_fixed_pairs"]==[] and inner["eta"]==5
         and inner["evaluated_source_rows"]==512 and inner["full_source_rows"]==7291
         and inner["new_reverse_API_calls"]==inner["new_direction_calls"]==inner["optimizer_steps"]==0
         and inner["new_parameter_selection"] is inner["old_results_modified"] is False
         and inner["interval_work"]=={},"fixed_external_result_no_original_CE_or_new_selection")
    inner_manifest=docs["science/MANIFEST.json"]
    need(all(manifest["science/"+name]==pin for name,pin in inner_manifest.items()),
         "whole_inner_and_outer_manifest_join")
    order=docs["science/INPUT_ORDER.json"]
    need(order["ids"]==list(range(4000000,4000512)) and order["indices"]==list(range(512))
         and order["source_rows"]==7291 and order["evaluated_rows"]==512
         and order["unexposed_holdout"] is False,"fixed_512_external_context_order_no_holdout_claim")
    admission=docs["science/EXTERNAL_INPUT_ADMISSION.json"]
    need(admission["complete"] is admission["loaded"] is True
         and admission["fixed_three_pairs"]==[list(v) for v in TRIALS]
         and inner["external_input_admission"]==admission
         and inner["external_bindings"]==docs["science/EXTERNAL_BINDINGS.json"],
         "original_fixed_checkpoint_and_external_input_bindings")
    arrays=docs["PARENT_ARRAY_RESULT.json"];array_plan=docs["PARENT_ARRAY_PLAN.json"]
    need(arrays["complete"] is True and arrays["active"] is arrays["close_error"] is None
         and arrays["cleanup_failures"]==[] and arrays["pair_rows"]==1536
         and len(arrays["volumes"])==48 and arrays["registered_work"]["saved_CE_payloads_checked"]==3072
         and arrays["registered_work"]["saved_law_integer_products"]==1443840
         and array_plan["maximum_volumes"]==48 and len(array_plan["inventory"])==64
         and len(set(array_plan["inventory"]))==64
         and array_plan["volume_order"]==[dict(seed=s,k=k,start=i) for s,k in TRIALS for i in range(0,512,32)],
         "original_parent_full_saved_law_and_reward_check")
    for volume,expected in zip(arrays["volumes"],array_plan["volume_order"]):
        name=str(expected["seed"])+"/k"+str(expected["k"])+"/ARRAYS_"+str(expected["start"]).zfill(3)+".npz"
        need(volume["relative"]==name and volume["archive_identity"]==plan["files"]["science/"+name],
             "parent_checked_each_exact_archive")
    baseline=docs["PARENT_BASELINE_RESULT.json"];roles=docs["PARENT_MIXED_ROLE_RESULT.json"]
    robust=docs["PARENT_ROBUST_RESULT.json"];work=docs["WORK_COMPARISON.json"]
    need(baseline["complete"] is roles["complete"] is robust["complete"] is True
         and baseline["parent_first_error"] is roles["parent_first_error"] is robust["parent_first_error"] is None
         and baseline["cleanup_failures"]==roles["cleanup_failures"]==robust["cleanup_failures"]==[]
         and baseline["physical_baseline_rows"]==1536 and baseline["origin_rows"]==baseline["hit_rows"]==0
         and roles["role_calls"]==6207 and roles["parameter_copies"]==12414
         and robust["pending_trial_rows"]=={} and robust["new_exp_log_model_calls"]==0,
         "all_original_parent_checks_closed")
    need(work["all_checks_pass"] is True and len(work["checks"])==115 and all(value["equal"] is True for value in work["checks"])
         and work["differences"]==[] and work["CE_evaluated_trials"]==0
         and work["actual_evaluated_exp_keys"]==0 and work["cheap_rejected_trials"]==3,
         "original_actual_work_and_CE_skipped_scope")
    trials={}
    need(len(inner["trials"])==len(roles["records"])==3,"all_three_original_trials")
    for position,(seed,k) in enumerate(TRIALS):
        key=str(seed)+"/k"+str(k);prefix="science/"+key+"/"
        summary=unique_json(read(prefix+"SUMMARY.json"));decision=unique_json(read(prefix+"DECISION.json"))
        trial=unique_json(read(prefix+"TRIAL_RESULT.json"))
        read(prefix+"PROPOSAL.json");read(prefix+"CANDIDATE_BIAS.npz")
        need(trial==inner["trials"][position] and trial["summary"]==summary and trial["decision"]==decision
             and trial["seed"]==seed and trial["k"]==k and trial["prefix"]==key+"/"
             and all(trial[name] is True for name in ("complete","evidence_closed","restored",
                      "observer_restored","gradients_clean"))
             and trial["failure"] is None and trial["cleanup_errors"]==[]
             and trial["witnesses_compared"]==10,"complete_fixed_trial_and_cleanup")
        need(decision["seed"]==seed and decision["selected_k"]==k and summary["seed"]==seed
             and summary["rows"]==512 and summary["input_ids"]==order["ids"]
             and decision==robust["decisions"][key]==outer["science"]["external_comparisons"][str(seed)],
             "same_original_fixed_candidate_decision")
        need(summary["CE_evaluation_status"]=="not_evaluated" and summary["CE_rows_completed"]==0
             and decision["new_domain_Armijo"] is None and decision["new_domain_Armijo_status"]=="not_evaluated"
             and decision["production_adopted"] is False
             and decision["external_eight_conjunction"] is decision["external_eight_evaluated"] is False,
             "preserve_original_negative_gates_and_unknown_Armijo")
        role=roles["records"][position]
        need(role["complete"] is True and role["seed"]==seed and role["k"]==k
             and role["archive"]==plan["files"][prefix+"CANDIDATE_BIAS.npz"]
             and role["candidate_identity"]==outer["science"]["candidates"][key],
             "same_saved_96_word_candidate_not_a_new_proposal")
        trials[key]={"summary":summary,"decision":decision}
    return {"ids":order["ids"],"inventory":set(array_plan["inventory"]),"trials":trials,
            "parent_saved_payload_keys":arrays["total_keys"],"original_work":inner["actual_work"],
            "original_source_wrapper":observation["original_source_wrapper"]}
