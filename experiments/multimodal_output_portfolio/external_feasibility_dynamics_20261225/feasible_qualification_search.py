"""Fixed two-stage gate semantics and explicit floating-point failure boundaries."""
from types import SimpleNamespace
import numpy as np
from feasible_search import search
from recording import write_json

def run(store):
    rows=[]
    def case(name,phase,current_ce,current_u,threshold,candidate_ce,candidate_u,expected):
        calls=[];events=[]
        def evaluate(candidate,index):
            calls.append(index)
            return SimpleNamespace(metrics={"external_root_ce":candidate_ce,
                                            "root_recursive_utility":candidate_u})
        try:
            result=search(np.array([0.]),np.array([.001]),current_ce,current_u,threshold,phase,
                evaluate,lambda event,*args:events.append(event))
        except Exception as error:
            write_json(store.root/(name+".json"),{"name":name,"status":"raised",
                "error":repr(error),"paid_calls":len(calls),"events":events})
            raise
        row={"name":name,"status":result["status"],"paid_calls":len(calls),"events":events}
        write_json(store.root/(name+".json"),row)
        rows.append(row);store.journal("fixed_search_semantics",name=name,status=result["status"])
        if result["status"]!=expected:raise AssertionError("The declared stage gate changed")
        return row
    case("restoration_may_lower_ndu","restoration",-.02,1.,.01,-.01,-100.,"accepted")
    case("feasible_ndu_may_spend_surplus","ndu",.02,0.,.01,.015,1.,"accepted")
    row=case("absolute_gate_rejects_every_infeasible_trial","ndu",.02,0.,.01,.009,1.,"search_exhausted")
    if row["paid_calls"]!=12:raise AssertionError("All rejected candidates must be paid")
    failures=[]
    definitions=(
        ("infeasible_ndu_entry",np.array([0.]),np.array([.001]),.009,0.,.01,"ndu",ValueError),
        ("already_feasible_restoration",np.array([0.]),np.array([.001]),.02,0.,.01,"restoration",ValueError),
        ("squared_displacement_underflow",np.array([0.]),np.array([1e-200]),0.,0.,1.,"restoration",FloatingPointError),
        ("lost_nonzero_armijo_threshold",np.array([0.]),np.array([.001]),0.,1e16,-1.,"ndu",FloatingPointError))
    for name,v,g,ce,u,t,phase,kind in definitions:
        calls=[];events=[]
        def forbidden(*args):
            calls.append(True);raise AssertionError("A pre-evaluation refusal attempted a model")
        outcome="returned";message=None
        try:search(v,g,ce,u,t,phase,forbidden,lambda event,*args:events.append(event))
        except kind as error:message=str(error);outcome="expected_refusal"
        except Exception as error:
            write_json(store.root/(name+".json"),{"name":name,"status":"unexpected_exception",
                "error":repr(error),"events":events,"model_calls":len(calls)})
            raise
        row={"name":name,"status":outcome,"error":message,"events":events,"model_calls":len(calls)}
        write_json(store.root/(name+".json"),row)
        if outcome!="expected_refusal":raise AssertionError("An invalid phase/numeric boundary was accepted")
        if calls:raise AssertionError("The pre-evaluation contract was violated")
        failures.append(row)
    result={"status":"passed","gate_cases":3,"pre_evaluation_failures":4,
            "rows":rows,"failures":failures,"physical_model_calls":0}
    write_json(store.root/"TWO_PHASE_GATE_CASES.json",result)
    return result

