"""The original evaluation order, partitioned only after complete searches."""
import copy
import time
from types import SimpleNamespace
import numpy as np
from assessment import Evaluator
from candidates import save_model
from diagnostics import decomposition
from projected_search import search
from recording import write_json
from settings import MAX_UPDATES,CHECKPOINT_UPDATES
from synthetic_contexts import generate
from continuation_state import save_checkpoint,restore_checkpoint

def initialize(store,anchor,reference,binding,qualification,*,observed=None,split=None,
               evaluator_class=Evaluator,maximum=MAX_UPDATES,width=4):
    if observed is None:
        observed,split=generate("fit",reference.core.VISIBLE,reference.core.MISSING)
    np.save(store.root/"fit_observed.npy",observed,allow_pickle=False)
    write_json(store.root/"split.json",split)
    store.journal("before_fixed_emit3",split=split)
    evaluator=evaluator_class(anchor,reference,observed)
    store.emit(evaluator.emit,observed)
    vector=anchor.free_vector()
    parameters=anchor.parameters_at(vector)
    records={"anchor":save_model(store.root,"models/anchor",parameters,anchor,0,0)}
    store.journal("before_anchor_tree",parameters_sha256=records["anchor"]["metadata"]["parameters_sha256"])
    base=evaluator.assess(parameters)
    evaluator.operation_records[-1]["parameters_sha256"]=base.metrics["parameters_sha256"]
    store.assessment("anchor_full_tree",base,anchor,reference,full=True)
    state={"binding":binding,"qualification":qualification,"split":split,
           "vector":vector,"records":records,"record_owners":{"anchor":1},
           "base_paths":base.paths,"base_metrics":base.metrics,"current_metrics":base.metrics,
           "history":[],"updates":0,"iterations":0,"next_iteration":1,"next_trial":0,
           "pending_model_call":False,"optimizer_status":"pending",
           "maximum_iterations":maximum,"iterations_per_segment":width,
           "segment_index":0,"previous_phase_manifest_sha256":None,
           "operations":evaluator.operation_records,"assessment_sequence":evaluator.assessment_sequence}
    return state,evaluator

def advance(store,anchor,reference,state,evaluator,segment_index,previous_sha):
    width,maximum=state["iterations_per_segment"],state["maximum_iterations"]
    if (state["optimizer_status"]!="pending" or segment_index!=state["segment_index"]+1
            or state["iterations"]!=width*(segment_index-1)
            or (segment_index==1)!=(previous_sha is None)):
        raise ValueError("The next complete iteration segment is not admissible")
    state["segment_index"]=segment_index
    state["previous_phase_manifest_sha256"]=previous_sha
    vector=state["vector"]
    records=state["records"];history=state["history"]
    updates,iterations=state["updates"],state["iterations"]
    base=SimpleNamespace(paths=state["base_paths"],metrics=state["base_metrics"])
    status="pending"
    current=None
    for iteration in range(iterations+1,min(maximum,iterations+width)+1):
        before=time.perf_counter()
        parameters=anchor.parameters_at(vector)
        name=f"iteration{iteration:02d}"
        store.journal("before_gradient",iteration=iteration)
        try:
            current=evaluator.assess(parameters,gradient=True)
            evaluator.operation_records[-1]["parameters_sha256"]=current.metrics["parameters_sha256"]
            store.assessment(name+"_gradient",current,anchor,reference)
            ascent=-current.free_gradient
            def evaluate(candidate,index):
                candidate_parameters=anchor.parameters_at(candidate)
                trial_name=name+f"_trial{index:02d}"
                store.journal("before_trial",iteration=iteration,trial=index)
                try:
                    value=evaluator.assess(candidate_parameters)
                    evaluator.operation_records[-1]["parameters_sha256"]=value.metrics["parameters_sha256"]
                    return value
                except Exception as error:
                    store.failure(trial_name+"_failure",error,candidate_parameters)
                    raise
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
        row={"iteration":iteration,"status":result["status"],
             "before_parameters_sha256":current.metrics["parameters_sha256"],
             "current_utility":current.metrics["root_recursive_utility"],
             "current_external_root_ce":current.metrics["external_root_ce"],
             "trial_count":len(result["attempts"]),"wall_seconds":time.perf_counter()-before}
        if result["status"]!="accepted":
            status=result["status"];history.append(row);break
        vector=result["vector"];current=result["assessment"];updates+=1
        row.update(after_parameters_sha256=current.metrics["parameters_sha256"],
                   after_utility=current.metrics["root_recursive_utility"],
                   after_external_root_ce=current.metrics["external_root_ce"])
        history.append(row)
        if updates in CHECKPOINT_UPDATES:
            key="update"+str(updates)
            records[key]=save_model(store.root,"models/"+key,current.parameters,anchor,updates,iterations)
            state["record_owners"][key]=segment_index
            store.assessment(key+"_full_tree",current,anchor,reference,full=True)
        write_json(store.root/f"state_after_iteration{iteration:02d}.json",
                   {"iteration":iteration,"accepted_updates":updates,"history":history,
                    "parameters_sha256":current.metrics["parameters_sha256"],
                    "fixed_next_step_sequence":"100*2**(-k), k=0..11; no momentum or Adam state"})
    if iterations==maximum and status=="pending":
        status="completed"
    complete=status!="pending"
    if complete:
        existing={r["metadata"]["parameters_sha256"] for r in records.values()}
        if status!="completed" and updates and current.metrics["parameters_sha256"] not in existing:
            records["early_final"]=save_model(store.root,"models/early_final",current.parameters,anchor,updates,iterations)
            state["record_owners"]["early_final"]=segment_index
            store.assessment("early_final_full_tree",current,anchor,reference,full=True)
    state.update(vector=vector,updates=updates,iterations=iterations,next_iteration=iterations+1,
                 current_metrics=current.metrics,optimizer_status=status,
                 operations=evaluator.operation_records,assessment_sequence=evaluator.assessment_sequence)
    checkpoint=save_checkpoint(store.root,state,evaluator,anchor)
    write_json(store.root/"OPERATION_RECORDS.json",evaluator.operation_records)
    seal={"schema":"hepta.frozen-emit.segment-seal.v1","status":"completed" if complete else "segment_completed",
          "binding":state["binding"],"segment_index":segment_index,"previous_phase_manifest_sha256":previous_sha,
          "completed_iterations":iterations,"accepted_updates":updates,"optimizer_status":status,
          "checkpoint":checkpoint,"next_iteration":iterations+1,"next_trial":0,"pending_model_call":False,
          "assessment_sequence":evaluator.assessment_sequence,
          "new_assessments_in_segment":sum(r["assessment_id"]>=state.get("segment_start_assessment",0)
                                         for r in evaluator.operation_records)}
    write_json(store.root/"SEGMENT_SEAL.json",seal)
    return seal

def run(store,anchor,reference,binding,qualification,segment_index,previous=None,previous_sha=None):
    if segment_index==1:
        if previous is not None or previous_sha is not None:
            raise ValueError("The first segment cannot consume an earlier state")
        state,evaluator=initialize(store,anchor,reference,binding,qualification)
        state["segment_start_assessment"]=0
    else:
        if previous is None or previous_sha is None:
            raise ValueError("The exact complete previous segment is required")
        state,evaluator=restore_checkpoint(previous,binding,anchor,reference)
        if (state["maximum_iterations"]!=MAX_UPDATES or state["iterations_per_segment"]!=4
                or state["qualification"]!=qualification or state["split"]["split"]!="fit"
                or state["split"]["seed"]!=20261225031 or state["split"]["count"]!=16):
            raise ValueError("A qualification fixture or different fit cohort cannot become training")
        state["segment_start_assessment"]=evaluator.assessment_sequence
    return advance(store,anchor,reference,state,evaluator,segment_index,previous_sha)
