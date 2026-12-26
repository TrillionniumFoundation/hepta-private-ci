"""The fixed 15 directional checks and 13 explicit interface refusals."""
from contextlib import contextmanager
from dataclasses import replace
import numpy as np
import natural400_input as ni
import natural400_readout as nr
import qvi_batch as q
from natural400_common import owned
from natural400_fixtures import H,ATOL,RTOL,N,DEPTH,changed_embedding

STATE_NAMES=("boundary","active","age","escape")
INPUT_NAMES=("stem_w","stem_b","fusion_w","fusion_b","embedding","missing")
READOUT_NAMES=("boundary","active_zero_sum","age_zero_sum","escape_compensated")
CHAIN_NAMES=("body","adapter","stem_w","fusion_w","embedding")
REFUSAL_NAMES=("input_f32","input_shape","missing_range","embedding_norm",
 "input_nonfinite","target_keyword","changed_weights","changed_tape",
 "replaced_owner","mass_defect","negative_mass","boundary",
 "replaced_readout_state")
CASE_NAMES=tuple("input_"+n for n in INPUT_NAMES)+tuple("readout_"+n for n in READOUT_NAMES)+tuple("chain_"+n for n in CHAIN_NAMES)+REFUSAL_NAMES

@contextmanager
def observed_physics(meter):
    original_step,original_initial=q.step,q.initial_state
    def step(*args,**kwargs):
        return meter.call("qvi_step",original_step,*args,**kwargs)
    def initial(*args,**kwargs):
        return meter.call("qvi_initial_state",original_initial,*args,**kwargs)
    q.step,q.initial_state=step,initial
    try:
        yield
    finally:
        q.step,q.initial_state=original_step,original_initial

def input_owner(meter,values):
    return meter.call("input_weights",ni.weights,
        *(values[name] for name in ni.SHAPES))

def readout(meter,state):
    words=meter.call("readout_state_words",nr.state_words,
                    *(state[name] for name in STATE_NAMES))
    return meter.call("readout_forward",nr.forward,words)

def chain(meter,owner,embedding,missing,body,adapter):
    x,tape=meter.call("input_forward",ni.forward,owner,embedding,missing)
    trace=meter.call("qvi_rollout",q.rollout,body,x,DEPTH,adapter=adapter)
    state=dict(zip(STATE_NAMES,trace.state(DEPTH).arrays()))
    value,rtape=readout(meter,state)
    return value,(x,tape,trace,rtape)

def comparison(meter,rows,name,plus,minus,analytic):
    finite_difference=(plus-minus)/(2*H)
    error=abs(finite_difference-analytic)
    tolerance=ATOL+RTOL*max(abs(analytic),abs(finite_difference))
    actual=np.array([plus,minus,analytic,finite_difference,error,tolerance],dtype="<f8")
    saved=meter.store.snapshot("direction_return",actual)
    finite=bool(np.isfinite(actual).all())
    passed=finite and error<=tolerance
    row={"name":name,"kind":"central_directional_derivative","h":H,
         "atol":ATOL,"rtol":RTOL,"scale":"max(abs(analytic),abs(finite_difference))",
         "returned_scalars":saved,"finite":finite,"passed":bool(passed)}
    if finite:
        row.update(plus=plus,minus=minus,analytic=analytic,
                   finite_difference=finite_difference,error=error,tolerance=tolerance)
    meter.store.event("comparison_before_assert",row)
    rows.append(row)
    if not passed:raise AssertionError("Fixed directional check failed: "+name)

def positives(meter,f):
    rows=[]
    meter.case="input_base"
    owner=input_owner(meter,f["weights"])
    _,input_tape=meter.call("input_forward",ni.forward,owner,f["embedding"],f["missing"])
    input_bar=meter.call("input_pullback",ni.pullback,input_tape,f["input_cotangent"])
    for name in INPUT_NAMES:
        meter.case="input_"+name
        analytic=meter.dot(input_bar[name],f["input_directions"][name],"analytic")
        values=[]
        for sign in (1.,-1.):
            changed=owner;embedding=f["embedding"];missing=f["missing"]
            if name in ni.SHAPES:
                weights={k:v.copy() for k,v in f["weights"].items()}
                weights[name]+=sign*H*f["input_directions"][name]
                changed=input_owner(meter,weights)
            elif name=="embedding":
                embedding=changed_embedding(embedding,sign*H*f["input_directions"][name])
            else:
                missing=missing+sign*H*f["input_directions"][name]
            value,_=meter.call("input_forward",ni.forward,changed,embedding,missing)
            values.append(meter.dot(value,f["input_cotangent"],"objective"))
        comparison(meter,rows,meter.case,*values,analytic)
    meter.case="readout_base"
    _,readout_tape=readout(meter,f["state"])
    readout_bar=meter.call("readout_pullback",nr.pullback,readout_tape,f["readout_cotangent"])
    for name in READOUT_NAMES:
        meter.case="readout_"+name;direction=f["readout_directions"][name]
        analytic=sum(meter.dot(readout_bar[k],direction[k],"analytic") for k in STATE_NAMES)
        values=[]
        for sign in (1.,-1.):
            state={k:f["state"][k]+sign*H*direction[k] for k in STATE_NAMES}
            value,_=readout(meter,state)
            values.append(meter.dot(value,f["readout_cotangent"],"objective"))
        comparison(meter,rows,meter.case,*values,analytic)
    meter.case="chain_base"
    _,(x,tape,trace,rtape)=chain(meter,owner,f["embedding"],f["missing"],f["body"],f["adapter"])
    rbar=meter.call("readout_pullback",nr.pullback,rtape,f["chain_cotangent"])
    terminal=q.State(*(rbar[k] for k in STATE_NAMES))
    body_bar,held_bar,initial_bar=meter.call("qvi_pullback",q.pullback,trace,
        np.zeros((DEPTH+1,N,8),dtype="<f8"),terminal=terminal)
    initial_body,initial_x,adapter_bar=meter.call("qvi_initial_pullback",
        q.initial_pullback,f["body"],x,f["adapter"],trace.initial,initial_bar)
    body_bar=body_bar+initial_body
    xbar=held_bar.sum(axis=0)+initial_x
    meter.store.snapshot("combined_chain_bars",{"body":body_bar,"held":held_bar,
        "initial_input":initial_x,"combined_input":xbar,"adapter":adapter_bar,
        "initial_body":initial_body})
    encoded=meter.call("input_pullback",ni.pullback,tape,xbar)
    bars={"body":body_bar,"adapter":adapter_bar,"stem_w":encoded["stem_w"],
          "fusion_w":encoded["fusion_w"],"embedding":encoded["embedding"]}
    for name in CHAIN_NAMES:
        meter.case="chain_"+name
        analytic=meter.dot(bars[name],f["chain_directions"][name],"analytic")
        values=[]
        for sign in (1.,-1.):
            changed=owner;embedding=f["embedding"]
            body=f["body"];adapter=f["adapter"]
            delta=sign*H*f["chain_directions"][name]
            if name=="body":body=body+delta
            elif name=="adapter":adapter=adapter+delta
            elif name=="embedding":embedding=changed_embedding(embedding,delta)
            else:
                weights={k:v.copy() for k,v in f["weights"].items()}
                weights[name]+=delta;changed=input_owner(meter,weights)
            value,_=chain(meter,changed,embedding,f["missing"],body,adapter)
            values.append(meter.dot(value,f["chain_cotangent"],"objective"))
        comparison(meter,rows,meter.case,*values,analytic)
    return rows,owner,input_tape,readout_tape

def refusal(meter,rows,name,operation,function,args,kwargs,error_type,message):
    meter.phase="rejection";meter.case=name
    captured=None
    try:
        meter.call(operation,function,*args,**kwargs)
    except BaseException as error:
        captured=error
    passed=type(captured) is error_type and message in str(captured)
    row={"name":name,"kind":"explicit_interface_refusal",
        "expected_type":error_type.__name__,"expected_message_substring":message,
        "actual_error":None if captured is None else
            {"type":type(captured).__name__,"message":str(captured)},
        "passed":bool(passed)}
    meter.store.event("refusal_before_assert",row);rows.append(row)
    if not passed:
        raise AssertionError("Fixed refusal failed: "+name) from captured
    if meter.logging_errors:
        raise OSError("A refusal return was not durably preserved")

def negatives(meter,f,rows,owner,input_tape,readout_tape):
    z,c=f["embedding"],f["missing"]
    args=(owner,z,c)
    refusal(meter,rows,"input_f32","input_forward",ni.forward,
        (owner,z.astype("<f4"),c),{},ValueError,"embedding requires")
    refusal(meter,rows,"input_shape","input_forward",ni.forward,
        (owner,z[:,:,:767],c),{},ValueError,"embedding requires")
    bad=c.copy();bad[0,0]=-.125
    refusal(meter,rows,"missing_range","input_forward",ni.forward,
        (owner,z,bad),{},ValueError,"Input-derived missing fractions")
    bad=z.copy();bad[0,0]*=2
    refusal(meter,rows,"embedding_norm","input_forward",ni.forward,
        (owner,bad,c),{},ValueError,"Per-modality normalized")
    bad=z.copy();bad[0,0,0]=np.nan
    refusal(meter,rows,"input_nonfinite","input_forward",ni.forward,
        (owner,bad,c),{},ValueError,"embedding requires")
    # No target value is constructed or consumed: None tests a forbidden keyword.
    refusal(meter,rows,"target_keyword","input_forward",ni.forward,
        args,{"target":None},TypeError,"unexpected keyword argument 'target'")
    bad=owner.stem_w.copy();bad[0,0,0]+=.001
    damaged=replace(owner,stem_w=owned(bad))
    refusal(meter,rows,"changed_weights","input_forward",ni.forward,
        (damaged,z,c),{},ValueError,"Input weight words changed")
    bad=input_tape.output.copy();bad[0,0]+=.001
    damaged=replace(input_tape,output=owned(bad))
    refusal(meter,rows,"changed_tape","input_pullback",ni.pullback,
        (damaged,f["input_cotangent"]),{},ValueError,"Input tape changed")
    meter.phase="rejection_setup";meter.case="replaced_owner_setup"
    weights={k:v.copy() for k,v in f["weights"].items()};weights["fusion_b"][0]+=.001
    different_owner=input_owner(meter,weights)
    changed=replace(input_tape,owner=different_owner)
    refusal(meter,rows,"replaced_owner","input_pullback",ni.pullback,
        (changed,f["input_cotangent"]),{},ValueError,"Input tape changed")
    bad={k:v.copy() for k,v in f["state"].items()};bad["escape"][0,0]+=.001
    refusal(meter,rows,"mass_defect","readout_state_words",nr.state_words,
        tuple(bad[k] for k in STATE_NAMES),{},ValueError,"Original full400 mass tolerance")
    bad={k:v.copy() for k,v in f["state"].items()}
    lost=bad["active"][0,0,0]+.01;bad["active"][0,0,0]=-.01
    bad["escape"][0,0]+=lost
    refusal(meter,rows,"negative_mass","readout_state_words",nr.state_words,
        tuple(bad[k] for k in STATE_NAMES),{},ValueError,"Negative state mass")
    bad={k:v.copy() for k,v in f["state"].items()};bad["boundary"][0,0]=nr.HIGH+.001
    refusal(meter,rows,"boundary","readout_state_words",nr.state_words,
        tuple(bad[k] for k in STATE_NAMES),{},ValueError,"Original full400 boundary domain")
    meter.phase="rejection_setup";meter.case="replaced_readout_state_setup"
    valid={k:v.copy() for k,v in f["state"].items()};valid["boundary"][0,0]+=.001
    other=meter.call("readout_state_words",nr.state_words,*(valid[k] for k in STATE_NAMES))
    changed=replace(readout_tape,state=other)
    refusal(meter,rows,"replaced_readout_state","readout_pullback",nr.pullback,
        (changed,f["readout_cotangent"]),{},ValueError,"Readout tape changed")

EXPECTED_POSITIVE={
 "input_weights":13,"input_forward":24,"input_pullback":2,
 "readout_state_words":20,"readout_forward":20,"readout_pullback":2,
 "qvi_rollout":11,"qvi_initial_state":11,"qvi_step":176,
 "qvi_pullback":1,"qvi_initial_pullback":1}
EXPECTED_REJECTIONS={"input_forward":7,"input_pullback":2,
                     "readout_state_words":3,"readout_pullback":1}
EXPECTED_SETUP={"input_weights":1,"readout_state_words":1}

def run(meter,fixture):
    with observed_physics(meter):
        rows,owner,input_tape,readout_tape=positives(meter,fixture)
    negatives(meter,fixture,rows,owner,input_tape,readout_tape)
    expected={}
    for name,n in EXPECTED_POSITIVE.items():
        expected["positive:"+name]={"requested":n,"attempted":n,"returned":n,"failed":0}
    for name,n in EXPECTED_REJECTIONS.items():
        expected["rejection:"+name]={"requested":n,"attempted":n,"returned":0,"failed":n}
    for name,n in EXPECTED_SETUP.items():
        expected["rejection_setup:"+name]={"requested":n,"attempted":n,"returned":n,"failed":0}
    arithmetic={"objective_dot_attempted":30,"objective_dot_completed":30,
                "analytic_dot_attempted":27,"analytic_dot_completed":27}
    actual=meter.record()
    meter.store.event("all_counts_before_assert",{
        "actual":actual,"expected_calls":expected,"expected_arithmetic":arithmetic,
        "actual_case_names":[r["name"] for r in rows],"expected_case_names":list(CASE_NAMES)})
    if actual["calls"]!=expected or actual["arithmetic"]!=arithmetic or actual["logging_errors"]:
        raise AssertionError("Actual invocation accounting differs from fixed matrix")
    if [r["name"] for r in rows]!=list(CASE_NAMES) or not all(r["passed"] for r in rows):
        raise AssertionError("Fixed 28-case order/outcome differs")
    return {"schema":"hepta.natural400.interface-qualification.v1","passed":True,
        "fixed_cases":28,"directional_checks":15,"explicit_refusals":13,
        "case_names":list(CASE_NAMES),"cases":rows,"actual_counts":actual,
        "input_parameter_words":12409,"body_parameter_words":76,
        "initial_adapter_words":48,"observed_batch_size":N,"ticks_per_rollout":DEPTH,
        "new_qvi_rollout_returns":11,"actual_qvi_step_returns":176,
        "new_foundation_encoder_calls":0,"old_bank_reads":0,"target_value_reads":0,
        "codec_calls":0,"parameter_updates":0,"rust_executions":0,"hia_calls":0,
        "scope":"Synthetic input adapter, original NumPy full400 reference, affine 16-feature readout; no natural-data or training performance claim",
        "identity_scope":"Content seals; different valid content owners/states are rejected against an old tape. Same-word independent Python instances are not claimed to be rejected.",
        "timing_scope":"Instrumented qualification wall includes original retention; not a hardware latency benchmark"}
