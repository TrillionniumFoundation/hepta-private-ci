"""One closed-parent saved-value pass; no NPZ, model, gradient, optimizer or exp/log."""
from pathlib import Path
from saved_error_budget import Work,need
from saved_error_rows import Fold,identical
from saved_error_streams import Originals
from saved_error_admission import classify,sequence,SCIENCE_ROOT,SOURCE_ROOT,SOURCE_PIN
from e96_saved_control import expected_files


def safe_manifest(value):
    need(type(value) is dict and 1<=len(value)<=1500,"finite_original_manifest")
    for name,pin in value.items():
        need(type(name) is str and not Path(name).is_absolute() and ".." not in Path(name).parts
             and str(Path(name))==name and type(pin) is dict and set(pin)=={"bytes","sha256"}
             and type(pin["bytes"]) is int and 0<=pin["bytes"]<=1<<27
             and type(pin["sha256"]) is str and len(pin["sha256"])==64
             and all(c in "0123456789abcdef" for c in pin["sha256"]),"ordinary_fixed_manifest_member")
    need(sum(v["bytes"] for v in value.values())<=4<<30,"original_full_output_byte_cap")


def execute(inputs,auth,reads,outputs,parse,checkpoint,progress):
    need(type(progress) is dict and not progress,"fresh_saved_error_progress")
    progress.update(complete=False,analysis_admitted=False,trials=[],active=None,arithmetic=None)
    need(inputs["schema"]=="hepta.e96.saved-error.original-inputs.v1"
         and inputs["root"]==SCIENCE_ROOT and inputs["source_root"]==SOURCE_ROOT
         and identical(inputs["source_freeze"],SOURCE_PIN)
         and inputs["eta"]==5 and identical(inputs["epsilon"],[1,512])
         and inputs["parameter_dimension"]==96,"fixed_original_run_and_objective")
    manifest_raw,manifest_pin=reads.read(Path(SCIENCE_ROOT)/"MANIFEST.json",inputs["manifest"],1<<17)
    manifest=parse(manifest_raw);safe_manifest(manifest)
    need("MANIFEST.json" not in manifest and identical(manifest,inputs["files"]),
         "same_original_full_manifest_not_a_subset")
    original=Originals(SCIENCE_ROOT,manifest,reads,parse,checkpoint)
    outputs.state_getters["original_input_IO_progress"]=lambda:{
        "files_attempted":len(original.seen),"streams_attempted":len(original.streams),
        "raw_data_bytes_returned":original.raw_data,"raw_sentinel_bytes_returned":original.raw_sentinel,
        "cleanup_failures":list(original.cleanup_failures)}
    parent=original.json("RESULT.json")
    admission=classify(auth["original_H"],parent)
    outputs.save("ORIGINAL_ADMISSION.json",dict(admission,original_manifest=manifest_pin,
        original_parent_identity=manifest["RESULT.json"],new_H_observed_here=False))
    progress["analysis_admitted"]=admission["analysis_admitted"]
    if not admission["analysis_admitted"]:
        progress.update(complete=True,status=admission["status"],input_IO=original.report())
        return dict(complete=True,status=admission["status"],analysis_admitted=False,
                    original_H_changed=False,new_model_AD_LP_exp_log_calls=0)
    w=Work(checkpoint)
    outputs.state_getters["arithmetic"]=w.report
    try:
        child_request=original.json("CHILD_REQUEST.json");argv=child_request["argv"]
        need(type(argv) is list and all(type(v) is str for v in argv),"actual_child_argv")
        for flag,value in (("--root",SOURCE_ROOT),("--freeze-sha256",SOURCE_PIN["sha256"]),
                           ("--phase","science"),("--output",SCIENCE_ROOT+"/science")):
            need(argv.count(flag)==1 and argv.index(flag)+1<len(argv)
                 and argv[argv.index(flag)+1]==value,"actual_child_bound_to_frozen_source:"+flag)
        inner=original.json("science/RESULT.json");driver=original.json("science/DRIVER_RESULT.json")
        inner_manifest=original.json("science/MANIFEST.json")
        all_inner={name[len("science/"):]:pin for name,pin in manifest.items() if name.startswith("science/")}
        need(identical(parent["science"]["files"],all_inner)
             and identical(inner_manifest,{name:pin for name,pin in all_inner.items() if name!="MANIFEST.json"}),
             "original_outer_inner_manifests_and_parent_join")
        need(inner["schema"]=="hepta.e96.robust-vertex-backtrack-result.v1"
             and all(inner[k] is True for k in ("passed","work_plan_validated","cheap_then_CE_enabled",
                                               "physical_baseline_cache_enabled"))
             and inner["failure"] is None and inner["io_before_final_result"]["errors"]==[]
             and driver["passed"] is True and driver["phase"]=="science" and driver["science_called"] is True
             and driver["first_error"] is None and driver["errors"]==driver["io_after_result"]["errors"]==[]
             and identical(driver["identity_before"],driver["identity_after"]),"complete_original_child_execution")
        trials=inner["trials"]
        need(type(trials) is list and len(trials)<=24 and set(all_inner)==expected_files(trials),
             "complete_original_trial_file_set_including_unread_arrays")
        ids_record=original.json("science/INPUT_ORDER.json");ids=ids_record["ids"]
        need(type(ids) is list and len(ids)==len(set(ids))==512 and all(type(v) is int for v in ids)
             and identical(ids_record["indices"],list(range(512))) and ids_record["unexposed_holdout"] is False,
             "same_retained_input_order_no_new_holdout")
        candidates=original.json("science/CANDIDATE_PLAN.json")
        need(candidates["schema"]=="hepta.e96.fixed-robust-word-candidates.v1"
             and candidates["parameter_dimension"]==96 and candidates["radius"]=="1/16"
             and candidates["box_norm"]=="infinity" and identical(candidates["k"],list(range(8)))
             and candidates["schedule"]=="k-major_then_seed_ascending"
             and candidates["new_model_evaluations_here"]==candidates["new_gradient_calls"]==0,
             "unchanged_candidate_plan_and_step_grid")
        search=original.json("science/SEARCH_RESULT.json")
        need(identical(search,inner["search"]),"same_original_saved_search")
        selection=sequence(search,trials)
        need(identical(parent["science"]["acceptance"],
                       {key:value is not None for key,value in selection["selected"].items()}),
             "same_parent_first_acceptance_flags")
        outputs.save("ORIGINAL_SELECTION.json",selection)
        for position,entry in enumerate(trials):
            checkpoint()
            seed,k=entry["seed"],entry["k"];prefix="science/"+str(seed)+"/k"+str(k)+"/"
            need(entry["prefix"]==prefix[len("science/"):]
                 and all(entry[name] is True for name in ("complete","restored","observer_restored",
                                                         "gradients_clean","evidence_closed"))
                 and entry["failure"] is None and entry["cleanup_errors"]==[]
                 and entry["partial_preservation"] is None,"complete_actual_trial_before_diagnostic")
            summary=original.json(prefix+"SUMMARY.json");decision=original.json(prefix+"DECISION.json")
            proposal=original.json(prefix+"PROPOSAL.json");saved_trial=original.json(prefix+"TRIAL_RESULT.json")
            need(identical(saved_trial,entry) and identical(summary,entry["summary"])
                 and identical(decision,entry["decision"])
                 and identical(proposal,candidates["candidates"][str(seed)][k]),
                 "all_original_trial_records_same_bytes_and_semantics")
            fold=Fold(seed,k,ids,summary,decision,proposal,w)
            stem="S"+str(seed)+"_k"+str(k)
            progress["active"]={"seed":seed,"k":k,"trial_index":position,"physical_rows":0,
                                "CE_rows":0,"closed":False}
            outputs.open_rows(stem+"_ROWS.jsonl")
            for start in range(0,512,32):
                ce=[]
                if fold.enabled:
                    original.rows(prefix+"CE_TRACE_"+str(start).zfill(3)+".jsonl.gz",
                                  lambda index,row:ce.append(row))
                    need(len(ce)==32,"complete_same_CE_volume_before_join")
                def add(index,row):
                    need(fold.rows==start+index,"global_row_order_across_volumes")
                    answer=fold.add(row,ce[index] if fold.enabled else None)
                    outputs.append_row(stem+"_ROWS.jsonl",answer)
                    progress["active"]["physical_rows"]=fold.rows
                    progress["active"]["CE_rows"]=len(fold.moments)
                original.rows(prefix+"TRACE_"+str(start).zfill(3)+".jsonl.gz",add)
                outputs.finish_volume(stem+"_ROWS.jsonl")
                outputs.checkpoint_progress()
            outputs.close_rows(stem+"_ROWS.jsonl")
            result=fold.finish()
            result.update(original_summary_pin=manifest[prefix+"SUMMARY.json"],
                          original_decision_pin=manifest[prefix+"DECISION.json"],
                          original_proposal_pin=manifest[prefix+"PROPOSAL.json"],
                          original_parent_role_receipt_pin=manifest["PARENT_MIXED_ROLE_RESULT.json"],
                          physical_arrays_reverified_here=False)
            pin=outputs.save(stem+"_DIAGNOSTIC.json",result)
            progress["trials"].append({"seed":seed,"k":k,"rows":fold.rows,
                "CE_evaluated":fold.enabled,"original_accepted":result["original_accepted"],
                "new_fixed_epsilon_status":result["fixed_epsilon_diagnostic"]["root_status"],
                "diagnostic":pin})
            progress["active"]["closed"]=True
            progress["active"]=None
            outputs.checkpoint_progress()
        need(all(v["complete"] for v in original.seen.values())
             and all(v["complete"] and v["eof_checked"] for v in original.streams)
             and not original.cleanup_failures and original.raw_sentinel==0,
             "all_consumed_original_streams_closed")
        progress.update(complete=True,status="saved_diagnostics_complete")
        return {"complete":True,"status":"saved_diagnostics_complete","analysis_admitted":True,
            "selection":selection,"trials":list(progress["trials"]),
            "original_trials":len(trials),"word_slots_numerically_consumed":len(trials),
            "all_planned_word_slots_byte_bound":24,
            "CE_evaluated_trials":sum(v["CE_evaluated"] for v in progress["trials"]),
            "original_member_count":len(manifest)+1,"original_unread_members":[name for name in manifest if name not in original.seen],
            "original_NPZ_and_other_unread_members_rehashed_here":False,
            "new_model_AD_LP_exp_log_calls":0,"old_selection_or_five_gates_changed":False}
    finally:
        progress["arithmetic"]=w.report()
        progress["input_IO"]=original.report()
