"""Bind the closed posthoc CE without relabeling the earlier physical experiment."""
from pathlib import Path
from exact_cost import need
from external_ce_admission import unique_json
from external_ce_rows import TRIALS

CE_ROOT=Path("/home/qian-qi/.cache/ndu-usps-external-saved-ce-result-282018167c22-v1/result_v1")
CE_JOB="1a2abdcf525-d253-23bb0"
CE_DIGEST="feef86497eec917e28989c6462e60e531a692ee60c58bf5a101500923ab50f4c"
CE_MANIFEST=dict(bytes=2304,sha256="71602642aa2840a118ce0af1b05d66f76efea5f4ce1b632bd07f9f9b005fdf80")
CE_RESULT=dict(bytes=258003,sha256="55d9658c856e8eb77a873d2834fa976d75909a2ab87b6c3719c45f3eaaa50356")


def names():
    found={"MANIFEST.json","RESULT.json","RUNTIME_BEFORE.json","RUNTIME_AFTER.json"}
    for seed,k in TRIALS:
        found.update(str(seed)+"_k"+str(k)+"_"+suffix for suffix in
            ("NEW_CE_ROWS.jsonl","NEW_MOMENTS.json","NEW_CE_SUMMARY.json"))
    return found


def admit(plan,physical_plan,physical,runtime,read):
    need(plan["schema"]=="ndu.external-moment-decomposition.prior-posthoc.v1"
         and plan["original_root"]==str(CE_ROOT) and plan["trials"]==[list(v) for v in TRIALS]
         and plan["eta"]==5 and set(plan["files"])==names() and len(plan["files"])==13
         and plan["files"]["MANIFEST.json"]==CE_MANIFEST
         and plan["files"]["RESULT.json"]==CE_RESULT,"fixed_closed_posthoc_identity")
    h=plan["actual_H"]
    need(set(h)=={"job_id","request_digest","exit_code","output_complete","output_durable",
                 "terminal_status_confirmed","stdout_eof","stderr_eof"}
         and h["job_id"]==CE_JOB and h["request_digest"]==CE_DIGEST
         and type(h["exit_code"]) is int and h["exit_code"]==0
         and all(h[k] is True for k in ("output_complete","output_durable","terminal_status_confirmed",
                                       "stdout_eof","stderr_eof")),"closed_original_posthoc_H0")
    mf=unique_json(read("MANIFEST.json"))
    need(mf["schema"]=="ndu.external-saved-posthoc-CE.outputs.v1" and len(mf["files"])==19
         and all(mf["files"][name]==pin for name,pin in plan["files"].items() if name!="MANIFEST.json"),
         "complete_posthoc_manifest_and_thirteen_selected_pins")
    result=unique_json(read("RESULT.json"));diagnosis=result["diagnosis"]
    need(result["schema"]=="ndu.external-saved-posthoc-CE.result.v1"
         and result["status"]=="complete" and result["complete"] is True
         and result["first_failure"] is None and result["cleanup_failures"]==[]
         and result["runtime_first_last_files_equal"] is True
         and result["source_before"]==result["source_after"]==plan["source_files"]
         and len(plan["source_files"])==31
         and plan["source_files"]["SOURCE_MANIFEST.json"]=={
             "bytes":3674,"sha256":"0b5eec54126b62c1d22a948acb027546106e9108c02944303111180e82d790fa"},
         "closed_posthoc_result_source_and_failure_state")
    need(diagnosis["complete"] is diagnosis["input_identity_final"] is
         diagnosis["all_required_payloads_and_original_metadata_verified"] is True
         and diagnosis["fixed_pairs"]==[list(v) for v in TRIALS]
         and diagnosis["input_pins"]==physical_plan["files"]
         and result["partial_state"]["input_pins_before"]==
             result["partial_state"]["input_pins_after"]==physical_plan["files"]
         and result["partial_state"]["input_metadata_before"]==
             result["partial_state"]["input_metadata_after"]
         and result["partial_state"]["source_final_read_failures"]==[],
         "same_complete_original_physical_inputs_consumed_by_posthoc")
    need(result["new_exp_log_calls"]==dict(exp_interval_calls=43008,log_interval_calls=6150,
                                         CE_interval_calls=6150)
         and result["new_model_calls"]==result["new_reverse_API_calls"]==result["new_LP_solves"]==0
         and result["new_parameter_selection"] is result["original_gates_changed"] is False
         and result["new_reference_Armijo"] is None
         and result["new_reference_Armijo_status"]=="not_evaluated",
         "old_posthoc_costs_and_unchanged_historical_scope")
    work=diagnosis["new_interval_work"]
    need(work["active"] is work["first_rejection"] is None and work["cleanup_failures"]==[]
         and work["started"]==dict(pair=1536,root=3) and work["event_count"]==1539
         and work["proof"]==dict(new_reward_exp_keys=43008,new_qplus_CE_interval_calls=3072)
         and work["actual_original_COUNTS"]["exp_interval_calls"]==43008
         and physical["parent_saved_payload_keys"]==43008,"complete_original_fresh_pair_exp_work")
    runtime_docs={name:unique_json(read(name)) for name in ("RUNTIME_BEFORE.json","RUNTIME_AFTER.json")}
    need(runtime_docs["RUNTIME_BEFORE.json"]["files"]==
         runtime_docs["RUNTIME_AFTER.json"]["files"]==runtime["files"],
         "same_original_posthoc_stdlib_runtime_bytes")
    trials={};key_total=0
    for position,(seed,k) in enumerate(TRIALS):
        prefix=str(seed)+"_k"+str(k)+"_";key=str(seed)+"/k"+str(k)
        moments=unique_json(read(prefix+"NEW_MOMENTS.json"))
        summary=unique_json(read(prefix+"NEW_CE_SUMMARY.json"))
        raw=read(prefix+"NEW_CE_ROWS.jsonl");lines=raw.splitlines(keepends=True)
        need(len(lines)==512 and all(line.endswith(b"\n") and len(line)<=8192 for line in lines),
             "all_complete_closed_posthoc_pair_lines")
        rows=[unique_json(line) for line in lines]
        need(moments["schema"]=="ndu.external-saved-posthoc-CE.moments.v1"
             and moments["seed"]==summary["seed"]==seed and moments["k"]==summary["k"]==k
             and moments["input_ids"]==summary["input_ids"]==physical["ids"]
             and len(moments["rows"])==summary["rows"]==512
             and moments["same_weight_for_both_endpoints"] is True
             and summary["schema"]=="ndu.external-saved-posthoc-CE.trial.v1"
             and summary["original_decision"]==physical["trials"][key]["decision"]
             and summary["original_CE_status"]=="not_evaluated"
             and summary["original_gates_changed"] is summary["new_candidate_selection"] is False
             and summary["new_reference_Armijo"] is None,"same_posthoc_trial_and_original_decision")
        retained=diagnosis["trials"][position]
        need(retained["seed"]==seed and retained["k"]==k
             and retained["uniform_classification"]==summary["uniform_gain_classification"]
             and retained["uniform_gain"]==summary["root_net_CE_gain"],
             "same_saved_posthoc_uniform_conclusion")
        for index,row in enumerate(rows):
            need(row["seed"]==seed and row["k"]==k and row["input_index"]==index
                 and row["identifier"]==physical["ids"][index]
                 and type(row["new_exp_keys"]) is int and 1<=row["new_exp_keys"]<=640,
                 "fixed_posthoc_row_key_reservation_order")
            key_total+=row["new_exp_keys"]
        trials[key]=dict(rows=rows,moments=moments["rows"],summary=summary)
    need(key_total==43008,"all_saved_pair_keys_before_any_new_exp")
    return dict(trials=trials,actual_H=h,selected_posthoc_pins=plan["files"],
        prior_exp_log_costs=result["new_exp_log_calls"],prior_complete_source=plan["source_files"],
        source_runtime_originals_closed=True)
