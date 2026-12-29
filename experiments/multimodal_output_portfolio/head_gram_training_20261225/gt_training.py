"""Fixed 16-step real NDU/CE training; Gram proposes, original objective accepts."""
from hq_contracts import arrays, check_anchor, initial_head
from hq_physics import emit
from hq_objective import evaluate
from hq_reverse import pullback
from hq_training import phase, choose
from gt_bridge import solve_and_consume, actual_head
from gt_pins import ITERATIONS, ALPHAS


def train(cache,support,hard_reference,ledger,qp_log):
    current=evaluate(emit(cache,initial_head(cache.anchor,cache.mode),ledger),support,ledger)
    initial=current;history=[];owner_seal=cache.anchor.seal
    for iteration in range(ITERATIONS):
        state=phase(current.external_value,hard_reference)
        objective="ndu" if state=="ndu_feasible" else "external_ce"
        gradient=pullback(current,objective,ledger,omission="complete")
        label="train_"+cache.mode+"_"+str(iteration).zfill(2)
        before=qp_log.result()
        ledger.sink.event("before_gram_request",iteration=iteration,objective=objective,
            phase_name=state,current_ce=current.external_value,current_ndu=current.ndu_value,
            head_seal=current.generation.head.seal,complete_gradient=True,
            gradient_normalization="none",qp_before=before)
        produced,bindings=solve_and_consume(current,gradient,label,qp_log)
        candidates=[]
        for index,(alpha,proposal) in enumerate(zip(ALPHAS,produced["proposals"])):
            if float(proposal["alpha"])!=alpha:
                raise ValueError("The fixed alpha sequence changed")
            trial=actual_head(current,proposal,qp_log.work)
            ledger.sink.arrays("trial_head_"+str(iteration)+"_"+str(index),arrays(trial))
            scored=evaluate(emit(cache,trial,ledger),support,ledger)
            eligible=(proposal["status"] in ("admissible","candidate_collapsed")
                and proposal["checks"]["box_feasible"]
                and proposal["checks"]["exact_saved_x_trust_feasible"])
            record={"index":index,"step":alpha,"head_seal":trial.seal,
                "external_ce":scored.external_value,"ndu":scored.ndu_value,
                "consumer_status":proposal["status"],"eligible_for_acceptance":bool(eligible),
                "all_parameter_words_unchanged":proposal["checks"]["all_parameter_words_unchanged"]}
            ledger.sink.event("trial_returned_before_selection",iteration=iteration,
                phase_name=state,trial=record,request_identity=bindings["request_identity"])
            candidates.append((record,trial,scored))
        eligible=[r for r,_,_ in candidates if r["eligible_for_acceptance"]]
        selected=choose(current.external_value,current.ndu_value,hard_reference,eligible)
        old=current.generation.head.seal
        if selected is not None:
            current=candidates[selected][2]
        record={"iteration":iteration,"phase_name":state,"objective":objective,
            "old_head_seal":old,"selected_trial":selected,"accepted":selected is not None,
            "head_seal":current.generation.head.seal,"external_ce":current.external_value,
            "ndu":current.ndu_value,"qp_exact_zero":produced["qp_exact_zero"],
            "qp_after":qp_log.result(),"trials":[r for r,_,_ in candidates],
            "collapsed_candidate_is_not_stationarity":True}
        ledger.sink.arrays("accepted_state_"+str(iteration),arrays(current.generation.head))
        ledger.sink.event("iteration_complete",record=record)
        history.append(record)
        check_anchor(cache.anchor)
        if cache.anchor.seal!=owner_seal:
            raise AssertionError("The immutable anchor changed")
    return {"initial":initial,"final":current,"head":current.generation.head,"history":history}
