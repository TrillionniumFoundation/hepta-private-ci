"""Frozen-block pre-forward rejection and true Emit3/paid Emit4 boundaries."""
from dataclasses import replace
from types import SimpleNamespace
import numpy as np
from anchor import array_identity,parameters_digest,body_words_digest
from assessment import Evaluator
from deployment import emit_forward,sampled
from recording import write_json


def run(store,evaluator,base):
    anchor,reference=evaluator.anchor,evaluator.reference
    vector=anchor.free_vector()
    invariants=[]
    for name,index in (("body_only",3),("driver_only",70)):
        candidate=vector.copy();candidate[index]+=.01
        parameters=anchor.parameters_at(candidate)
        store.journal("before_invariance_forward",name=name)
        value=evaluator.assess(parameters)
        store.assessment("invariance_"+name,value,anchor,reference,full=True)
        same_body=body_words_digest(parameters)==body_words_digest(anchor.parameters)
        if (parameters_digest(parameters)==anchor.parameter_id or same_body!=(name=="driver_only")
                or array_identity(value.tree.nodes[()].policy)!=array_identity(base.tree.nodes[()].policy)
                or any(array_identity(value.tree.nodes[()].signals[a].probability_plus)!=
                       array_identity(base.tree.nodes[()].signals[a].probability_plus) for a in (1,2))):
            raise AssertionError("Frozen root law or complete/body identity scope changed")
        invariants.append({"case":name,"complete_identity_changed":True,"body_identity_unchanged":same_body})
    raw=evaluator.observed[:1].copy()
    static=emit_forward(anchor,reference,anchor.parameters,raw)
    dynamic=sampled(anchor,reference,anchor.parameters,raw,
                    actor_uniforms=(0.,0.,0.),result_uniforms=(.25,.75))
    if (array_identity(static.outputs)!=array_identity(dynamic.outputs)
            or array_identity(static.state.flat())!=array_identity(dynamic.state.flat())
            or static.ledger["units_per_example"]!=3 or dynamic.work_units!=4
            or dynamic.path!=() or len(dynamic.visited)!=1
            or static.calls["counts"]["actor"]["attempted"]!=0):
        raise AssertionError("Controller-free Emit3 and actual paid Emit4 disagree")
    cases=[]
    frozen=("encoder_w","encoder_b","adapter","actor_w","actor_b","head_w","head_b")
    for name in frozen:
        p={k:v.copy() for k,v in anchor.parameters.items()};p[name].flat[0]+=.01
        cases.append((name,anchor,p,raw))
    p={k:v.copy() for k,v in anchor.parameters.items()};p["body"][68]+=.01
    cases.append(("initial_body_tail",anchor,p,raw))
    for name,value in (("nonfinite_free",float("nan")),("out_of_box_free",17.)):
        p={k:v.copy() for k,v in anchor.parameters.items()};p["body"][0]=value
        cases.append((name,anchor,p,raw))
    p={k:v.copy() for k,v in anchor.parameters.items()};p["driver_raw"]=p["driver_raw"].astype(np.float32)
    cases.append(("non_f64_block",anchor,p,raw))
    for name,index,value in (("hidden_pixel",int(np.flatnonzero(reference.core.MISSING)[0]),.3),("nonfinite_input",int(np.flatnonzero(reference.core.VISIBLE)[0]),float("nan"))):
        observed=raw.copy();observed[0,index]=value
        cases.append((name,anchor,anchor.parameters,observed))
    mean=anchor.mean.copy();mean[int(np.flatnonzero(reference.core.VISIBLE)[0])]+=.01
    cases.append(("changed_frozen_mean",replace(anchor,mean=mean),anchor.parameters,raw))
    changed_signal=reference.signal.FrozenVisibleKernel(anchor.signal.weight,anchor.signal.bias+.01)
    cases.append(("changed_visible_kernel",replace(anchor,signal=changed_signal),anchor.parameters,raw))
    provider=anchor.provider
    changed_provider=reference.dep.target_law.FrozenAffineLawMap(
        provider.weight,provider.bias+.01,provider.labels,provider.missing_templates)
    cases.append(("changed_target_law",replace(anchor,provider=changed_provider),anchor.parameters,raw))
    attempted=[]
    original=reference.dep.physical.prepare
    def forbidden(*args,**kwargs):
        attempted.append("physics")
        raise AssertionError("Invalid contract reached physical preparation")
    reference.dep.physical.prepare=forbidden
    try:
        for name,test_anchor,parameters,observed in cases:
            store.journal("before_admission_negative",name=name)
            before=len(attempted)
            try:
                emit_forward(test_anchor,reference,parameters,observed)
            except ValueError:
                pass
            else:
                raise AssertionError("Invalid frozen contract was accepted: "+name)
            if len(attempted)!=before:
                raise AssertionError("Frozen-contract rejection occurred after preparation")
    finally:
        reference.dep.physical.prepare=original
    result={"invariance_cases":invariants,"static_emit_units":3,"paid_emit_units":4,
            "actual_static_actor_calls":0,"admission_refusals":len(cases),
            "refusal_names":[row[0] for row in cases],"invalid_physics_calls":len(attempted),
            "same_terminal_law_fee_shift":.0005,"fee_shift_scope":"same actual token/image law; no path change"}
    write_json(store.root/"CONTRACT_CHECKS.json",result)
    return result
