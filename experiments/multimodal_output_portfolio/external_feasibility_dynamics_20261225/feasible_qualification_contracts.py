"""Fixed early rejection and paid-prefix cases for the new objective interface."""
import copy
from types import SimpleNamespace
import numpy as np
from counting import trace_calls,public_counts
from recording import write_json
from feasible_assessment import FeasibleEvaluator
from external_objective import evaluate
from external_adjoint import gradients
from baseline_ce_pullback import input_pullback,constraint_input_pullback
from feasible_state import check_method_state
from continuation_state import restore_checkpoint
from feasible_qualification_fixture import LinearEvaluator,fixture_reference

def run(store,anchor,reference,evaluator,base,fixture_root,binding):
    cases=[]
    p=anchor.parameters
    kwargs=(
        ("unknown_loss",{"objective_kind":"unknown"}),
        ("duplicate_reverse",{"gradient_targets":("external","external")}),
        ("unknown_reverse",{"gradient_targets":("external","wrong")}),
        ("selected_reverse_missing",{"objective_kind":"ndu","gradient_targets":("external",)}),
        ("empty_gradient",{"gradient":True,"gradient_targets":()}),
        ("unknown_ablation",{"gradient":True,"ablation":"wrong"}),
        ("ablation_without_reverse",{"ablation":"omit_actor_state"}))
    for name,args in kwargs:
        cases.append((name,lambda a=args:evaluator.assess(p,**a)))
    for name,key,index in (("frozen_encoder","encoder_w",(0,0)),("frozen_adapter","adapter",(0,0)),
            ("frozen_head","head_w",(0,0)),("frozen_actor","actor_w",(0,0)),
            ("frozen_initial_boundary","body",68)):
        changed={k:v.copy() for k,v in p.items()};changed[key][index]+=.01
        cases.append((name,lambda z=changed:evaluator.assess(z)))
    missing=int(np.flatnonzero(reference.core.MISSING)[0])
    visible=int(np.flatnonzero(reference.core.VISIBLE)[0])
    bad=evaluator.observed.copy();bad[0,missing]=.1
    cases.append(("missing_target_in_input",lambda:FeasibleEvaluator(anchor,reference,bad)))
    nonfinite=evaluator.observed.copy();nonfinite[0,visible]=np.nan
    cases.append(("nonfinite_input",lambda:FeasibleEvaluator(anchor,reference,nonfinite)))
    cases.append(("wrong_input_shape",lambda:FeasibleEvaluator(anchor,reference,evaluator.observed[:,:63])))
    wrong=copy.copy(base.tree)
    cases.extend((
        ("different_tree_gradient",lambda:gradients(reference,wrong,base.external_objective,anchor.provider)),
        ("different_tree_shared_terminal",lambda:evaluate(reference,wrong,base.objective.law,shared_ndu=base.objective)),
        ("different_tree_baseline",lambda:input_pullback(reference,anchor,wrong,base.external_objective)),
        ("undeclared_law_provider",lambda:gradients(reference,base.tree,base.external_objective,SimpleNamespace())),
        ("negative_constraint_margin",lambda:constraint_input_pullback(reference,anchor,base.tree,
                                                         base.external_objective,margin=-1.))))
    ref=fixture_reference(reference)
    state,fake=restore_checkpoint(fixture_root,binding,anchor,ref,LinearEvaluator)
    for name,change in (
        ("phase_counter_reset",lambda s:s.update(restoration_iterations=0)),
        ("fixed_baseline_changed",lambda s:s.update(baseline_ce=s["baseline_ce"]+.001)),
        ("entry_assessment_splice",lambda s:s["feasibility_entry"].update(assessment_id=999)),
        ("pending_finished_phase",lambda s:s.update(learning_phase="finished"))):
        changed=copy.deepcopy(state);change(changed)
        cases.append((name,lambda s=changed:check_method_state(s,anchor,fake)))
    if len(cases)!=24:raise AssertionError("The fixed early-rejection count changed")
    rows=[]
    for name,callback in cases:
        store.journal("before_external_refusal",name=name)
        with trace_calls(reference,len(evaluator.observed)) as trace:
            try:callback()
            except (ValueError,TypeError) as error:message=str(error)
            else:raise AssertionError("An invalid request was accepted: "+name)
        counts=public_counts(trace)
        if any(v["attempted"] for v in counts["counts"].values()):
            raise AssertionError("An early refusal performed physical or reverse work")
        rows.append({"name":name,"exception":message,"calls":counts})
        store.journal("after_external_refusal",name=name,exception=message)
    import feasible_assessment as module
    original=module.external_gradients
    def injected(*args,**kwargs):
        raise RuntimeError("fixed qualification failure after complete physical forward")
    store.journal("before_paid_prefix_injection")
    try:
        module.external_gradients=injected
        try:evaluator.assess(p,gradient=True)
        except module.AttemptFailure as error:
            store.failure("EXPECTED_PAID_PREFIX",error,p)
            counts=public_counts(error.trace)
            if (counts["counts"]["qvi_step"]["completed"]!=320
                    or counts["counts"]["initial_state"]["completed"]!=1
                    or counts["counts"]["qvi_reverse_segment"]["attempted"]!=0
                    or evaluator.operation_records[-1]["status"]!="failed"):
                raise AssertionError("The rejected reverse lost already paid forward work")
        else:raise AssertionError("The fixed post-forward injection was ignored")
    finally:module.external_gradients=original
    result={"status":"passed","early_refusals":24,"paid_prefix_injections":1,"rows":rows,
            "paid_prefix_counts":counts,"science_after_expected_failure":False}
    write_json(store.root/"EXTERNAL_INTERFACE_REFUSALS.json",result)
    return result

