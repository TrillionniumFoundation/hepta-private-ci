"""Bitwise continuation and terminal rejected-work qualification, no training cohort."""
import copy
import json
from pathlib import Path
import numpy as np
from recording import Store,canonical,write_json
from anchor import array_identity
from continuation_state import restore_checkpoint
from feasible_training import initialize,advance
from feasible_state import check_method_state,save,restore
from feasible_qualification_fixture import (LinearEvaluator,VetoEvaluator,RejectThenZeroEvaluator,fixture_reference)
from candidates import load_model

def semantic_history(rows):
    return [{k:v for k,v in r.items() if k!="wall_seconds"} for r in rows]

def decisions(root):
    return {str(p.relative_to(root)):json.loads(p.read_bytes())
            for p in sorted(Path(root).glob("iteration*_trial*/decision.json"))}

def algorithm(store,anchor,reference,binding,qualification,observed,split):
    ref=fixture_reference(reference)
    continuous=Store(store.root/"fixture_continuous")
    cs,ce=initialize(continuous,anchor,ref,binding,qualification,observed,split,
                     evaluator_class=LinearEvaluator,width=64)
    advance(continuous,anchor,ref,cs,ce,1,None)
    if (cs["restoration_iterations"],cs["ndu_iterations"],cs["updates"],cs["iterations"])!=(3,32,35,35):
        raise AssertionError("The fixed fixture must cross at iteration3 then complete32 NDU steps")
    roots=[];previous=None;state=evaluator=None;merged={}
    for index in range(1,10):
        part=Store(store.root/f"fixture_segment{index:02d}")
        store.journal("before_new_fixture_segment",segment_index=index)
        if index==1:
            state,evaluator=initialize(part,anchor,ref,binding,qualification,observed,split,
                                      evaluator_class=LinearEvaluator)
        else:
            constructors=LinearEvaluator.constructors
            state,evaluator=restore_checkpoint(roots[-1],binding,anchor,ref,LinearEvaluator)
            check_method_state(state,anchor,evaluator)
            if LinearEvaluator.constructors!=constructors:raise AssertionError("Restore replayed a constructor")
        advance(part,anchor,ref,state,evaluator,index,previous)
        previous=part.manifest()["sha256"];roots.append(part.root)
        for name,row in decisions(part.root).items():
            if name in merged:raise AssertionError("A completed trial was repeated")
            merged[name]=row
    for name,left,right in (
        ("history",semantic_history(cs["history"]),semantic_history(state["history"])),
        ("metrics",cs["current_metrics"],state["current_metrics"]),
        ("operations",cs["operations"],state["operations"]),
        ("decisions",decisions(continuous.root),merged),
        ("entry",cs["feasibility_entry"],state["feasibility_entry"])):
        if canonical(left)!=canonical(right):raise AssertionError("Bitwise continuation changed "+name)
    if (array_identity(cs["vector"])!=array_identity(state["vector"])
            or state["assessment_sequence"]!=71 or len(merged)!=35):
        raise AssertionError("The fixed fixture replayed or lost a paid assessment")
    checkpoints=0
    for name,row in cs["records"].items():
        left=load_model(continuous.root,row,anchor)
        other=state["records"][name];owner=state["record_owners"][name]
        right=load_model(roots[owner-1],other,anchor)
        if any(array_identity(left[k])!=array_identity(right[k]) for k in left):
            raise AssertionError("A complete checkpoint parameter word differs")
        checkpoints+=1
    result={"status":"passed","fixture_only":True,"restoration_iterations":3,"ndu_iterations":32,
        "accepted_updates":35,"segments":9,"global_assessments":71,"trial_decisions":35,
        "parameter_checkpoints":checkpoints,"physical_model_calls":0,"constructor_replays":0,
        "comparison":"dtype,shape,bytes; canonical decisions/history excluding wall_seconds only"}
    write_json(store.root/"NEW_METHOD_RESUME_PARITY.json",result)
    return result,roots[0],state

def stopping(store,anchor,reference,binding,qualification,observed,split):
    ref=fixture_reference(reference);rows=[]
    for cls,name,expected in ((VetoEvaluator,"all_rejected","search_exhausted"),
                              (RejectThenZeroEvaluator,"rejected_then_zero","zero_representable_projected_step")):
        part=Store(store.root/("fixture_"+name))
        state,evaluator=initialize(part,anchor,ref,binding,qualification,observed,split,evaluator_class=cls)
        advance(part,anchor,ref,state,evaluator,1,None)
        restored,again=restore_checkpoint(part.root,binding,anchor,ref,cls)
        check_method_state(restored,anchor,again)
        paid=state["assessment_sequence"];current=state["current_metrics"]["assessment_id"]
        if (state["optimizer_status"]!=expected or current!=1 or paid<=2
                or state["updates"]!=0 or state["feasibility_entry"]["global_iteration"]!=0):
            raise AssertionError("Stopped search lost its retained current point or rejected work")
        if name=="all_rejected" and paid!=14:
            raise AssertionError("All twelve rejected trials must remain paid")
        attempt=Store(store.root/("illegal_resume_"+name))
        try:advance(attempt,anchor,ref,restored,again,2,"0"*64)
        except ValueError:pass
        else:raise AssertionError("A terminal optimizer was resumed")
        row={"name":name,"status":expected,"assessments":paid,"current_assessment_id":current,
             "rejected_paid_assessments":paid-2,"terminal_resume_rejected_before_calls":True}
        rows.append(row);store.journal("stopping_fixture_result",**row)
    write_json(store.root/"NEW_METHOD_STOPPING.json",rows)
    return rows

def real_cache(store,anchor,reference,binding,qualification,observed,split):
    from feasible_recording import FeasibleStore
    from counting import trace_calls,public_counts
    import time
    first=FeasibleStore(store.root/"new_real_cache")
    started=time.perf_counter()
    state,evaluator=initialize(first,anchor,reference,binding,qualification,observed,split)
    first_seconds=time.perf_counter()-started
    save(first.root,state,evaluator,anchor)
    before=state["base_metrics"]
    with trace_calls(reference,len(observed)) as trace:
        restored,again=restore(first.root,binding,anchor,reference)
    if any(v["attempted"] for v in public_counts(trace)["counts"].values()):
        raise AssertionError("Cached restore performed physical or reverse work")
    started=time.perf_counter()
    value=again.assess(anchor.parameters)
    forward_seconds=time.perf_counter()-started
    first.assessment("resumed",value,anchor,reference,full=True)
    if {k:v for k,v in before.items() if k!="assessment_id"}!={k:v for k,v in value.metrics.items() if k!="assessment_id"}:
        raise AssertionError("New external metrics changed after exact cache restore")
    with np.load(first.root/"anchor_full_tree/full_tree.npz",allow_pickle=False) as a, np.load(first.root/"resumed/full_tree.npz",allow_pickle=False) as b:
        if set(a.files)!=set(b.files) or any(array_identity(a[k])!=array_identity(b[k]) for k in a.files):
            raise AssertionError("Cached restore changed full physical tree words")
        count=len(a.files);scalars=sum(a[k].size for k in a.files)
    if canonical(state["base_paths"])!=canonical(value.paths):
        raise AssertionError("Cached restore changed the complete path law")
    result={"status":"passed","physical_forwards":2,"fixed_emit_constructors":1,
        "restore_calls":public_counts(trace),"compared_arrays":count,"compared_scalars":scalars,
        "maximum_complete_forward_seconds":max(first_seconds,forward_seconds),
        "training_updates":0,"old_qualification_repeated":False}
    write_json(store.root/"NEW_REAL_CACHE_PARITY.json",result)
    return result

