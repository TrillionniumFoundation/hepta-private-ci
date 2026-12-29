"""Saved-law recursive evaluator. Original cubic and CE arithmetic are retained.

No coefficients are regenerated from state. The two profiles use either the
stored coefficient triple or the one preregistered dyadic reference triple.
"""
from fractions import Fraction
import hashlib
import json
import math
import sys
import numpy as np
import ndu_weighted_driver as driver
from ref_contract import (ETA,REF,BOUNDS,PATHS,INTERNAL,EMIT_FEE,ATOL,
    NATIVE_FLOATS,array,word,finite,compare,words,exact_difference)

def ce(log_mass,values):
    """Exact arithmetic order of the frozen objective._ce, not a policy mean."""
    if (log_mass.shape!=values.shape or log_mass.ndim!=2
        or np.isnan(log_mass).any() or np.isposinf(log_mass).any()
        or not np.isfinite(values).all()):
        raise ValueError("Finite values and valid supported log masses")
    if not np.isfinite(log_mass).any(axis=1).all():
        raise ValueError("At least one supported action/context")
    terms=log_mass-ETA*values
    maximum=terms.max(axis=1,keepdims=True)
    shifted=np.exp(terms-maximum)
    denominator=shifted.sum(axis=1,keepdims=True)
    posterior=shifted/denominator
    value=-(maximum[:,0]+np.log(denominator[:,0]))/ETA
    if not np.isfinite(value).all() or not np.isfinite(posterior).all():
        raise FloatingPointError("Unrepresentable CE")
    if np.any(np.isfinite(log_mass)&(posterior<=0)):
        raise FloatingPointError("Positive CE support underflowed")
    return array(value,value.shape),array(posterior,posterior.shape)

def context(values):
    n=len(values)
    root,posterior=ce(np.full((1,n),-np.log(n),dtype="<f8"),values[None,:])
    return float(root[0]),array(posterior[0],(n,))

def moment_ce(log_mass,matrix):
    conditional,tilt=ce(log_mass,-np.log(matrix)/ETA)
    # This separately returned vector-exp is diagnostic, never normalized.
    return {"pre_extra_context":conditional,"path_tilt":tilt,
            "saved_log_weight_mass":array(np.exp(log_mass),log_mass.shape)}

def coefficient_gate(row):
    """Exact real-word sufficient gate; its result is not an IEEE certificate."""
    q,p=map(Fraction,row["raw_weights"])
    xm,xp=map(Fraction,row["increments"])
    if q<=0 or p<=0 or xm==xp:raise ValueError("Positive two-point full-rank law")
    d=xp-xm;total=q+p;width=Fraction(27,20)
    # The exact rational comparison box contains the admitted F64 [-.35,1].
    normalized=(q/total,p/total)
    records={}
    for label,c in (("original",row["coefficients"]),("reference",REF)):
        rho,kappa,amplitude=map(Fraction,c)
        loss=2*amplitude*width/(d*d)
        margin=min(normalized)-loss
        records[label]={"rho":rho,"cubic":kappa,"amplitude":amplitude,
            "child_numerator_loss_upper":loss,"minimum_child_numerator_lower":margin,
            "strict_monotonicity_proved_on_entire_box":margin>0,
            "implicit_derivative_lower":1+rho}
    return {"normalized_real_weights":normalized,"original_raw_weight_sum":total,
        "increment_difference":d,"continuation_width":width,
        "certificate_bounds":(Fraction(-7,20),Fraction(1)),
        "admitted_F64_bounds":BOUNDS,
        "common_amplitude_upper":Fraction(1,4),
        "common_coefficient_box_margin":min(normalized)-2*Fraction(1,4)*width/(d*d),
        "common_coefficient_box_strict":min(normalized)*d*d>2*Fraction(1,4)*width,
        "profiles":records,"coefficient_difference":tuple(Fraction(REF[i])-Fraction(
            row["coefficients"][i]) for i in range(3)),
        "real_word_law_only":True,"covariance_forced_to_one":False,
        "false_means":"sufficient monotonicity not proved; not infeasibility"}

def scalar(request,client):
    q,p=request["raw_weights"];xm,xp=request["increments"]
    ym,yp=request["children"];rho,kappa,amplitude=request["coefficients"]
    if (not all(type(x) is float and math.isfinite(x) for x in
            (q,p,xm,xp,ym,yp,rho,kappa,amplitude,request["current_fee"]))
        or q<=0 or p<=0 or xm==xp
        or not all(BOUNDS[0]<=x<=BOUNDS[1] for x in (ym,yp))):
        raise ValueError("Admitted finite positive-law children in common box")
    conditioning=hashlib.sha256(json.dumps(request["binding"],sort_keys=True,
        separators=(",",":"),allow_nan=False).encode("ascii")).hexdigest()
    native=client.linearize(conditioning,q,p,xm,xp,ym,yp)
    client.before_compute()
    mean,z=native["mean_utility"],native["z"]
    t=math.tanh(z)
    rhs=mean-amplitude*t*t
    value,residual=driver._solve_cubic(rhs,rho,kappa)
    denominator=1+rho+3*kappa*value*value
    # The original net current fee is subtracted OUTSIDE the cubic exactly once.
    return {"native":native,"coefficients":request["coefficients"],
        "current_fee":request["current_fee"],"rhs":rhs,"tanh_z":t,
        "mean":mean,"z":z,"value":value,"residual":residual,"denominator":denominator,
        "net_value":value-request["current_fee"],"children":request["children"],
        "binding":request["binding"],"conditioning_digest":conditioning}

def scalar_check(result):
    values=tuple(result[k] for k in ("mean","z","rhs","value","residual","denominator","net_value"))
    return (all(math.isfinite(x) for x in values) and result["denominator"]>0
        and abs(result["residual"])<=32*sys.float_info.epsilon*(1+abs(result["rhs"]))
        and result["native"]["covariance"]>0
        and result["native"]["increment_eigenvalue_lower_estimate"]>0)

def replay(table,profile,client,meter):
    if profile not in ("original","reference"):raise ValueError("Only two fixed profiles")
    values,actions,posteriors,steps={},{},{},{}
    for path in reversed(PATHS):
        node=table["nodes"][path]
        action_values=np.zeros((2,3),dtype="<f8")
        action_values[:,0]=node["gross"]-EMIT_FEE
        for action in ((1,2) if path in INTERNAL else ()):
            minus,plus=path+((action,-1),),path+((action,1),)
            result_rows=[]
            for i,old in enumerate(node["steps"][action]):
                coefficient=old["coefficients"] if profile=="original" else REF
                children=(float(values[minus][i]),float(values[plus][i]))
                bound={"schema":"ndu.retained-reference.scalar.v1",
                    "source_capture":table["evidence"]["capture"],
                    "source_graph":table["evidence"]["graph"],
                    "tree":table["identities"]["tree"],"node":node["node_identity"],
                    "path":path,"action":action,"row":i,"profile":profile,
                    "original_conditioning":old["original_conditioning_digest"],
                    "raw_weight_words":tuple(word(x) for x in old["raw_weights"]),
                    "increment_words":tuple(word(x) for x in old["increments"]),
                    "child_words":tuple(word(x) for x in children),
                    "coefficient_words":tuple(word(float(x)) for x in coefficient),
                    "fee_word":word(old["current_fee"]),"duration_micros":1000000,
                    "native_binding":client.public_binding()}
                request={"raw_weights":old["raw_weights"],"increments":old["increments"],
                    "children":children,"coefficients":tuple(map(float,coefficient)),
                    "current_fee":old["current_fee"],"binding":bound}
                returned=meter.call("scalar_c0",lambda r:scalar(r,client),request)
                if not scalar_check(returned):
                    raise FloatingPointError("Returned cubic/native numerical gate")
                result_rows.append(returned)
                action_values[i,action]=returned["net_value"]
            steps[path,action]=tuple(result_rows)
        value,tilt=meter.call("action_ce",ce,node["log_policy"],action_values)
        values[path],actions[path],posteriors[path]=value,array(action_values,(2,3)),tilt
    net=array(values[()]-table["row_fixed_fees"],(2,))
    root,tilt=meter.call("context_ce",context,net)
    return {"profile":profile,"identities":table["identities"],"values":values,
        "action_values":actions,"action_posteriors":posteriors,"steps":steps,
        "row_fixed_fees":table["row_fixed_fees"],"context_values":net,
        "context_posterior":tilt,"recursive_ndu":root,
        "same_stored_pi_and_law":True,"new_reference_calibration_claimed":False}
