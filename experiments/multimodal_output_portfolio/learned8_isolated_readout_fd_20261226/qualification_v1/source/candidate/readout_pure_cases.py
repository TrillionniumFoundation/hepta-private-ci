"""Eight fixed small-array cases; source-only, never run in preparation.

No bank/model/QVI/head matmul/native C0. The caller supplies the qualified
recorder and budget callback. Every normal result is retained before checks.
This callable is not an outer authorization or a full-tree qualification.
"""
from dataclasses import replace
from fractions import Fraction as Q
import numpy as np
import natural400_readout as old
import learned_mass_readout as new
import readout_fraction_reference as reference
from natural400_common import owned

CASE_NAMES=("R01_zero_endpoint","R02_old_moment_null","R03_fraction_forward_vjp",
    "R04_signed_mass_words","R05_mixture_reject","R06_potential_reject",
    "R07_l1_helper_reject","R08_tape_reject")
ATOL=RTOL=2.0**-38

def arrays(n=1):
    return (np.full((n,8),-.25,dtype="<f8"),np.full((n,8,40),1/64,dtype="<f8"),
            np.full((n,8,8),1/64,dtype="<f8"),np.full((n,8),1/4,dtype="<f8"))

def flatten(value):
    if isinstance(value,(tuple,list)):
        return tuple(x for row in value for x in flatten(row))
    return (value,)

def compare(actual,expected):
    exact=flatten(expected);values=actual.reshape(-1)
    if len(values)!=len(exact):raise ValueError("Reference shape")
    errors=tuple(abs(Q.from_float(float(x))-y) for x,y in zip(values,exact))
    limits=tuple(Q.from_float(ATOL)+Q.from_float(RTOL)*abs(y) for y in exact)
    return {"coordinates":len(exact),"maximum_error":max(errors,default=Q()),
        "maximum_allowed":max(limits,default=Q()),
        "passed":all(e<=limit for e,limit in zip(errors,limits))}

def qualify(retain,before_compute):
    if not callable(retain) or not callable(before_compute):raise TypeError("Explicit callbacks")
    counts={"attempted":0,"returned":0,"expected_rejections":0};rows=[];sequence=0
    def keep(label,value):
        nonlocal sequence
        sequence+=1;retain("readout_%06d_%s"%(sequence,label),value)
    def call(label,function,*args,reject=False,**kwargs):
        before_compute();keep(label+"_request",{"args":args,"kwargs":kwargs,"expect_rejection":reject})
        counts["attempted"]+=1
        try:value=function(*args,**kwargs)
        except BaseException as exc:
            keep(label+"_exception",{"type":type(exc).__name__,"message":str(exc)})
            if not reject or type(exc) not in (ValueError,TypeError):raise
            counts["expected_rejections"]+=1;return None
        counts["returned"]+=1
        keep(label+"_returned",value)
        if reject:raise AssertionError("Expected rejection returned: "+label)
        return value
    def finish(name,checks,details):
        row={"name":name,"checks":checks,"details":details,"passed":all(checks.values()),
             "actual_counts":dict(counts)}
        keep(name+"_report_before_assert",row)
        if not row["passed"]:raise AssertionError(name)
        rows.append(row)
    phi=((np.arange(3136,dtype="<f8").reshape(8,8,49)%9)-4)/8
    mix=np.array([0.,1/8,1/4,1/2,3/4,1.,-0.,7/8],dtype="<f8")
    state=call("common_state",old.state_words,*arrays(2))
    bar=((np.arange(32,dtype="<f8").reshape(2,16)%7)-3)/16
    zero=call("zero_owner",new.make_owner,phi,np.zeros(8,dtype="<f8"))
    old_out,old_tape=call("old_zero",old.forward,state)
    out,tape=call("new_zero",new.forward,zero,state)
    old_bar=call("old_zero_vjp",old.pullback,old_tape,bar)
    new_bar=call("new_zero_vjp",new.pullback,tape,bar)
    finish(CASE_NAMES[0],{
        "output_words":out.tobytes()==old_out.tobytes(),
        "state_vjp_words":all(new_bar["state"][k].tobytes()==old_bar[k].tobytes() for k in old_bar),
        "potential_gradient_zero":not np.any(new_bar["weights"]["potentials"]),
        "mix_gradient_retained":bool(np.any(new_bar["weights"]["mix"]!=0))},
        {"scope":"Common admitted domain; the mix endpoint has its one-sided derivative."})
    a=arrays(2)
    for i,sign in enumerate((-1,1)):
        for k,v in zip((2,7,12),(1,-2,1)):a[1][i,0,k]+=sign*v/256
    null_state=call("null_state",old.state_words,*a)
    null_phi=np.zeros((8,8,49),dtype="<f8");null_phi[0,0,(2,7,12)]=(1,-1,1)
    null_mix=np.zeros(8,dtype="<f8");null_mix[0]=1
    null_owner=call("null_owner",new.make_owner,null_phi,null_mix)
    old_null,_=call("old_null",old.forward,null_state)
    learned_null,_=call("learned_null",new.forward,null_owner,null_state)
    real_delta=sum((Q(v)*Q.from_float(float(old.ACTIVE_WEIGHTS[k]))
                    for k,v in zip((2,7,12),(1,-2,1))),Q())
    finish(CASE_NAMES[1],{"real_mass_null":sum((1,-2,1))==0,"real_moment_null":real_delta==0,
        "actual_old_rounding_allowance":float(np.max(np.abs(old_null[1]-old_null[0])))<=ATOL,
        "new_exact_dyadic_difference":Q.from_float(float(learned_null[1,8]))-
             Q.from_float(float(learned_null[0,8]))==Q(1,256)},
        {"epsilon":Q(1,256),"no_future_unobservability_claim":True})
    owner=call("mixed_owner",new.make_owner,phi,mix)
    output,mt=call("mixed_forward",new.forward,owner,state)
    mb=call("mixed_vjp",new.pullback,mt,bar)
    exact=call("fraction_reference",reference.evaluate,state.boundary,state.active,state.age,
        state.escape,phi,mix,bar,old.ACTIVE_WEIGHTS,old.AGE_WEIGHTS,old.LOW,old.SPAN)
    mass_bar=np.concatenate((mb["state"]["active"],mb["state"]["age"],
                            mb["state"]["escape"][:,:,None]),axis=2)
    comparisons={"output":compare(output,exact["output"]),"learned":compare(mt.learned,exact["learned"]),
        "boundary_bar":compare(mb["state"]["boundary"],exact["boundary_bar"]),
        "mass_bar":compare(mass_bar,exact["mass_bar"]),
        "potentials_bar":compare(mb["weights"]["potentials"],exact["potentials_bar"]),
        "mix_bar":compare(mb["weights"]["mix"],exact["mix_bar"])}
    finish(CASE_NAMES[2],{k:v["passed"] for k,v in comparisons.items()},comparisons)
    signed=arrays();signed[1][0,0,0]=-2.0**-48;signed[1][0,0,1]=-0.
    signed[3][0,0]+=2/64+2.0**-48;before=tuple(x.tobytes() for x in signed)
    signed_state=call("signed_state",old.state_words,*signed)
    so,st=call("signed_forward",new.forward,owner,signed_state)
    finish(CASE_NAMES[3],{"original_unchanged":before==tuple(x.tobytes() for x in signed),
        "negative_mass_preserved":bool(st.masses[0,0,0]==-2.0**-48),
        "negative_zero_preserved":bool(np.signbit(st.masses[0,0,1])),
        "actual_feature_bound":bool(np.all(np.abs(so)<=new.ACTUAL_FEATURE_LIMIT))},
        {"mass_l1_units":st.exact_cell_mass_l1_units,"no_clipping":True})
    bad_mix=mix.copy();bad_mix[0]=-2.0**-30
    call("reject_mix",new.make_owner,phi,bad_mix,reject=True)
    finish(CASE_NAMES[4],{"rejected":True},{"outside":"[0,1]"})
    bad_phi=phi.copy();bad_phi[0,0,0]=1+2.0**-30
    call("reject_phi",new.make_owner,bad_phi,mix,reject=True)
    finish(CASE_NAMES[5],{"rejected":True},{"outside":"[-1,1]"})
    excess=np.zeros((1,8,49),dtype="<f8");excess[:,:,0]=1+2.0**-27
    call("reject_l1",new._exact_mass_l1_units,excess,reject=True)
    finish(CASE_NAMES[6],{"rejected":True},{"scope":"Isolated L1 helper, not an admitted State."})
    changed=mt.output.copy();changed[0,9]+=2.0**-10
    forged=replace(mt,output=owned(changed))
    call("reject_tape",type(forged).validate,forged,reject=True)
    finish(CASE_NAMES[7],{"rejected":True},{"identity_recomputed":False})
    expected={"attempted":20,"returned":16,"expected_rejections":4}
    if counts!=expected or tuple(x["name"] for x in rows)!=CASE_NAMES:
        raise AssertionError("Fixed case/call membership")
    result={"schema":"natural400.learned-readout.pure-cases.v1","passed":True,
        "cases":tuple(rows),"counts":dict(counts),"records_before_final":sequence,
        "records_expected_on_normal_completion":sequence+1,"models":0,"physical_rollouts":0,
        "head_matmuls":0,"native_C0_calls":0,"target_reads":0,
        "scope":"Only the small local readout. Full-tree VJP/fee checks are separate."}
    keep("complete_result",result)
    return result
