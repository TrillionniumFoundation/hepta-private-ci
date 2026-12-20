"""Fresh initial, durable decision, optional refinement; no model imports."""
import hashlib

from mask_fsa import require
from online_contract import INFERENCE_SHA, UNCERTAINTY_SHA, canonical_bytes, choose, order


def run_policy(packet, policy, position, gate, gate_sha, generate, commit_decision, commit_policy, clock):
    """Callbacks retain actual outputs and a bound decision before returning."""
    index = packet["packet_index"]
    require(type(position) is int and 0 <= position < 3 and order(index)[position] == policy, "scheduled policy")
    slot = 3*(index-64)+position
    policy_started = clock()
    initial, initial_index = generate(packet, policy, position, slot, "initial", None, None)
    require(initial_index["slot"] == slot and initial_index["policy"] == policy
            and initial_index["action"] == "initial" and initial_index["record_ordinal"] == 2*slot,
            "retained fresh initial identity")
    control_started = clock()
    choice = choose(policy, packet, slot, initial, gate)
    control_seconds = clock()-control_started
    decision = {"schema": "hepta.ndu.constrained-online-decision.v1", "slot": slot,
        "packet_index": index, "policy": policy, "order_position": position,
        "chosen_before_refine_dispatch": True, "initial_record_ordinal": 2*slot,
        "initial_record_decoded_sha256": initial_index["record_artifact"]["decoded_sha256"],
        "initial_raw_text_sha256": initial["raw_text_sha256"],
        "initial_output_token_count": initial["output_token_count"],
        "online_gate_sha256": gate_sha, "inference_source_sha256": INFERENCE_SHA,
        "uncertainty_source_sha256": UNCERTAINTY_SHA, "control_compute_wall_seconds": control_seconds, **choice}
    ticket = commit_decision(decision)
    require(ticket["slot"] == slot and ticket["policy"] == policy and ticket["packet_index"] == index
            and ticket["decision_sha256"] == hashlib.sha256(canonical_bytes(decision)).hexdigest(),
            "durable decision ticket is not bound to this choice")
    selected, selected_index, rows = initial, initial_index, [initial]
    if choice["action"] == "refine":
        require(choice["refinement_admissible"] and choice["reserved_output_tokens"] == 64,
                "refinement is not budget-admissible")
        selected, selected_index = generate(packet, policy, position, slot, "refine", initial["raw_text"], ticket)
        require(selected_index["record_ordinal"] == 2*slot+1 and selected["slot"] == slot
                and selected["policy"] == policy and selected["action"] == "refine", "retained refinement identity")
        rows.append(selected)
    total_tokens = sum(row["output_token_count"] for row in rows)
    require(total_tokens <= gate["token_budget"], "actual policy token budget exceeded")
    policy_run = {"schema": "hepta.ndu.constrained-online-policy-run.v1", "slot": slot,
        "packet_index": index, "policy": policy, "order_position": position,
        "selected_action": choice["action"], "selected_variant": "raw",
        "selected_record_ordinal": selected["record_ordinal"],
        "selected_record_decoded_sha256": selected_index["record_artifact"]["decoded_sha256"],
        "selected_output_sha256": selected["raw_text_sha256"], "decision_ticket": ticket,
        "actual_model_calls": len(rows), "output_tokens": total_tokens,
        "input_tokens": sum(row["input_token_count"] for row in rows),
        "generation_call_wall_seconds": sum(row["generation_call_wall_seconds"] for row in rows),
        "cuda_event_span_milliseconds": sum(row["cuda_event_span_milliseconds"] for row in rows),
        "score_reduction_wall_seconds": sum(row["score_reduction_wall_seconds"] for row in rows),
        "whole_output_validation_wall_seconds": sum(row["whole_output_validation_wall_seconds"] for row in rows),
        "control_compute_wall_seconds": control_seconds,
        "policy_elapsed_before_receipt_write_seconds": clock()-policy_started}
    commit_policy(policy_run)
    return policy_run
