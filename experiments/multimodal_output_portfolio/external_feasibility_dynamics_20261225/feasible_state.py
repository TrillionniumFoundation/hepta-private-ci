"""Validate the complete two-phase history in addition to original cache guards."""
import math
from continuation_state import check_history,save_checkpoint,restore_checkpoint
from feasible_config import PROFILE,MARGIN,RESTORATION_ITERATIONS,NDU_ITERATIONS
from feasible_assessment import FeasibleEvaluator

def check_method_state(state,anchor,evaluator):
    check_history(state,anchor)
    if (state["method_profile"] != PROFILE or state["margin"] != MARGIN
            or state["restoration_limit"] != RESTORATION_ITERATIONS
            or state["ndu_limit"] != NDU_ITERATIONS
            or state["maximum_iterations"] != RESTORATION_ITERATIONS+NDU_ITERATIONS):
        raise ValueError("The two-phase scientific contract changed")
    baseline = evaluator.emit.metrics["external_root_ce"]
    if (not math.isfinite(baseline) or state["baseline_ce"] != baseline
            or not math.isfinite(state["threshold"]) or state["threshold"] != baseline+MARGIN):
        raise ValueError("Fixed baseline or absolute threshold changed")
    history = state["history"]
    phases = [row["learning_phase"] for row in history]
    if any(x not in ("restoration","ndu") for x in phases):
        raise ValueError("Unknown completed learning phase")
    r = phases.count("restoration");n = phases.count("ndu")
    if (phases != ["restoration"]*r+["ndu"]*n
            or type(state["restoration_iterations"]) is not int or type(state["ndu_iterations"]) is not int
            or state["restoration_iterations"] != r or state["ndu_iterations"] != n
            or r>RESTORATION_ITERATIONS or n>NDU_ITERATIONS):
        raise ValueError("A phase was reset, reordered or continued beyond its bound")
    threshold = state["threshold"]
    for row in history:
        if row["learning_phase"] == "restoration":
            if row["current_external_root_ce"] >= threshold:
                raise ValueError("Restoration continued from an already feasible point")
            if row["status"] == "accepted" and row["after_external_root_ce"] < row["current_external_root_ce"]:
                raise ValueError("An accepted restoration point decreased external CE")
        else:
            if row["current_external_root_ce"] < threshold or (
                    row["status"] == "accepted" and row["after_external_root_ce"] < threshold):
                raise ValueError("An NDU step violated the absolute external gate")
    entry = state["feasibility_entry"]
    if entry is None:
        if n or state["learning_phase"] == "ndu":
            raise ValueError("NDU optimization has no admitted feasible entry")
    else:
        k = entry["global_iteration"]
        if type(k) is not int or k<0 or k>len(history) or r!=k:
            raise ValueError("The feasible-entry iteration is outside the restoration prefix")
        expected = anchor.parameter_id if k==0 else history[k-1].get("after_parameters_sha256")
        expected_id = state["base_metrics"]["assessment_id"] if k==0 else history[k-1].get("after_assessment_id")
        if (entry["external_ce"]<threshold or entry["parameters_sha256"]!=expected
                or entry["assessment_id"]!=expected_id
                or (k==0 and entry["external_ce"]!=state["base_metrics"]["external_root_ce"])):
            raise ValueError("The first feasible entry was spliced")
        if k and (history[k-1]["learning_phase"]!="restoration"
                  or history[k-1]["status"]!="accepted"
                  or history[k-1]["after_external_root_ce"]!=entry["external_ce"]):
            raise ValueError("The feasible entry is not an accepted restoration point")
        if any(row["status"]=="accepted" and row["after_external_root_ce"]>=threshold
               for row in history[:max(k-1,0)]):
            raise ValueError("An earlier feasible entry was skipped")
    if state["optimizer_status"] == "pending":
        expected_phase = "restoration" if entry is None else "ndu"
        if state["learning_phase"] != expected_phase:
            raise ValueError("The carried feasible-entry state disagrees with the active phase")
        if state["termination_reason"] is not None or (entry is None and r>=RESTORATION_ITERATIONS) or n>=NDU_ITERATIONS:
            raise ValueError("A completed phase budget cannot remain pending")
    elif state["learning_phase"] != "finished":
        raise ValueError("A terminal optimizer still claims an active phase")
    elif state["optimizer_status"] == "completed":
        if entry is None:
            valid = r==RESTORATION_ITERATIONS and n==0 and state["termination_reason"]=="restoration_budget_exhausted_without_feasibility"
        else:
            valid = n==NDU_ITERATIONS and state["termination_reason"]=="ndu_budget_completed"
        if not valid:raise ValueError("Completed does not identify a fully consumed declared phase budget")
    elif not history or state["termination_reason"]!=history[-1]["learning_phase"]+"_"+state["optimizer_status"]:
        raise ValueError("A stopped search lost its actual phase and reason")

def save(root,state,evaluator,anchor):
    check_method_state(state,anchor,evaluator)
    return save_checkpoint(root,state,evaluator,anchor)

def restore(root,binding,anchor,reference):
    state,evaluator=restore_checkpoint(root,binding,anchor,reference,evaluator_class=FeasibleEvaluator)
    check_method_state(state,anchor,evaluator)
    return state,evaluator
