"""Small analytic objective checks of fixed search, rejection and continuation."""
from types import SimpleNamespace
import numpy as np
from projected_search import search
from recording import canonical,write_json
from settings import FREE_SIZE


def run(store):
    initial=np.linspace(-.2,.3,FREE_SIZE)
    target=np.linspace(.3,-.1,FREE_SIZE)
    def utility(x):
        return -float(np.sum((x-target)**2))/2
    def advance(x,count,history):
        x=x.copy();history=list(history)
        for _ in range(count):
            events=[]
            def evaluate(candidate,index):
                value=utility(candidate)
                return SimpleNamespace(metrics={"root_recursive_utility":value,"external_root_ce":value})
            def record(event,candidate,value):
                events.append({**event,"candidate_words":None if candidate is None else candidate.tobytes().hex()})
            result=search(x,target-x,utility(x),utility(x),evaluate,record)
            if result["status"]!="accepted":
                raise AssertionError("Analytic continuation fixture unexpectedly stopped")
            x=result["vector"]
            history.append(events)
        return x,history
    continuous,history=advance(initial,4,[])
    halfway,prefix=advance(initial,2,[])
    np.savez_compressed(store.root/"search_resume_state.npz",vector=halfway,
                        completed_iterations=np.array(2,dtype=np.int64))
    write_json(store.root/"search_resume_history.json",prefix)
    with np.load(store.root/"search_resume_state.npz",allow_pickle=False) as saved:
        restored=saved["vector"].copy()
        if saved["completed_iterations"].item()!=2:
            raise AssertionError("The resume iteration did not survive transport")
    suffix,resumed=advance(restored,2,prefix)
    if (continuous.dtype!=suffix.dtype or continuous.shape!=suffix.shape
            or continuous.tobytes()!=suffix.tobytes() or canonical(history)!=canonical(resumed)):
        raise AssertionError("Fixed search continuation changed exact arrays or decisions")
    events=[];calls=[]
    origin=np.zeros(FREE_SIZE)
    def veto(candidate,index):
        calls.append(index)
        return SimpleNamespace(metrics={"root_recursive_utility":-float(np.sum((candidate-1)**2))/2,
                                        "external_root_ce":-float(np.sum(candidate**2))})
    result=search(origin,np.ones(FREE_SIZE),-FREE_SIZE/2,0.,veto,
                  lambda event,candidate,value:events.append(event))
    if result["status"]!="search_exhausted" or len(calls)!=12 or any(e["physical_ce_nondecrease"] for e in events):
        raise AssertionError("The external-CE progress veto was omitted")
    zero_events=[]
    result=search(np.full(FREE_SIZE,16.),np.ones(FREE_SIZE),0.,0.,
        lambda *_:(_ for _ in ()).throw(AssertionError("Zero step evaluated")),
        lambda event,candidate,value:zero_events.append(event))
    if result["status"]!="zero_representable_projected_step" or len(zero_events)!=1:
        raise AssertionError("A clipped zero step was mislabeled")
    failures=[]
    for label,gradient,error_type in (("underflow",np.full(FREE_SIZE,1e-200),FloatingPointError),
                                     ("nonfinite",np.full(FREE_SIZE,np.inf),ValueError)):
        records=[]
        try:
            search(origin,gradient,0.,0.,
                lambda *_:(_ for _ in ()).throw(AssertionError("Invalid proposal evaluated")),
                lambda event,candidate,value:records.append(event))
        except error_type:
            pass
        else:
            raise AssertionError("Unrepresentable proposal was accepted")
        if len(records)!=1 or records[0]["status"]!="proposal_geometry_failure":
            raise AssertionError("Failed proposal attempt was not retained")
        failures.append({"case":label,"record":records[0]})
    result={"analytic_continuation":"four versus two+serialized-state+two, exact arrays and canonical decisions",
            "external_veto_trials":len(events),"zero_step_count":1,"numeric_refusals":failures,
            "real_model_training_updates":0,"scope":"algorithm-state check, not a resumed benchmark claim"}
    write_json(store.root/"SEARCH_CHECKS.json",result)
    return result
