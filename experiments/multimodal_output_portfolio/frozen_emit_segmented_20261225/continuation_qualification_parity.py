"""Original 32-step fixture parity and one real cached-Emit restore check."""
import copy
import json
from pathlib import Path
import numpy as np
import training as original_training
from anchor import array_identity
from candidates import load_model
from recording import Store,canonical,write_json
from continuation_training import initialize,advance
from continuation_state import save_checkpoint,restore_checkpoint
from continuation_qualification_fixture import QuadraticEvaluator,fixture_reference

def decisions(root):
    return {str(p.relative_to(root)):json.loads(p.read_bytes())
            for p in sorted(Path(root).glob("iteration*_trial*/decision.json"))}

def semantic_history(rows):
    return [{k:v for k,v in row.items() if k!="wall_seconds"} for row in rows]

def algorithm_parity(store,anchor,reference,binding,qualification,observed,split):
    ref=fixture_reference(reference)
    old_evaluator,old_generate=original_training.Evaluator,original_training.generate
    legacy=Store(store.root/"fixture_original_continuous")
    store.journal("before_fixture_original_32_iterations")
    try:
        original_training.Evaluator=QuadraticEvaluator
        original_training.generate=lambda *args:(observed.copy(),copy.deepcopy(split))
        result=original_training.run(legacy,anchor,ref,qualification)
    finally:
        original_training.Evaluator,original_training.generate=old_evaluator,old_generate
    if result["accepted_updates"]!=32 or result["optimizer_status"]!="completed":
        raise AssertionError("The fixed quadratic fixture did not exercise all 32 accepted updates")
    segmented=[]
    state=evaluator=None
    previous_sha=None
    for index in range(1,9):
        part=Store(store.root/f"fixture_segment{index:02d}")
        store.journal("before_fixture_segment",segment_index=index)
        if index==1:
            state,evaluator=initialize(part,anchor,ref,binding,qualification,
                                      observed=observed,split=split,evaluator_class=QuadraticEvaluator)
        else:
            before=QuadraticEvaluator.constructors
            state,evaluator=restore_checkpoint(segmented[-1],binding,anchor,ref,QuadraticEvaluator)
            if QuadraticEvaluator.constructors!=before:
                raise AssertionError("Restore replayed the evaluator constructor")
            state["segment_start_assessment"]=evaluator.assessment_sequence
        advance(part,anchor,ref,state,evaluator,index,previous_sha)
        previous_sha=part.manifest()["sha256"]
        segmented.append(part.root)
    if (canonical(semantic_history(result["history"]))!=canonical(semantic_history(state["history"]))
            or canonical(result["fit_final"])!=canonical(state["current_metrics"])
            or canonical(json.loads((legacy.root/"OPERATION_RECORDS.json").read_bytes()))!=canonical(state["operations"])):
        raise AssertionError("Resumption changed decisions, metrics or actual assessment order")
    actual={}
    for root in segmented:
        for name,value in decisions(root).items():
            if name in actual:raise AssertionError("A completed trial was repeated")
            actual[name]=value
    if canonical(decisions(legacy.root))!=canonical(actual):
        raise AssertionError("Candidate proposal order or acceptance decisions changed")
    for row in result["candidates"]:
        if row["kind"]=="static_emit_bypass":continue
        name=row["name"]
        left=load_model(legacy.root,row["checkpoint"],anchor)
        record=state["records"][name];owner=state["record_owners"][name]
        right=load_model(segmented[owner-1],record,anchor)
        if any(array_identity(left[k])!=array_identity(right[k]) for k in left):
            raise AssertionError("A checkpoint changed a complete parameter word")
        keys=("parameters_sha256","body76_words_sha256","accepted_updates","completed_iterations")
        if any(row["checkpoint"]["metadata"][k]!=record["metadata"][k] for k in keys):
            raise AssertionError("Candidate identity or original checkpoint iteration changed")
    summary={"status":"passed","fixture_only":True,"original_iterations":32,"segments":8,
             "iterations_per_segment":4,"accepted_updates":32,"trial_decisions":len(actual),
             "global_assessments":state["assessment_sequence"],"restore_constructor_calls":0,
             "complete_parameter_checkpoints_compared":5,
             "comparison":"F64 dtype/shape/bytes and canonical decisions/history excluding only measured wall_seconds",
             "new_hepta_training_updates":0}
    write_json(store.root/"ALGORITHM_PARITY.json",summary)
    return summary,segmented[0],state

def physical_cache_parity(store,anchor,reference,binding,qualification,observed,split):
    first=Store(store.root/"real_cache_source")
    store.journal("before_real_emit_and_anchor_assessment")
    state,evaluator=initialize(first,anchor,reference,binding,qualification,observed=observed,split=split)
    save_checkpoint(first.root,state,evaluator,anchor)
    previous=json.loads((first.root/"anchor_full_tree/metrics.json").read_bytes())
    attempted=[]
    saved_prepare,saved_forward=reference.dep.physical.prepare,reference.core.forward
    def forbidden(*args,**kwargs):
        attempted.append("physical")
        raise AssertionError("Restore attempted an original physical operation")
    store.journal("before_real_cache_restore")
    try:
        reference.dep.physical.prepare=forbidden
        reference.core.forward=forbidden
        restored,again=restore_checkpoint(first.root,binding,anchor,reference)
    finally:
        reference.dep.physical.prepare=saved_prepare
        reference.core.forward=saved_forward
    if (attempted or array_identity(evaluator.observed)!=array_identity(again.observed)
            or array_identity(evaluator.emit.state.flat())!=array_identity(again.emit.state.flat())
            or array_identity(evaluator.emit.outputs)!=array_identity(again.emit.outputs)
            or array_identity(evaluator.emit.prepared.encoded)!=array_identity(again.emit.prepared.encoded)
            or evaluator.emit.law.content_digest!=again.emit.law.content_digest):
        raise AssertionError("Cached Emit restore changed comparison words or law identity")
    store.journal("before_real_resumed_assessment")
    value=again.assess(anchor.parameters)
    first.assessment("resumed_same_parameters",value,anchor,reference,full=True)
    current={k:v for k,v in value.metrics.items() if k!="assessment_id"}
    if current!={k:v for k,v in previous.items() if k!="assessment_id"}:
        raise AssertionError("The intended next assessment changed physical metrics")
    paths=["anchor_full_tree/full_tree.npz","resumed_same_parameters/full_tree.npz"]
    with np.load(first.root/paths[0],allow_pickle=False) as a,np.load(first.root/paths[1],allow_pickle=False) as b:
        if set(a.files)!=set(b.files) or any(array_identity(a[k])!=array_identity(b[k]) for k in a.files):
            raise AssertionError("Retained complete physical tree arrays changed after restore")
        count=len(a.files);scalars=sum(a[k].size for k in a.files)
    if canonical(state["base_paths"])!=canonical(value.paths):
        raise AssertionError("The same physical path law changed after restore")
    result={"status":"passed","cached_restore_physical_calls":len(attempted),
            "real_full_tree_assessments":2,"real_emit_bypass_constructions":1,
            "gradient_calls":0,"training_updates":0,"retained_arrays_compared":count,
            "retained_scalars_compared":scalars,"next_assessment_id":value.metrics["assessment_id"],
            "old_full_qualification_repeated":False,"fit_selection_evaluation_generated":False}
    write_json(store.root/"PHYSICAL_CACHE_PARITY.json",result)
    return result
