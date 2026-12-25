"""Read only the closed external result; evaluate every fixed pair without selection."""
import struct
from exact_cost import need
from baseline_io import STAT
from bounded_npz import integers
from npz_ce_budget import IntervalWork
from saved_error_budget import Work
from external_ce_rows import TRIALS,LAYOUTS,PayloadWork,count_words,packet
from external_ce_math import ExternalCEFold,robust_root
from external_ce_admission import ORIGINAL,admit


def fragments(values):
    def function(raw,name):
        text=raw.decode("utf-8")
        start=text.index("def "+name+"(")
        stops=[i for marker in ("\n\ndef ","\n\nclass ") if (i:=text.find(marker,start+1))>=0]
        return text[start:min(stops) if stops else len(text)].strip()
    current=values["source/saved_ce_functions.py"]
    for name,origin in (("bump","row_metrics"),("interval_score","row_metrics"),
                        ("actual_moment","root_acceptance")):
        need(function(current,name)==function(values["references/"+origin+".py"],name),
             "unchanged_original_pure_function:"+name)


def execute(plan,observation,values,reads,outputs,checkpoint):
    fragments(values)
    seen={};after={};metadata_first={};metadata_last={};cleanup=[]
    outputs.state.update(input_pins_before=seen,input_pins_after=after,
                         input_metadata_before=metadata_first,input_metadata_after=metadata_last,
                         source_final_read_failures=cleanup,active_trial=None,completed_trials=[])
    budget=IntervalWork(checkpoint);payload=PayloadWork(checkpoint)
    arithmetic=Work(checkpoint,{"fraction_operations":4000,"integer_operations":30000,
                                "input_integer_checks":45000})
    outputs.state_getters.update(new_interval_work=budget.report,new_payload_work=payload.report,
                                 new_robust_work=arithmetic.report)
    def stamp(name):
        value=(ORIGINAL/name).lstat()
        return {key:getattr(value,key) for key in STAT}
    def read(name):
        need(name in plan["files"] and name not in seen,"once_each_original_external_input")
        before=stamp(name)
        raw,pin=reads.read(ORIGINAL/name,plan["files"][name],4<<20)
        need(stamp(name)==before,"outer_input_metadata_matches_stable_read")
        seen[name]=pin;metadata_first[name]=before
        return raw
    result=primary=None
    try:
        admission=admit(plan,observation,read)
        ids=admission["ids"]
        outputs.save("INPUT_ADMISSION.json",{
            "schema":"ndu.external-saved-posthoc-CE.admitted.v1","actual_H":observation["actual_H"],
            "original_source_wrapper":admission["original_source_wrapper"],
            "original_input_pins":plan["files"],"fixed_pairs":[list(v) for v in TRIALS],
            "input_ids":ids,"original_work_not_recharged_as_new":admission["original_work"],
            "parent_payload_keys":admission["parent_saved_payload_keys"],
            "parent_law_reward_full_check_consumed":True,"original_gates_changed":False})
        outputs.open_rows("NPZ_MEMBERS.jsonl")
        for seed,k in TRIALS:
            key=str(seed)+"/k"+str(k);prefix=str(seed)+"_k"+str(k)
            outputs.state["active_trial"]={"seed":seed,"k":k,"rows_complete":0,"phase":"new_CE"}
            fold=ExternalCEFold(seed,k,ids,budget,checkpoint)
            stream=prefix+"_NEW_CE_ROWS.jsonl";outputs.open_rows(stream)
            for start in range(0,512,32):
                checkpoint()
                name="science/"+key+"/ARRAYS_"+str(start).zfill(3)+".npz"
                raw=read(name)
                selected,members=reads.selected(raw,admission["inventory"],LAYOUTS,checkpoint)
                need(integers(selected["ids.npy"])==ids[start:start+32]
                     and integers(selected["input_index.npy"])==list(range(start,start+32)),
                     "complete_external_volume_ID_order")
                outputs.append_row("NPZ_MEMBERS.jsonl",{
                    "seed":seed,"k":k,"start":start,"original_relative":name,
                    "archive":seen[name],"selected":members,"inventory_count":len(admission["inventory"])})
                words=count_words(selected)
                for local in range(32):
                    index=start+local
                    row=fold.add(index,ids[index],packet(local,selected,words,payload))
                    row.update(evaluation_domain="fixed_external_512",original_archive=seen[name])
                    outputs.append_row(stream,row)
                    outputs.state["active_trial"]["rows_complete"]=index+1
                outputs.finish_volume(stream);outputs.finish_volume("NPZ_MEMBERS.jsonl")
                outputs.checkpoint_progress()
            retained=admission["trials"][key]
            summary=fold.finish(retained["summary"],retained["decision"])
            root=robust_root(fold.saved_moments,ids,arithmetic,checkpoint)
            summary["new_fixed_epsilon_root"]=root
            summary["original_cheap_values_and_negative_rows"]={
                field:retained["summary"][field] for field in
                ("mean_before","mean_after","mean_delta","negative_counts","negative_rows")}
            outputs.save(prefix+"_NEW_CE_SUMMARY.json",summary)
            outputs.save(prefix+"_NEW_MOMENTS.json",{
                "schema":"ndu.external-saved-posthoc-CE.moments.v1","seed":seed,"k":k,
                "input_ids":ids,"rows":fold.saved_moments,"same_weight_for_both_endpoints":True})
            outputs.save(prefix+"_NEW_ROBUST.json",root)
            outputs.close_rows(stream)
            outputs.state["completed_trials"].append({
                "seed":seed,"k":k,"uniform_gain":summary["root_net_CE_gain"],
                "uniform_classification":summary["uniform_gain_classification"],
                "fixed_epsilon_classification":root["classification"]})
            outputs.state["active_trial"]=None
        outputs.close_rows("NPZ_MEMBERS.jsonl")
        budget.require_complete();payload.complete()
        need(budget.proof["new_reward_exp_keys"]==admission["parent_saved_payload_keys"],
             "new_exp_keys_equal_original_parent_all_fresh_pair_keys")
        need(arithmetic.first_failure is None and arithmetic.attempted==arithmetic.returned,
             "all_registered_new_robust_operations_returned")
        outputs.save("INTERVAL_WORK.json",budget.report(details=True))
        need(seen==plan["files"],"every_predeclared_original_input_consumed")
        result={"complete":True,"fixed_pairs":[list(v) for v in TRIALS],
                "trials":list(outputs.state["completed_trials"]),"input_pins":seen,
                "input_identity_final":False,"old_CE_values_were_available":False,
                "all_required_payloads_and_original_metadata_verified":True,
                "new_interval_work":budget.report(),"new_payload_work":payload.report(),
                "new_robust_work":arithmetic.report(),"original_gates_changed":False,
                "new_model_calls":0,"new_AD_calls":0,"new_LP_calls":0,
                "new_direction_calls":0,"new_candidate_selection":False,
                "new_reference_Armijo":None,"new_reference_Armijo_status":"not_evaluated"}
    except BaseException as error:
        primary=error
    finally:
        for name in sorted(seen):
            try:
                _,after[name]=reads.read(ORIGINAL/name,plan["files"][name],4<<20)
                metadata_last[name]=stamp(name)
                need(metadata_last[name]==metadata_first[name],"same_original_input_inode_at_final_pass")
            except BaseException as error:
                item={"path":name,"type":type(error).__name__,"message":str(error)}
                cleanup.append(item)
                if primary is None:primary=error
                else:primary.add_note(str(item))
        if primary is None:
            try:need(seen==after==plan["files"],"all_input_first_and_last_pins_equal")
            except BaseException as error:primary=error
    if primary is not None:raise primary
    result["input_identity_final"]=True
    outputs.checkpoint_progress()
    return result
