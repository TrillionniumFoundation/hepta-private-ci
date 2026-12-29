"""Bounded two-phase ascent with true completed-iteration continuation."""
import time
import numpy as np
from continuation_training import initialize as original_initialize
from feasible_assessment import FeasibleEvaluator
from feasible_config import (PROFILE,MARGIN,RESTORATION_ITERATIONS,NDU_ITERATIONS,
                             ITERATIONS_PER_SEGMENT,CHECKPOINTS,FIT_WORDS_SHA256)
from feasible_contexts import load_fit
from feasible_candidates import retain
from feasible_state import save,restore,check_method_state
from feasible_search import search
from recording import write_json
from diagnostics import decomposition

def initialize(store,anchor,reference,binding,qualification,observed,split,*,
               evaluator_class=FeasibleEvaluator,width=ITERATIONS_PER_SEGMENT):
    state,evaluator = original_initialize(store,anchor,reference,binding,qualification,
        observed=observed,split=split,evaluator_class=evaluator_class,
        maximum=RESTORATION_ITERATIONS+NDU_ITERATIONS,width=width)
    baseline = evaluator.emit.metrics["external_root_ce"]
    threshold = baseline+MARGIN
    state.update(method_profile=PROFILE,margin=MARGIN,baseline_ce=baseline,threshold=threshold,
        restoration_limit=RESTORATION_ITERATIONS,ndu_limit=NDU_ITERATIONS,
        restoration_iterations=0,ndu_iterations=0,learning_phase="restoration",
        feasibility_entry=None,termination_reason=None)
    if state["base_metrics"]["external_root_ce"] >= threshold:
        state["learning_phase"]="ndu"
        state["feasibility_entry"]={"global_iteration":0,"parameters_sha256":anchor.parameter_id,
            "external_ce":state["base_metrics"]["external_root_ce"],
            "assessment_id":state["base_metrics"]["assessment_id"]}
        state["records"]["feasible_entry"]=state["records"]["anchor"]
        state["record_owners"]["feasible_entry"]=1
    check_method_state(state,anchor,evaluator)
    return state,evaluator

def advance(store,anchor,reference,state,evaluator,segment_index,previous_sha):
    check_method_state(state,anchor,evaluator)
    width = state["iterations_per_segment"]
    if (type(segment_index) is not int or state["optimizer_status"]!="pending"
            or segment_index!=state["segment_index"]+1
            or state["iterations"]!=width*(segment_index-1)
            or (segment_index==1)!=(previous_sha is None)):
        raise ValueError("Only the next complete iteration segment is admissible")
    state["segment_index"]=segment_index
    state["previous_phase_manifest_sha256"]=previous_sha
    start_id=0 if segment_index==1 else evaluator.assessment_sequence
    vector=state["vector"];current=None
    end=min(state["maximum_iterations"],state["iterations"]+width)
    for iteration in range(state["iterations"]+1,end+1):
        phase=state["learning_phase"]
        target="external" if phase=="restoration" else "ndu"
        before=time.perf_counter();parameters=anchor.parameters_at(vector)
        name=f"iteration{iteration:02d}_{phase}"
        store.journal("before_gradient",iteration=iteration,learning_phase=phase,target=target)
        try:
            current=evaluator.assess(parameters,gradient=True,objective_kind=target)
            evaluator.operation_records[-1]["parameters_sha256"]=current.metrics["parameters_sha256"]
            store.assessment(name+"_gradient",current,anchor,reference)
            ascent=-current.free_gradient
            def evaluate(candidate,index):
                cp=anchor.parameters_at(candidate)
                store.journal("before_trial",iteration=iteration,trial=index,learning_phase=phase)
                try:
                    value=evaluator.assess(cp,objective_kind=target)
                    evaluator.operation_records[-1]["parameters_sha256"]=value.metrics["parameters_sha256"]
                    return value
                except Exception as error:
                    store.failure(name+f"_trial{index:02d}_failure",error,cp);raise
            def record(event,candidate,value):
                trial=name+f"_trial{event['trial']:02d}"
                if value is not None:
                    store.assessment(trial,value,anchor,reference)
                    write_json(store.root/trial/"decomposition.json",
                               decomposition(state["base_paths"],value.paths))
                else:
                    directory=store.root/trial;directory.mkdir()
                    if candidate is not None:np.save(directory/"free_parameters.npy",candidate,allow_pickle=False)
                write_json(store.root/trial/"decision.json",event)
                store.journal("after_trial",iteration=iteration,trial_event=event)
            result=search(vector,ascent,current.metrics["external_root_ce"],
                current.metrics["root_recursive_utility"],state["threshold"],phase,evaluate,record)
        except Exception as error:
            store.failure(name+"_failure",error,parameters);raise
        row={"iteration":iteration,"learning_phase":phase,"status":result["status"],
            "before_assessment_id":current.metrics["assessment_id"],
            "before_parameters_sha256":current.metrics["parameters_sha256"],
            "current_utility":current.metrics["root_recursive_utility"],
            "current_external_root_ce":current.metrics["external_root_ce"],
            "trial_count":len(result["attempts"]),"wall_seconds":time.perf_counter()-before}
        state["iterations"]=iteration;state["next_iteration"]=iteration+1
        state[phase+"_iterations"]+=1
        local=state[phase+"_iterations"]
        if result["status"]!="accepted":
            state["history"].append(row)
            state["optimizer_status"]=result["status"]
            state["termination_reason"]=phase+"_"+result["status"]
            state["learning_phase"]="finished"
            break
        vector=result["vector"];current=result["assessment"];state["updates"]+=1
        row.update(after_parameters_sha256=current.metrics["parameters_sha256"],
            after_assessment_id=current.metrics["assessment_id"],
            after_utility=current.metrics["root_recursive_utility"],
            after_external_root_ce=current.metrics["external_root_ce"])
        state["history"].append(row)
        state["vector"]=vector;state["current_metrics"]=current.metrics
        if local in CHECKPOINTS:
            retain(store,state,phase+str(local),current,anchor,reference)
        if phase=="restoration" and current.metrics["external_root_ce"]>=state["threshold"]:
            state["feasibility_entry"]={"global_iteration":iteration,
                "parameters_sha256":current.metrics["parameters_sha256"],
                "external_ce":current.metrics["external_root_ce"],
                "assessment_id":current.metrics["assessment_id"]}
            state["learning_phase"]="ndu"
            retain(store,state,"feasible_entry",current,anchor,reference)
            store.journal("feasibility_established",**state["feasibility_entry"])
        elif phase=="restoration" and local==RESTORATION_ITERATIONS:
            state["optimizer_status"]="completed";state["learning_phase"]="finished"
            state["termination_reason"]="restoration_budget_exhausted_without_feasibility"
        elif phase=="ndu" and local==NDU_ITERATIONS:
            state["optimizer_status"]="completed";state["learning_phase"]="finished"
            state["termination_reason"]="ndu_budget_completed"
        write_json(store.root/f"state_after_iteration{iteration:02d}.json",
            {"iteration":iteration,"learning_phase":state["learning_phase"],
             "accepted_updates":state["updates"],"history":state["history"],
             "feasibility_entry":state["feasibility_entry"],
             "parameters_sha256":current.metrics["parameters_sha256"]})
        if state["optimizer_status"]!="pending":break
    if current is None:
        raise ValueError("An admitted segment must complete at least one search")
    state.update(vector=vector,current_metrics=current.metrics,
        operations=evaluator.operation_records,assessment_sequence=evaluator.assessment_sequence)
    complete=state["optimizer_status"]!="pending"
    if complete and state["updates"]:
        existing={r["metadata"]["parameters_sha256"] for r in state["records"].values()}
        if current.metrics["parameters_sha256"] not in existing:
            retain(store,state,"early_final",current,anchor,reference)
    checkpoint=save(store.root,state,evaluator,anchor)
    write_json(store.root/"OPERATION_RECORDS.json",evaluator.operation_records)
    seal={"schema":"hepta.external-feasibility.segment-seal.v1",
        "status":"completed" if complete else "segment_completed","binding":state["binding"],
        "segment_index":segment_index,"previous_phase_manifest_sha256":previous_sha,
        "completed_iterations":state["iterations"],"accepted_updates":state["updates"],
        "optimizer_status":state["optimizer_status"],"learning_phase":state["learning_phase"],
        "restoration_iterations":state["restoration_iterations"],"ndu_iterations":state["ndu_iterations"],
        "termination_reason":state["termination_reason"],"feasibility_entry":state["feasibility_entry"],
        "checkpoint":checkpoint,"next_iteration":state["next_iteration"],
        "next_trial":0,"pending_model_call":False,"assessment_sequence":evaluator.assessment_sequence,
        "new_assessments_in_segment":evaluator.assessment_sequence-start_id}
    write_json(store.root/"SEGMENT_SEAL.json",seal)
    return seal

def run(store,anchor,reference,binding,qualification,segment_index,fit_file,
        previous=None,previous_sha=None):
    if segment_index==1:
        if previous is not None or previous_sha is not None:
            raise ValueError("The first segment cannot reuse a prior state")
        observed,split=load_fit(fit_file,reference)
        state,evaluator=initialize(store,anchor,reference,binding,qualification,observed,split)
    else:
        if previous is None or previous_sha is None:
            raise ValueError("The complete previous phase is required")
        state,evaluator=restore(previous,binding,anchor,reference)
        if (state["qualification"]!=qualification or state["iterations_per_segment"]!=ITERATIONS_PER_SEGMENT
                or state["split"]["split"]!="fit" or state["split"]["count"]!=16
                or state["split"]["seed"]!=20261225031
                or state["split"]["input_f64_sha256"]!=FIT_WORDS_SHA256):
            raise ValueError("A fixture or different fit cohort cannot become scientific training")
    return advance(store,anchor,reference,state,evaluator,segment_index,previous_sha)
