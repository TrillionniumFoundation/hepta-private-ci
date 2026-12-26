"""Ten fixed composition boundaries; no finite-difference or old-matrix replay."""
from contextlib import contextmanager
from dataclasses import replace
from hashlib import sha256
import numpy as np
import natural400_composed as composed
import natural400_heads as heads
import natural400_readout as readout
from natural400_common import owned

POSITIVE_NAMES=("interior","upper","lower","boundary")
REFUSAL_NAMES=("feature_not_state","target_keyword","changed_head_output",
               "changed_readout_output","different_head_owner","reassociated_readout")
CASE_NAMES=POSITIVE_NAMES+REFUSAL_NAMES

@contextmanager
def observed_primitives(meter):
    originals=[]
    def wrap(operation,original):
        def call(*args,**kwargs):
            return meter.call(operation,original,*args,**kwargs)
        return call
    for module,name,label in ((readout,"forward","readout_forward"),
                              (heads,"pullback","head_pullback"),
                              (readout,"pullback","readout_pullback")):
        original=getattr(module,name);originals.append((module,name,original))
        setattr(module,name,wrap(label,original))
    try:yield
    finally:
        for module,name,original in originals:setattr(module,name,original)

def relation(actual,expected,name,require_bytes):
    shape=(type(actual) is np.ndarray and type(expected) is np.ndarray
           and actual.dtype==expected.dtype and actual.shape==expected.shape)
    a=actual.tobytes(order="C");b=expected.tobytes(order="C")
    finite=bool(np.isfinite(actual).all() and np.isfinite(expected).all())
    equal=bool(shape and np.array_equal(actual,expected))
    words=bool(shape and a==b)
    return {"name":name,"coordinates":int(actual.size),"shape_dtype_equal":bool(shape),
        "finite":finite,"numeric_equal":equal,"c_order_bytes_equal":words,
        "actual_sha256":sha256(a).hexdigest(),"expected_sha256":sha256(b).hexdigest(),
        "zero_sign_scope":"byte equality for forward; numerical equality permits signed zeros in VJP",
        "passed":bool(finite and (words if require_bytes else equal))}

def compare_heads(actual,expected):
    rows=[relation(actual.features,expected.features,"features",True)]
    for name in ("raws","outputs"):
        rows.extend(relation(a,b,name+str(m),True) for m,(a,b) in
                    enumerate(zip(getattr(actual,name),getattr(expected,name))))
    return rows

def linear_oracle(features):
    """Only an algebraic sentinel reference; no head/readout reverse call."""
    n=len(features)
    weights=tuple(np.zeros((d,16),dtype="<f8") for d in heads.DIMENSIONS)
    biases=tuple(np.zeros((d,),dtype="<f8") for d in heads.DIMENSIONS)
    weights[0][8]=features[0]+features[1];biases[0][8]=2.
    state={"boundary":np.zeros((n,8),dtype="<f8"),
           "active":np.zeros((n,8,40),dtype="<f8"),
           "age":np.zeros((n,8,8),dtype="<f8"),
           "escape":np.zeros((n,8),dtype="<f8")}
    state["active"][:,0,:]=2*readout.ACTIVE_WEIGHTS
    state["age"][:,0,:]=2*readout.AGE_WEIGHTS
    state["escape"][:,0]=2.
    return {"weights":weights,"biases":biases,"state":state}

def compare_bars(actual,expected):
    rows=[]
    for name in ("weights","biases"):
        rows.extend(relation(a,b,name+str(m),False) for m,(a,b) in
                    enumerate(zip(actual[name],expected[name])))
    rows.extend(relation(actual["state"][name],expected["state"][name],name,False)
                for name in ("boundary","active","age","escape"))
    return rows

def expect_refusal(meter,operation,function,args,kwargs,error_type,message):
    captured=None
    try:meter.call(operation,function,*args,**kwargs)
    except BaseException as error:captured=error
    passed=type(captured) is error_type and message in str(captured)
    row={"expected_type":error_type.__name__,"expected_message_substring":message,
        "actual_error":None if captured is None else
        {"type":type(captured).__name__,"message":str(captured)},"passed":bool(passed)}
    meter.store.event("refusal_return_before_assert",row)
    if not passed:raise AssertionError("Unexpected composition refusal outcome") from captured
    if meter.logging_errors:raise OSError("Actual refusal was not completely retained")
    return row

def case_return(meter,rows,row):
    meter.store.event("case_return_before_assert",row);rows.append(row)
    if row.get("passed") is not True:
        raise AssertionError("Fixed composition case failed: "+row["name"])

def run_cases(meter,fixture):
    rows=[];states={};tapes={}
    meter.phase="setup";meter.case="sentinel_owner"
    base=meter.call("head_owner",heads.make_owner,fixture["weights"],fixture["biases"])
    for name in POSITIVE_NAMES:
        meter.case="state_"+name;raw=fixture["states"][name]
        states[name]=meter.call("state_admission",readout.state_words,
            *(raw[k] for k in ("boundary","active","age","escape")))
    for name in POSITIVE_NAMES:
        meter.phase="positive";meter.case=name
        tape=meter.call("composed_forward",composed.forward,base,states[name])
        tapes[name]=tape;checks=[]
        if name=="upper":
            meter.phase="legacy_refusal"
            legacy=expect_refusal(meter,"legacy_head_forward",heads.forward,
                (base,tape.readout_tape.output),{},ValueError,
                "Complete-state readout range exceeded")
            meter.phase="positive"
            actual=meter.call("composed_pullback",composed.pullback,
                              base,tape,fixture["output_bars"])
            expected=meter.call("linear_oracle",linear_oracle,tape.head_tape.features)
            checks=compare_bars(actual,expected)
            row={"name":name,"kind":"new_source_domain_and_independent_linear_vjp",
                 "legacy_refusal":legacy,"comparisons":checks,
                 "vjp_coordinates":sum(x["coordinates"] for x in checks),
                 "passed":bool(legacy["passed"] and all(x["passed"] for x in checks))}
        else:
            old=meter.call("legacy_head_forward",heads.forward,base,tape.readout_tape.output)
            checks=compare_heads(tape.head_tape,old)
            row={"name":name,"kind":"exact_legacy_arithmetic_on_shared_domain",
                 "comparisons":checks,"forward_coordinates":sum(x["coordinates"] for x in checks),
                 "passed":bool(all(x["passed"] for x in checks))}
        case_return(meter,rows,row)

    meter.phase="rejection";meter.case="feature_not_state"
    caught=expect_refusal(meter,"composed_forward",composed.forward,
        (base,tapes["upper"].readout_tape.output),{},TypeError,
        "An admitted full400 state is required")
    case_return(meter,rows,{"name":meter.case,"kind":"explicit_interface_refusal",**caught})

    meter.case="target_keyword"
    caught=expect_refusal(meter,"composed_forward",composed.forward,
        (base,states["upper"]),{"targets":None},TypeError,
        "unexpected keyword argument 'targets'")
    case_return(meter,rows,{"name":meter.case,"kind":"python_argument_binding_refusal",
        "api_attempts":1,"function_body_entered":False,**caught})

    meter.case="changed_head_output"
    tape=tapes["upper"];outputs=list(tape.head_tape.outputs)
    outputs[1]=outputs[1].copy();outputs[1][0,0]=.5
    bad_head=replace(tape.head_tape,outputs=tuple(owned(a) for a in outputs))
    damaged=replace(tape,head_tape=bad_head)
    caught=expect_refusal(meter,"composition_validate",composed.validate,
        (base,damaged),{},ValueError,"Retained head words changed")
    case_return(meter,rows,{"name":meter.case,"kind":"explicit_identity_refusal",**caught})

    meter.case="changed_readout_output"
    changed=tape.readout_tape.output.copy();changed[0,0]+=.125
    bad_readout=replace(tape.readout_tape,output=owned(changed))
    damaged=replace(tape,readout_tape=bad_readout)
    caught=expect_refusal(meter,"composition_validate",composed.validate,
        (base,damaged),{},ValueError,"Readout tape changed")
    case_return(meter,rows,{"name":meter.case,"kind":"explicit_identity_refusal",**caught})

    meter.phase="rejection_setup";meter.case="different_head_owner_setup"
    weights=list(fixture["weights"]);weights[0]=weights[0].copy();weights[0][16,0]=.5
    other=meter.call("head_owner",heads.make_owner,tuple(weights),fixture["biases"])
    meter.phase="rejection";meter.case="different_head_owner"
    caught=expect_refusal(meter,"composition_validate",composed.validate,
        (other,tape),{},ValueError,"Exact composition tape and original head owner required")
    case_return(meter,rows,{"name":meter.case,"kind":"explicit_identity_refusal",**caught})

    meter.case="reassociated_readout"
    damaged=replace(tapes["interior"],readout_tape=tapes["lower"].readout_tape)
    caught=expect_refusal(meter,"composition_validate",composed.validate,
        (base,damaged),{},ValueError,"Actual readout/head binding words differ")
    case_return(meter,rows,{"name":meter.case,"kind":"explicit_identity_refusal",**caught})
    return rows

EXPECTED={
 "setup":{"head_owner":1,"state_admission":4},
 "positive":{"composed_forward":4,"readout_forward":4,"legacy_head_forward":3,
             "composed_pullback":1,"head_pullback":1,"readout_pullback":1,"linear_oracle":1},
 "legacy_refusal":{"legacy_head_forward":1},
 "rejection_setup":{"head_owner":1},
 "rejection":{"composed_forward":2,"composition_validate":4}}

def run(meter,fixture):
    with observed_primitives(meter):
        rows=run_cases(meter,fixture)
    expected={}
    for phase,operations in EXPECTED.items():
        failed=phase in ("legacy_refusal","rejection")
        for name,n in operations.items():
            expected[phase+":"+name]={"requested":n,"attempted":n,
                "returned":0 if failed else n,"failed":n if failed else 0}
    arithmetic={"objective_dot_attempted":0,"objective_dot_completed":0,
                "analytic_dot_attempted":0,"analytic_dot_completed":0}
    actual=meter.record()
    meter.store.event("all_counts_before_assert",{"actual":actual,"expected_calls":expected,
        "expected_arithmetic":arithmetic,"case_names":[r["name"] for r in rows],
        "expected_case_names":list(CASE_NAMES)})
    if actual["calls"]!=expected or actual["arithmetic"]!=arithmetic or actual["logging_errors"]:
        raise AssertionError("Actual fixed composition accounting differs")
    if [r["name"] for r in rows]!=list(CASE_NAMES) or not all(r["passed"] for r in rows):
        raise AssertionError("Fixed ten-case order/outcome differs")
    forward_coordinates=sum(r.get("forward_coordinates",0) for r in rows)
    vjp_coordinates=sum(r.get("vjp_coordinates",0) for r in rows)
    meter.store.event("comparison_totals_before_assert",{
        "forward_coordinates":forward_coordinates,"vjp_coordinates":vjp_coordinates,
        "expected_forward_coordinates":573792,"expected_vjp_coordinates":813536})
    if forward_coordinates!=573792 or vjp_coordinates!=813536:
        raise AssertionError("Complete head/state comparison scope differs")
    def returned(key):return actual["calls"][key]["returned"]
    complete=returned("positive:composed_forward")+returned("positive:legacy_head_forward")
    return {"schema":"hepta.natural400.composition-qualification.v1","passed":True,
        "fixed_cases":10,"positive_cases":4,"explicit_refusals":6,"legacy_boundary_refusals":1,
        "case_names":list(CASE_NAMES),"cases":rows,"actual_counts":actual,
        "head_parameter_words":812736,"head_batch":2,
        "actual_composed_forward_returns":returned("positive:composed_forward"),
        "actual_readout_forward_returns":returned("positive:readout_forward"),
        "actual_legacy_forward_returns":returned("positive:legacy_head_forward"),
        "actual_complete_head_calculations":complete,"actual_complete_head_blocks":4*complete,
        "actual_head_block_examples":8*complete,
        "actual_composed_pullback_returns":returned("positive:composed_pullback"),
        "actual_head_pullback_returns":returned("positive:head_pullback"),
        "actual_readout_pullback_returns":returned("positive:readout_pullback"),
        "actual_linear_oracle_returns":returned("positive:linear_oracle"),
        "forward_coordinates_compared":forward_coordinates,"vjp_coordinates_compared":vjp_coordinates,
        "vjp_zero_sign_scope":"Numerical equality admits signed zeros; all original bytes retained.",
        "forward_word_scope":"Actual complete F64 C-order bytes, including signed zeros.",
        "foundation_encoder_calls":0,"old_bank_reads":0,"actual_supervised_target_reads":0,
        "parameter_updates":0,"qvi_rollouts":0,"actual_reward_calls":0,
        "rust_executions":0,"hia_calls":0,"codec_calls":0,"finite_difference_runs":0,
        "old_qualification_replays":0,"soft_codec_derivative_claimed":False,
        "scope":"Fixed synthetic provenance-domain boundary composition and one independent sentinel VJP; not natural quality/training or general IEEE convergence.",
        "counting_scope":"Observed API calls and returned complete-head blocks; not FLOPs. Validation/copy/hash/oracle/IO costs included in actual CPU/wall.",
        "unknown_scope":"A partial call without a retained complete return does not establish the number of internal blocks completed.",
        "identity_scope":"Retained content/provenance, not secret authentication."}
