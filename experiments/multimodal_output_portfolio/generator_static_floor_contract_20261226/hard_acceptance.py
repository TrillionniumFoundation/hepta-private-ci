"""Source-only hard-output scalar decision contract; no model or metric evaluation.

Report provenance must be independently admitted by the caller. Public mappings
are not unforgeable owners. This module does not turn ordinary F64 values into
real enclosures, authenticate payloads, or prove global head feasibility.
"""
from fractions import Fraction as Q


def interval(value):
    if (type(value) is not tuple or len(value) != 2
            or any(type(x) is not Q for x in value) or value[0] > value[1]):
        raise ValueError("Two ordered exact scalar endpoints")
    return value


def report(value):
    if type(value) is not dict or value.get("scope") != "actual_hard":
        raise ValueError("Actual unperturbed hard-payload report required")
    if value.get("arithmetic") not in ("declared_real_enclosures", "reported_binary64_values"):
        raise ValueError("Explicit arithmetic meaning")
    for key in ("comparison_contract", "deployment_contract", "generator_identity", "payload_manifest"):
        if type(value.get(key)) is not str or not value[key]:
            raise ValueError("Explicit externally verified report binding: " + key)
    if value.get("role") not in ("dynamic", "static", "copy"):
        raise ValueError("Explicit charged deployment role")
    for key in ("ce", "ndu"):
        lo, hi = interval(value[key])
        if value["arithmetic"] == "reported_binary64_values" and lo != hi:
            raise ValueError("Reported-point mode contains returned F64 words only")
    return value


def compatible(left, right, same_deployment=False):
    report(left)
    report(right)
    if (left["comparison_contract"] != right["comparison_contract"]
            or left["arithmetic"] != right["arithmetic"]
            or (same_deployment and left["deployment_contract"] != right["deployment_contract"])):
        raise ValueError("Do not mix cohort/law/tariff/arithmetic or deployment contracts")


def margin(value):
    if type(value) is not Q or value < 0:
        raise ValueError("Nonnegative predeclared exact margin")
    return value


def decide(incumbent, candidate, historical_baseline, *, phase, feasibility_margin, ce_margin,
           ndu_margin, ce_monotone_stage2):
    """Caller retains complete input reports before this pure decision."""
    compatible(incumbent, candidate, same_deployment=True)
    compatible(candidate, historical_baseline)
    margin(feasibility_margin)
    margin(ce_margin)
    margin(ndu_margin)
    if type(ce_monotone_stage2) is not bool or phase not in ("restore", "feasible"):
        raise ValueError("Explicit frozen phase and CE monotonicity rule")
    threshold = historical_baseline["ce"][1] + feasibility_margin
    old_feasible = incumbent["ce"][0] >= threshold
    if (phase == "restore") == old_feasible:
        raise ValueError("Phase contradicts retained incumbent feasibility")
    new_feasible = candidate["ce"][0] >= threshold
    tests = {"candidate_historical_ce_feasible": new_feasible}
    if phase == "restore":
        tests["ce_improves"] = (candidate["ce"][0] > incumbent["ce"][1]
                               and candidate["ce"][0] >= incumbent["ce"][1] + ce_margin)
        accepted = tests["ce_improves"]
    else:
        tests["ndu_improves"] = (candidate["ndu"][0] > incumbent["ndu"][1]
                                and candidate["ndu"][0] >= incumbent["ndu"][1] + ndu_margin)
        tests["stage2_ce_monotone"] = (not ce_monotone_stage2
                                      or candidate["ce"][0] >= incumbent["ce"][1])
        accepted = new_feasible and tests["ndu_improves"] and tests["stage2_ce_monotone"]
    return {"accepted": accepted, "phase_before": phase,
            "phase_after": ("feasible" if new_feasible else "restore") if accepted else phase,
            "tests": tests, "arithmetic": candidate["arithmetic"],
            "guarantee": ("conditional_on_valid_real_enclosures"
                          if candidate["arithmetic"] == "declared_real_enclosures"
                          else "reported_F64_decision_only_not_underlying_real_proof"),
            "historical_baseline_unchanged": True,
            "hard_payload_provenance_checked_here": False,
            "same_generator_query_advantage_not_implied": True}


def compare_same_generator(candidate, static_report, *, ce_margin, ndu_margin):
    """Separate comparison; does not replace decide's fixed historical baseline."""
    compatible(candidate, static_report)
    margin(ce_margin)
    margin(ndu_margin)
    if (candidate["role"] != "dynamic" or static_report["role"] != "static"
            or candidate["generator_identity"] != static_report["generator_identity"]):
        raise ValueError("Static report must use this candidate's generator")
    return {"ce_noninferior_with_margin":
                candidate["ce"][0] >= static_report["ce"][1] + ce_margin,
            "ndu_noninferior_with_margin":
                candidate["ndu"][0] >= static_report["ndu"][1] + ndu_margin,
            "arithmetic": candidate["arithmetic"], "historical_baseline_replaced": False,
            "matched_static_training_control_proved": False}
