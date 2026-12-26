"""Fixed CE restoration, then NDU ascent with the absolute external gate."""
import math
from projected_search import proposal
from settings import TRIAL_STEPS, ARMIJO

def search(vector, ascent, current_external, current_ndu, threshold, phase,
           evaluate, record):
    if phase not in ("restoration","ndu"):
        raise ValueError("An explicit optimization phase is required")
    if not all(math.isfinite(x) for x in (current_external,current_ndu,threshold)):
        raise ValueError("Finite current objectives and baseline threshold required")
    if (phase == "restoration" and current_external >= threshold
            or phase == "ndu" and current_external < threshold):
        raise ValueError("The current point is inconsistent with the phase")
    current = current_external if phase == "restoration" else current_ndu
    attempts = []
    for index,alpha in enumerate(TRIAL_STEPS):
        try:
            candidate,geometry = proposal(vector,ascent,alpha)
            armijo_threshold = current+ARMIJO*geometry["directional_gain"]
            if geometry["status"] != "zero_representable_projected_step" and (
                    not math.isfinite(armijo_threshold) or armijo_threshold == current):
                error = FloatingPointError("The nonzero Armijo increase is not representable")
                error.proposed_candidate = candidate.copy()
                raise error
        except Exception as error:
            record({"trial":index,"alpha":alpha,"phase":phase,
                    "status":"proposal_geometry_failure","error":repr(error)},
                   getattr(error,"proposed_candidate",None),None)
            raise
        event = {"trial":index,"alpha":alpha,"phase":phase,**geometry}
        if geometry["status"] == "zero_representable_projected_step":
            record(event,candidate,None)
            return {"status":geometry["status"],"vector":vector.copy(),
                    "assessment":None,"attempts":attempts+[event]}
        value = evaluate(candidate,index)
        external = value.metrics["external_root_ce"]
        ndu = value.metrics["root_recursive_utility"]
        if not math.isfinite(external) or not math.isfinite(ndu):
            record({**event,"status":"nonfinite_candidate_objective"},candidate,value)
            raise FloatingPointError("A paid candidate objective is nonfinite")
        objective = external if phase == "restoration" else ndu
        armijo = objective >= armijo_threshold
        admissible = True if phase == "restoration" else external >= threshold
        accepted = armijo and admissible
        event.update(external_root_ce=external,recursive_ndu=ndu,
            actual_phase_objective=objective,armijo_threshold=armijo_threshold,
            absolute_external_threshold=threshold,external_margin=external-threshold,
            armijo_passed=bool(armijo),absolute_external_gate=bool(external>=threshold),
            status="accepted" if accepted else "rejected")
        record(event,candidate,value)
        attempts.append(event)
        if accepted:
            return {"status":"accepted","vector":candidate.copy(),
                    "assessment":value,"attempts":attempts}
    return {"status":"search_exhausted","vector":vector.copy(),
            "assessment":None,"attempts":attempts}
