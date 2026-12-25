"""One saved-data pass over all fixed pairs; no direction, model, CE or context selection."""
from exact_cost import need
from baseline_io import STAT
from bounded_npz import integers
from external_ce_rows import TRIALS,LAYOUTS,PayloadWork,count_words,packet
from external_ce_admission import ORIGINAL,admit as admit_physical
from moment_admission import CE_ROOT,admit as admit_posthoc
from moment_budget import MomentWork
from moment_fold import MomentFold
from moment_oracles import run as oracles


def execute(plan,observation,ce_plan,runtime,values,reads,outputs,checkpoint):
    seen={"physical":{},"posthoc":{}};after={"physical":{},"posthoc":{}}
    first_metadata={"physical":{},"posthoc":{}};last_metadata={"physical":{},"posthoc":{}}
    cleanup=[];oracle_state={};budget=MomentWork(checkpoint);payload=PayloadWork(checkpoint)
    outputs.state.update(input_pins_before=seen,input_pins_after=after,
        input_metadata_before=first_metadata,input_metadata_after=last_metadata,
        source_final_read_failures=cleanup,active_trial=None,completed_trials=[],oracle_complete=False)
    def oracle_report():
        return dict(events=oracle_state.get("events",[]),
            work=None if "work" not in oracle_state else oracle_state["work"]())
    outputs.state_getters.update(new_moment_work=lambda:budget.report(details=True),new_payload_work=payload.report,
                                new_oracle_work=oracle_report)
    roots={"physical":ORIGINAL,"posthoc":CE_ROOT}
    plans={"physical":plan["files"],"posthoc":ce_plan["files"]}
    def stamp(kind,name):
        value=(roots[kind]/name).lstat()
        return {key:getattr(value,key) for key in STAT}
    def read(kind,name):
        need(name in plans[kind] and name not in seen[kind],"once_each_fixed_moment_input")
        before=stamp(kind,name)
        raw,pin=reads.read(roots[kind]/name,plans[kind][name],4<<20)
        need(stamp(kind,name)==before,"stable_current_moment_input_metadata")
        seen[kind][name]=pin;first_metadata[kind][name]=before
        return raw
    result=primary=None
    try:
        physical=admit_physical(plan,observation,lambda name:read("physical",name))
        posthoc=admit_posthoc(ce_plan,plan,physical,runtime,lambda name:read("posthoc",name))
        ids=physical["ids"]
        outputs.save("INPUT_ADMISSION.json",dict(
            schema="ndu.external-moment-decomposition.admitted.v1",
            original_physical_H=observation["actual_H"],original_posthoc_H=posthoc["actual_H"],
            original_physical_input_pins=plan["files"],original_posthoc_input_pins=ce_plan["files"],
            fixed_pairs=[list(v) for v in TRIALS],input_ids=ids,
            original_source_wrapper=physical["original_source_wrapper"],
            original_posthoc_source=posthoc["prior_complete_source"],
            prior_exp_log_costs_not_new=posthoc["prior_exp_log_costs"],
            historical_gates_unchanged=True,original_CE_status="not_evaluated"))
        answer=oracles(checkpoint,oracle_state)
        outputs.state["oracle_complete"]=True;outputs.save("ORACLES.json",answer)
        outputs.open_rows("NPZ_MEMBERS.jsonl")
        for seed,k in TRIALS:
            key=str(seed)+"/k"+str(k);prefix=str(seed)+"_k"+str(k)
            retained=posthoc["trials"][key]
            fold=MomentFold(seed,k,ids,budget,checkpoint)
            rows_name=prefix+"_MOMENT_ROWS.jsonl";keys_name=prefix+"_KEYS.jsonl"
            vertices_name=prefix+"_VERTICES.jsonl"
            for name in (rows_name,keys_name,vertices_name):outputs.open_rows(name)
            outputs.state["active_trial"]=dict(seed=seed,k=k,rows_complete=0,phase="new_exp_and_decomposition")
            for start in range(0,512,32):
                checkpoint()
                name="science/"+key+"/ARRAYS_"+str(start).zfill(3)+".npz"
                raw=read("physical",name)
                selected,members=reads.selected(raw,physical["inventory"],LAYOUTS,checkpoint)
                need(integers(selected["ids.npy"])==ids[start:start+32]
                     and integers(selected["input_index.npy"])==list(range(start,start+32)),
                     "same_full_fixed_external_volume_ID_order")
                outputs.append_row("NPZ_MEMBERS.jsonl",dict(seed=seed,k=k,start=start,
                    original_relative=name,archive=seen["physical"][name],selected=members,
                    inventory_count=len(physical["inventory"])))
                words=count_words(selected)
                for local in range(32):
                    index=start+local
                    row,certificate=fold.add(index,ids[index],packet(local,selected,words,payload),
                                             retained["rows"][index],retained["moments"][index])
                    row["original_archive"]=seen["physical"][name]
                    for key_record in certificate:outputs.append_row(keys_name,key_record)
                    outputs.append_row(rows_name,row)
                    outputs.state["active_trial"]["rows_complete"]=index+1
                for stream in (rows_name,keys_name,"NPZ_MEMBERS.jsonl"):outputs.finish_volume(stream)
                outputs.checkpoint_progress()
            outputs.state["active_trial"]["phase"]="common_key_root_and_vertices"
            summary=fold.finish(retained["summary"],lambda row:outputs.append_row(vertices_name,row))
            outputs.save(prefix+"_DECOMPOSITION.json",summary)
            for name in (rows_name,keys_name,vertices_name):outputs.close_rows(name)
            outputs.state["completed_trials"].append(dict(seed=seed,k=k,rows=512,vertices=512,
                uniform_component_signs={name:value["sign"] for name,value in summary["uniform_components"].items()},
                fresh_pair_exp_keys=fold.total_keys))
            outputs.state["active_trial"]=None
        outputs.close_rows("NPZ_MEMBERS.jsonl")
        budget.require_complete();payload.complete()
        outputs.save("MOMENT_WORK.json",budget.report(details=True))
        need(seen==plans,"every_predeclared_physical_and_posthoc_input_consumed")
        result=dict(complete=True,fixed_pairs=[list(v) for v in TRIALS],
            trials=list(outputs.state["completed_trials"]),input_pins=seen,input_identity_final=False,
            all_required_payloads_and_original_metadata_verified=True,oracles_complete=True,
            new_moment_work=budget.report(),new_payload_work=payload.report(),
            original_gates_changed=False,new_model_calls=0,new_AD_calls=0,new_LP_calls=0,
            new_direction_calls=0,new_candidate_selection=False,new_log_calls=0,new_CE_calls=0,
            original_CE_status="not_evaluated",new_reference_Armijo=None,
            new_reference_Armijo_status="not_evaluated")
    except BaseException as error:
        primary=error
    finally:
        for kind in ("physical","posthoc"):
            for name in sorted(seen[kind]):
                try:
                    _,after[kind][name]=reads.read(roots[kind]/name,plans[kind][name],4<<20)
                    last_metadata[kind][name]=stamp(kind,name)
                    need(last_metadata[kind][name]==first_metadata[kind][name],
                         "same_current_input_metadata_at_final_pass")
                except BaseException as error:
                    item=dict(kind=kind,path=name,type=type(error).__name__,message=str(error))
                    cleanup.append(item)
                    if primary is None:primary=error
                    else:primary.add_note(str(item))
        if primary is None:
            try:need(seen==after==plans,"all_input_pins_equal_at_first_and_last_pass")
            except BaseException as error:primary=error
    if primary is not None:raise primary
    result["input_identity_final"]=True
    outputs.checkpoint_progress()
    return result
