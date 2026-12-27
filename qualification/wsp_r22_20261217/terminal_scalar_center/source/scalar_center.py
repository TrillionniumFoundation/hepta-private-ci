"""One posthoc Chebyshev bias proposal; no search, model call or parameter write."""
from fractions import Fraction as F
import math

def propose(core, problem):
    base=problem["origin"][-1]
    call=[base-z for y,z in zip(problem["signs"],problem["theta0"],strict=True) if y==1]
    put=[base-z for y,z in zip(problem["signs"],problem["theta0"],strict=True) if y==-1]
    core.need(call and put,"the frozen target contains both PUT and CALL classes")
    lower=max(call);upper=min(put)
    unconstrained=(lower+upper)/2
    real_center=min(base+4,max(base-4,unconstrained))
    real_margin=min(real_center-lower,upper-real_center)
    result={"status":"EXACT_REAL_CENTER_INSUFFICIENT_MARGIN","candidate":None,
            "maximum_CALL_threshold":core.show(lower),"minimum_PUT_threshold":core.show(upper),
            "unconstrained_center":core.show(unconstrained),"radius_clipped_center":core.show(real_center),
            "maximum_real_minimum_signed_margin_in_radius":core.show(real_margin),
            "required_margin":core.show(core.MARGIN),"candidate_limit":1,
            "original_scalar_family":True,"posthoc_development":True,
            "all_physical_F64_infeasibility_claimed":False}
    if real_margin<core.MARGIN:return result
    word=float(real_center)
    if not math.isfinite(word):
        result["status"]="NONFINITE_SINGLE_RNE_SERIALIZATION";return result
    candidate=list(problem["source"]);candidate[-1]=word
    check=core.admission(problem,candidate,required=core.MARGIN,bias_only=True)
    result.update(status="ONE_F64_CENTER_PROPOSAL" if check["accepted"] else
                  "SINGLE_F64_CENTER_FAILED_EXACT_ADMISSION",
                  exact_admission=check,candidate_bias_word_le=core.fword(word).hex())
    if check["accepted"]:result["candidate"]=candidate
    return result
