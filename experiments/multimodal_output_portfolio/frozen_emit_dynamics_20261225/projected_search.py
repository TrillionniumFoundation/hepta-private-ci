"""Fixed full-batch ascent, with explicit physical-CE progress filter."""
import math
import numpy as np
from settings import BOX, TRIAL_STEPS, ARMIJO


def finite_dot(left,right):
    with np.errstate(over="ignore",under="ignore",invalid="ignore"):
        products = left*right
    if (not np.isfinite(products).all()
            or np.any((left!=0)&(right!=0)&(products==0))):
        raise FloatingPointError("A nonzero coordinate product is unrepresentable")
    value = math.fsum(float(x) for x in products)
    if not math.isfinite(value):
        raise FloatingPointError("The dot product is unrepresentable")
    return value


def proposal(vector,ascent,alpha):
    if (vector.shape != ascent.shape or vector.dtype != np.dtype("float64")
            or ascent.dtype != np.dtype("float64")
            or not np.isfinite(vector).all() or not np.isfinite(ascent).all()
            or np.any(np.abs(vector)>BOX) or alpha not in TRIAL_STEPS):
        raise ValueError("Finite original-box vectors and a predeclared step are required")
    with np.errstate(over="ignore",under="ignore",invalid="ignore"):
        shift = alpha*ascent
        raw = vector+shift
    if (not np.isfinite(shift).all() or not np.isfinite(raw).all()
            or np.any((ascent!=0)&(shift==0))):
        raise FloatingPointError("The proposed displacement is unrepresentable")
    candidate = np.clip(raw,-BOX,BOX)
    displacement = candidate-vector
    if not np.any(displacement!=0):
        return candidate,{"status":"zero_representable_projected_step","squared_step":0.,"directional_gain":0.}
    try:
        square, gain = finite_dot(displacement,displacement),finite_dot(ascent,displacement)
    except FloatingPointError as error:
        error.proposed_candidate=candidate.copy()
        raise
    if square<=0 or gain<=0:
        raise FloatingPointError("A nonzero projected ascent step lost positive geometry")
    return candidate,{"status":"nonzero_step","squared_step":square,"directional_gain":gain}


def search(vector,ascent,current_utility,current_external,evaluate,record):
    if not math.isfinite(current_utility) or not math.isfinite(current_external):
        raise ValueError("Finite current objective and physical CE required")
    attempts = []
    for index,alpha in enumerate(TRIAL_STEPS):
        try:
            candidate,geometry = proposal(vector,ascent,alpha)
        except Exception as error:
            record({"trial":index,"alpha":alpha,"status":"proposal_geometry_failure","error":repr(error)},
                   getattr(error,"proposed_candidate",None),None)
            raise
        event = {"trial":index,"alpha":alpha,**geometry}
        if geometry["status"]=="zero_representable_projected_step":
            record(event,candidate,None)
            return {"status":geometry["status"],"vector":vector.copy(),"assessment":None,
                    "attempts":attempts+[event]}
        assessment = evaluate(candidate,index)
        utility = assessment.metrics["root_recursive_utility"]
        external = assessment.metrics["external_root_ce"]
        threshold = current_utility+ARMIJO*geometry["directional_gain"]
        armijo = utility>=threshold
        physical = external>=current_external
        accepted = armijo and physical
        event.update(utility=utility,external_root_ce=external,armijo_threshold=threshold,
            armijo_passed=bool(armijo),physical_ce_nondecrease=bool(physical),
            status="accepted" if accepted else "rejected",
            floating_threshold_changed=bool(threshold!=current_utility))
        record(event,candidate,assessment)
        attempts.append(event)
        if accepted:
            return {"status":"accepted","vector":candidate.copy(),"assessment":assessment,"attempts":attempts}
    return {"status":"search_exhausted","vector":vector.copy(),"assessment":None,"attempts":attempts}
