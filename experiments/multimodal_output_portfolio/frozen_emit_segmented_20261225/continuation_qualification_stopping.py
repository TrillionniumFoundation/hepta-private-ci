"""Legitimate stopped states retain paid rejected candidates without replay."""
from types import SimpleNamespace
import numpy as np
from recording import Store,write_json
from projected_search import search
from continuation_training import initialize,advance
from continuation_state import restore_checkpoint
from continuation_qualification_fixture import VetoEvaluator,fixture_reference

def run_stopping(store,anchor,reference,binding,qualification,observed,split):
    ref=fixture_reference(reference)
    part=Store(store.root/"fixture_exhausted")
    store.journal("before_legal_exhausted_checkpoint")
    state,evaluator=initialize(part,anchor,ref,binding,qualification,
                              observed=observed,split=split,evaluator_class=VetoEvaluator)
    seal=advance(part,anchor,ref,state,evaluator,1,None)
    if (seal["optimizer_status"]!="search_exhausted" or state["updates"]!=0
            or len(state["operations"])!=14 or state["current_metrics"]["assessment_id"]!=1
            or state["operations"][-1]["assessment_id"]!=13):
        raise AssertionError("The fixture did not preserve the gradient point and12 rejected candidates")
    before=VetoEvaluator.constructors
    restored,again=restore_checkpoint(part.root,binding,anchor,ref,VetoEvaluator)
    if VetoEvaluator.constructors!=before or restored["current_metrics"]!=state["current_metrics"]:
        raise AssertionError("A legal exhausted checkpoint did not restore exactly")
    calls=again.assessment_sequence
    try:
        advance(part,anchor,ref,restored,again,2,"a"*64)
    except ValueError:
        pass
    else:
        raise AssertionError("A terminated search was resumed")
    if again.assessment_sequence!=calls:
        raise AssertionError("Terminal-state rejection replayed a model call")
    events=[];evaluated=[]
    def evaluate(candidate,index):
        evaluated.append(index)
        delta=float(candidate[0]-1.)
        return SimpleNamespace(metrics={"root_recursive_utility":(2.**-59)*delta,
                                        "external_root_ce":-delta*delta})
    def record(event,candidate,value):
        events.append(event)
    zero=search(np.array([1.]),np.array([2.**-59]),0.,0.,evaluate,record)
    if (zero["status"]!="zero_representable_projected_step" or evaluated!=[0]
            or [r["status"] for r in events]!=["rejected","zero_representable_projected_step"]):
        raise AssertionError("A rejected call followed by a zero displacement was not retained")
    result={"legal_exhausted_restore":True,"paid_assessments_retained":14,
            "current_assessment_id":1,"last_paid_assessment_id":13,
            "terminal_resume_refusals":1,"resume_physical_calls":0,
            "zero_after_rejection":{"candidate_calls":len(evaluated),"events":events},
            "fixture_only":True,"new_hepta_model_calls":0}
    write_json(store.root/"STOPPED_BOUNDARY_CHECKS.json",result)
    return result
