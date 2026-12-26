"""Retain original failed/unknown phases; never rewrite them as numerical rejection."""
from bindings import require, pinned, decode, unit

def close_failed_phase(*, chain, arm, seed, generation, cost_projection,
                       candidate_head=None, parent_load=None, parent_evaluation=None,
                       candidate_evaluation=None):
    phase = cost_projection["cost_record"]
    original = decode(pinned(cost_projection["original_input_pin"], 1048576))
    require(phase["unit"] == unit(arm, seed) and phase["learning_generation"] == generation
            and phase["phase_id"] == original["invocation_id"]
            and phase["status"] in {"FAILED", "CANCELLED", "UNKNOWN"},
            "actual retained failed phase, not a candidate choice")
    unknown = (phase["status"] == "UNKNOWN"
               or phase["counts"]["reader_calls"]["exact"] is None
               or phase["counts"]["native_calls"]["exact"] is None)
    parent = chain.state(arm, seed)["heads"][-1].to_json()
    if parent_evaluation is not None:
        require(parent_evaluation["head"] == parent, "original completed parent evidence only")
    if candidate_evaluation is not None:
        require(candidate_head is not None and candidate_evaluation["head"] == candidate_head,
                "original completed candidate evidence only")
    if parent_load is not None:
        require(parent_load["head"] == parent, "actual gen2 parent reload only")
    record = {
        "outcome": "FAILED_NO_CANDIDATE" if candidate_head is None else "NO_ADOPTION",
        "parent": parent, "candidate": candidate_head,
        "parent_load": None if parent_load is None else parent_load["chain_parent_load"],
        "parent_evaluation": None if parent_evaluation is None else parent_evaluation["evidence"],
        "candidate_evaluation": None if candidate_evaluation is None else candidate_evaluation["evidence"],
        "next_use": None, "failure_receipt_sha256": phase["receipt_sha256"],
        "failure_invocation_id": phase["phase_id"],
        "failure_completion": "UNRESOLVED" if unknown else "CONFIRMED_FAILURE",
    }
    event = chain.close_generation(arm, seed, generation, record)
    return {"record": record, "event": event, "original_cost_projection": cost_projection,
            "numeric_reject_inferred": False}

def close_not_started(*, chain, arm, seed, generation, original_denial_pin):
    denial = decode(pinned(original_denial_pin, 65536))
    state = chain.state(arm, seed)
    require(denial["schema"] == "hepta.learn.har.a4-not-started.v1"
            and denial["unit"] == unit(arm, seed) and denial["learning_generation"] == generation
            and denial["admitted_invocation_id"] is None
            and denial["reader_calls"] == denial["native_calls"] == 0
            and denial["reason"] in {"prior_unknown", "original_budget_exhausted", "retained_prior_failure"},
            "coordinator's original pre-admission refusal")
    require((denial["reason"] == "prior_unknown") == state["blocked"],
            "unknown remains blocked; no replacement")
    record = {
        "outcome": "NOT_RUN_BLOCKED" if state["blocked"] else "FAILED_NO_CANDIDATE",
        "parent": state["heads"][-1].to_json(), "candidate": None, "parent_load": None,
        "parent_evaluation": None, "candidate_evaluation": None, "next_use": None,
        "failure_receipt_sha256": original_denial_pin["sha256"],
        "failure_invocation_id": None, "failure_completion": "NOT_STARTED",
    }
    return {"record": record, "event": chain.close_generation(arm, seed, generation, record),
            "original_denial": original_denial_pin, "numeric_reject_inferred": False}

def close_original_failure(*,chain,arm,seed,generation,projection,parent_load=None,
                           parent_evaluation=None,candidate_evaluation=None,candidate_head=None):
    """Actual original failed host/native/A2 phase; never infer numeric rejection."""
    phase=projection["cost_record"]
    require(phase["unit"]==unit(arm,seed) and phase["learning_generation"]==generation
            and phase["status"] in {"FAILED","CANCELLED","UNKNOWN"},"original failed unit/generation")
    retained=projection.get("projection_failure",projection.get("original_phase_pin",
                            projection.get("original_outer_pin")))
    require(retained is not None,"original failure evidence is mandatory")
    pinned(retained)
    unknown=phase["status"]=="UNKNOWN" or any(
        phase["counts"][key]["exact"] is None for key in ("reader_calls","native_calls"))
    parent=chain.state(arm,seed)["heads"][-1].to_json()
    require(parent_evaluation is None or parent_evaluation["head"]==parent,"actual complete parent")
    require(candidate_evaluation is None or candidate_evaluation["head"]==candidate_head,
            "actual complete candidate")
    record={"outcome":"FAILED_NO_CANDIDATE" if candidate_head is None else "NO_ADOPTION",
            "parent":parent,"candidate":candidate_head,
            "parent_load":None if parent_load is None else parent_load["chain_parent_load"],
            "parent_evaluation":None if parent_evaluation is None else parent_evaluation["evidence"],
            "candidate_evaluation":None if candidate_evaluation is None else candidate_evaluation["evidence"],
            "next_use":None,"failure_receipt_sha256":phase["receipt_sha256"],
            "failure_invocation_id":phase["phase_id"],
            "failure_completion":"UNRESOLVED" if unknown else "CONFIRMED_FAILURE"}
    return {"record":record,"event":chain.close_generation(arm,seed,generation,record),
            "original_cost_projection":projection,"numeric_reject_inferred":False}
