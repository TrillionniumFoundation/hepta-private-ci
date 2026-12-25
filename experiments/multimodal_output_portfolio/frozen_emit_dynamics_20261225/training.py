"""One fixed synthetic fit cohort; no selection or evaluation generation here."""
import time
import numpy as np
from assessment import Evaluator
from candidates import save_model,candidate_order
from diagnostics import decomposition
from projected_search import search
from recording import write_json,identity
from settings import MAX_UPDATES,CHECKPOINT_UPDATES,PROFILE,REFERENCE_MANIFEST
from synthetic_contexts import generate


def run(store,anchor,reference,qualification):
    observed,split=generate("fit",reference.core.VISIBLE,reference.core.MISSING)
    np.save(store.root/"fit_observed.npy",observed,allow_pickle=False)
    write_json(store.root/"split.json",split)
    store.journal("before_fixed_emit3",split=split)
    evaluator=Evaluator(anchor,reference,observed)
    store.emit(evaluator.emit,observed)
    vector=anchor.free_vector()
    parameters=anchor.parameters_at(vector)
    records={"anchor":save_model(store.root,"models/anchor",parameters,anchor,0,0)}
    store.journal("before_anchor_tree",parameters_sha256=records["anchor"]["metadata"]["parameters_sha256"])
    base=evaluator.assess(parameters)
    store.assessment("anchor_full_tree",base,anchor,reference,full=True)
    current=base
    history=[]
    updates=iterations=0
    status="completed"
    for iteration in range(1,MAX_UPDATES+1):
        before=time.perf_counter()
        parameters=anchor.parameters_at(vector)
        name=f"iteration{iteration:02d}"
        store.journal("before_gradient",iteration=iteration)
        try:
            current=evaluator.assess(parameters,gradient=True)
            store.assessment(name+"_gradient",current,anchor,reference)
            ascent=-current.free_gradient
            evaluated={}
            def evaluate(candidate,index):
                candidate_parameters=anchor.parameters_at(candidate)
                trial_name=name+f"_trial{index:02d}"
                store.journal("before_trial",iteration=iteration,trial=index)
                try:
                    value=evaluator.assess(candidate_parameters)
                except Exception as error:
                    store.failure(trial_name+"_failure",error,candidate_parameters)
                    raise
                evaluated[index]=value
                return value
            def record(event,candidate,value):
                trial_name=name+f"_trial{event['trial']:02d}"
                if value is not None:
                    store.assessment(trial_name,value,anchor,reference)
                    write_json(store.root/trial_name/"decomposition.json",decomposition(base.paths,value.paths))
                else:
                    directory=store.root/trial_name
                    directory.mkdir()
                    if candidate is not None:
                        np.save(directory/"free_parameters.npy",candidate,allow_pickle=False)
                write_json(store.root/trial_name/"decision.json",event)
                store.journal("after_trial",iteration=iteration,**event)
            result=search(vector,ascent,current.metrics["root_recursive_utility"],
                          current.metrics["external_root_ce"],evaluate,record)
        except Exception as error:
            store.failure(name+"_failure",error,parameters)
            raise
        iterations=iteration
        row={"iteration":iteration,"status":result["status"],"before_parameters_sha256":current.metrics["parameters_sha256"],
             "current_utility":current.metrics["root_recursive_utility"],
             "current_external_root_ce":current.metrics["external_root_ce"],
             "trial_count":len(result["attempts"]),"wall_seconds":time.perf_counter()-before}
        if result["status"]!="accepted":
            status=result["status"]
            history.append(row)
            break
        vector=result["vector"]
        current=result["assessment"]
        updates+=1
        row.update(after_parameters_sha256=current.metrics["parameters_sha256"],
                   after_utility=current.metrics["root_recursive_utility"],
                   after_external_root_ce=current.metrics["external_root_ce"])
        history.append(row)
        if updates in CHECKPOINT_UPDATES:
            key="update"+str(updates)
            records[key]=save_model(store.root,"models/"+key,current.parameters,anchor,updates,iterations)
            store.assessment(key+"_full_tree",current,anchor,reference,full=True)
        write_json(store.root/f"state_after_iteration{iteration:02d}.json",
                   {"iteration":iteration,"accepted_updates":updates,"history":history,
                    "parameters_sha256":current.metrics["parameters_sha256"],
                    "fixed_next_step_sequence":"100*2**(-k), k=0..11; no momentum or Adam state"})
    existing_ids={row["metadata"]["parameters_sha256"] for row in records.values()}
    if status!="completed" and updates and current.metrics["parameters_sha256"] not in existing_ids:
        records["early_final"]=save_model(store.root,"models/early_final",current.parameters,anchor,updates,iterations)
        store.assessment("early_final_full_tree",current,anchor,reference,full=True)
    write_json(store.root/"OPERATION_RECORDS.json",evaluator.operation_records)
    candidates,missing=candidate_order(records)
    result={"schema":"hepta.frozen-emit.train-seal.v1","status":"sealed","optimizer_status":status,
            "profile":PROFILE,"reference_manifest":REFERENCE_MANIFEST,
            "anchor_parameter_id":anchor.parameter_id,"qualification":qualification,
            "split":split,"accepted_updates":updates,"completed_iterations":iterations,
            "history":history,"candidates":candidates,"missing_candidates":missing,
            "fit_emit3":evaluator.emit.metrics,"fit_anchor":base.metrics,"fit_final":current.metrics,
            "selection_contexts_generated":False,"evaluation_contexts_generated":False,
            "full_tree_work_is_not_online_path_charge":True,
            "actual_distinct_full_tree_assessments":len(evaluator.operation_records),
            "operation_record_scope":"one row per actual assessment; repeated retained checkpoint copies are not additional calls"}
    write_json(store.root/"TRAINING_SEAL.json",result)
    return result
