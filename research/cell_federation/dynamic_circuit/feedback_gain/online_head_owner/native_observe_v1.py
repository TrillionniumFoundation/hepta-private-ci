"""Interpret only fully verified original outcomes; no private capability issued."""
from research.cell_federation.memory_router_adapter.verify_binding import equal, output
from research.cell_federation.memory_router_adapter.records import require
from .native_readback_v1 import fields
from .native_verify_v1 import gain_wrapper, verify_calls, verify_origin
from .records_v1 import MAX_EDIT_NUMERATOR, Q


def observe(rb, operation, models, endpoints, anchor, frontier, execution):
    cost = verify_calls(rb, endpoints, operation, anchor)
    value, origins, gains = rb.result["outcome"], [], []
    status = value["status"]
    if status == "fatal":
        fields(value, ("status", "reason", "owner_adoption_authorized"), "editable_fatal_fields")
        require(type(value["reason"]) is str, "editable_actual_fatal_reason")
        return dict(kind="fatal", reason=value["reason"], cost=cost, origins=(), gains=())
    if operation != "compare":
        fields(value, ("status", "model_identity", "origin", "drive_q24",
            "raw_predict_call_id", "gain", "owner_adoption_authorized"), "editable_single_fields")
        require(value["model_identity"] == models["initial"].identity, "editable_single_full_model")
        origin = verify_origin(rb, value["origin"], "initial", endpoints["initial"], execution, 2)
        equal(value["drive_q24"], origin.drive, "editable_returned_single_drive")
        equal(value["raw_predict_call_id"], 2, "editable_returned_single_call")
        if operation == "anchor":
            gains.append(("initial", gain_wrapper(rb, value["gain"], 3)))
        else:
            require(value["gain"] is None, "editable_readout_does_not_rederive_gain")
        return dict(kind=operation, origins=(("initial", origin),), gains=tuple(gains), cost=cost)
    names = ("status", "reason", "source_model_identity", "candidate_model_identity",
        "expected_frontier", "anchor_q24", "active_gain", "candidate_gain",
        "owned_head_bound", "numerator", "witness_origins", "witness_cell",
        "owner_adoption_authorized")
    fields(value, (*names, "phase") if status == "candidate_refused" else names,
           "editable_comparison_fields")
    require(value["source_model_identity"] == models["active"].identity
            and value["candidate_model_identity"] == models["candidate"].identity
            and value["expected_frontier"] == frontier, "editable_full_comparison_frontier")
    equal(value["anchor_q24"], anchor, "editable_complete_anchor_words")
    active_gain = gain_wrapper(rb, value["active_gain"], 2)
    if status == "candidate_refused":
        failed = rb.calls[-1]
        phase = "candidate_gain" if len(rb.calls) == 6 else "head_bound"
        api = "FeedbackGain" if phase == "candidate_gain" else "HeadEditBound"
        require(value["phase"] == phase and value["reason"] ==
                "public_api:"+api+":"+failed["response"]["returned"]["error"],
                "editable_actual_candidate_numerical_refusal")
        if phase == "candidate_gain":
            require(value["candidate_gain"] is None, "editable_failed_gain_has_no_report")
        else:
            gain_wrapper(rb, value["candidate_gain"], 5)
        require(value["owned_head_bound"] is None and value["numerator"] is None
                and value["witness_origins"] == [] and value["witness_cell"] is None,
                "editable_candidate_refusal_has_no_witness_or_bound")
        return dict(kind="candidate_refused", reason=value["reason"],
                    origins=(), gains=(), cost=cost)
    gains = (("active", active_gain), ("candidate", gain_wrapper(rb, value["candidate_gain"], 5)))
    bound = value["owned_head_bound"]
    fields(bound, ("call_id", "returned", "selected_real_indices",
        "selected_raw_max_q24", "selected_projection_limit_q24"), "editable_owned_bound_fields")
    equal(bound["call_id"], 6, "editable_actual_bound_call")
    returned = output(rb, 6, "head_edit_bound")
    equal(bound["returned"], returned, "editable_owned_actual_head_bound")
    raw = tuple(returned["raw_logit_delta_bound_q24"][:4])
    maximum, clipped = max(raw), max(min(2*Q, word) for word in raw)
    equal(bound["selected_real_indices"], [0, 1, 2, 3], "editable_real_bound_heads")
    equal(bound["selected_raw_max_q24"], maximum, "editable_actual_selected_bound")
    equal(bound["selected_projection_limit_q24"], clipped, "editable_actual_clipped_bound")
    equal(value["numerator"], 3*clipped, "editable_actual_uniform_drift_numerator")
    if clipped == 0 or 3*clipped > MAX_EDIT_NUMERATOR:
        expected_status = "alias" if clipped == 0 else "refused"
        expected_reason = "proved_zero_selected_head_bound" if clipped == 0 else "uniform_active_bound_over_budget"
        require(status == expected_status and value["reason"] == expected_reason
                and value["witness_origins"] == [] and value["witness_cell"] is None,
                "editable_early_alias_or_budget_refusal")
    else:
        require(type(value["witness_origins"]) is list and len(value["witness_origins"]) == 2,
                "editable_required_two_actual_witnesses")
        for offset, role in enumerate(("active", "candidate")):
            origins.append((role, verify_origin(rb, value["witness_origins"][offset],
                role, endpoints[role], execution, 7+offset)))
        require(all(abs(origins[0][1].drive[i]-origins[1][1].drive[i]) <= min(2*Q, raw[i])
                    for i in range(4)), "editable_actual_corner_within_uniform_bound")
        # The private factory and owner check the same-corner local contrast.
        require(status in ("ready", "refused"), "editable_witness_result_status")
    return dict(kind="decision", status=status, reason=value["reason"], origins=tuple(origins),
        gains=gains, raw_bounds=raw, numerator=3*clipped, witness_cell=value["witness_cell"], cost=cost)
