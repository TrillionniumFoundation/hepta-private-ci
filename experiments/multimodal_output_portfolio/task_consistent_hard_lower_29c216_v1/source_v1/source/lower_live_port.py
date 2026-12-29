"""Thin calls into the ALREADY implemented MM4 forward/reverse/proposal.

This is not a process launcher or a second trainer. A future bounded wrapper
must admit the old source/normal/archive/input closure, independently generate
both arms, retain every return, and perform NEW hard before/after evaluation.
"""
import hashlib

BASE_ID = "f7b9ffd39ea958fa0addad90127884c603a9997ada709ba9e435130cb544ff66"
OWNER_ID = "815be7fe13d21077ffd1658176b7971f900292243057bd15c4555a1a2bc8ca39"
CONTROL_ID = "c4f04109f86426398c5d97973a012570ff0ac81c17d8c0b90350f794825ce625"
KERNEL_ID = "6758321b9a15ac2ecfaf9e1c0bb8227bced3e3d62ca103a204b45e7434810666"
ACTIVE_DIRECT = ("T_weight", "T_bias", "I_weight", "I_bias", "A_weight", "A_bias", "V_weight", "V_bias")
FROZEN_DIRECT = ("modal_drive", "critic_weight", "critic_bias")


def emit(retain, label, value):
    receipt = retain(label, value)
    if type(receipt) is not dict or receipt.get("durable") is not True:
        raise ValueError("Actual durable complete return required")
    return receipt


def start_words(base, owner, control, *, kernel_identity):
    import modal_proposals as proposals
    base.validate(); owner.validate(); control.validate()
    if (base.identity != BASE_ID or owner.identity != OWNER_ID
            or control.identity != CONTROL_ID or kernel_identity != KERNEL_ID):
        raise ValueError("Both arms start from the original B2 shared BEFORE owner, not an SSE AFTER owner")
    return {name: {"dtype": array.dtype.str, "shape": tuple(array.shape),
        "bytes": array.nbytes, "sha256": hashlib.sha256(array.tobytes()).hexdigest()}
        for name, array in proposals.arrays(owner, control).items()}


def preferences_and_event_words(tape):
    """Only projections of the actual newly returned native steps."""
    return tuple(tuple({"coefficients": tuple(float(x).hex() for x in step.steps[0].coefficients),
        "weights": tuple(float(x).hex() for x in step.steps[0].weights),
        "increments": tuple(float(x).hex() for x in step.steps[0].increments),
        "current_fee": tuple(float(x).hex() for x in step.current_fees)}
        for step in row) for row in tape.native_steps)


def require_same_preferences(before_tape, after_tape, *, retain):
    before, after = preferences_and_event_words(before_tape), preferences_and_event_words(after_tape)
    value = {"before": before, "after": after, "same": before == after,
        "fixed_old_weights_alone_are_not_this_check": True}
    emit(retain, "hard_lower.actual_preference_and_event_word_comparison", value)
    if before != after:
        raise ValueError("No fixed-utility before/after claim if actual coefficient or conditional-law words changed")
    return value


def joint_one_step(base, owner, control, rows, fees, adapter, terminal, *,
        kernel_identity, proposal_source_sha256, retain):
    import mm4_live_reverse as reverse
    import modal_proposals as proposals
    import once_support as old_update
    words = start_words(base, owner, control, kernel_identity=kernel_identity)
    emit(retain, "hard_lower.joint.before_words", words)
    terminal.validate()
    tape = reverse.forward(base, owner, rows, fees, adapter, terminal.provider,
        terminal_definition_identity=terminal.identity, retain=retain)
    bars = reverse.pullback(tape, retain=retain)
    directions, direction_report = old_update.directions_from_bars(bars, owner, control, retain=retain)
    proposal = proposals.propose(base, owner, control, directions, step=1.0/16.0,
        proposal_source="continuous_surrogate_VJP", proposal_source_sha256=proposal_source_sha256,
        retain=lambda value: emit(retain, "hard_lower.joint.original_proposal", value))
    result = {"schema": "ndu.mm4.hard-lower.joint-one-step-port.v1",
        "before_words": words, "terminal_definition_identity": terminal.identity,
        "value_before": tape.context_value, "parameters": bars["parameters"],
        "directions": directions, "direction_report": direction_report, "proposal": proposal,
        "source_native_counts": {"LINEARIZE": 8, "VJP": 8},
        "terminal_provider_calls": 18, "selected_new_blocks": tuple(proposals.NAMES),
        "old23_kernel_encoder_updates": 0, "step": "1/16",
        "hard_improvement_or_adoption_claimed": False, "new_hard_forward_required": True}
    emit(retain, "hard_lower.joint.complete_update_return", result)
    return {"returned": result, "live_before_tape": tape}


def direct_one_step(base, owner, control, rows, fees, terminal, *,
        kernel_identity, proposal_source_sha256, retain):
    import direct_live
    import modal_proposals as proposals
    import once_support as old_update
    words = start_words(base, owner, control, kernel_identity=kernel_identity)
    emit(retain, "hard_lower.Direct.before_words", words)
    terminal.validate()
    tape = direct_live.forward(base, owner, rows, fees, terminal,
        retain=retain, label="hard_lower.Direct.mask15")
    bars = direct_live.pullback(tape, control, retain=retain)
    # Original direction builder works on all11 bars; Direct supplies exact
    # structural zeros for the3 blocks absent from its fixed-mask15 graph.
    directions, direction_report = old_update.directions_from_bars(bars, owner, control, retain=retain)
    import numpy as np
    for name in FROZEN_DIRECT:
        if np.any(directions[name] != 0):
            raise ValueError("Independent Direct may update only its eight consumed generator blocks")
    proposal = proposals.propose(base, owner, control, directions, step=1.0/16.0,
        proposal_source="continuous_surrogate_VJP", proposal_source_sha256=proposal_source_sha256,
        retain=lambda value: emit(retain, "hard_lower.Direct.original_proposal", value))
    old_arrays, new_arrays = proposals.arrays(owner, control), proposals.arrays(proposal["actuator"], proposal["critic"])
    frozen_equal = {name: old_arrays[name].tobytes() == new_arrays[name].tobytes() for name in FROZEN_DIRECT}
    result = {"schema": "ndu.mm4.hard-lower.Direct-one-step-port.v1", "fixed_static_mask": 15,
        "before_words": words, "terminal_definition_identity": terminal.identity,
        "value_before": tape["returned"]["value"], "parameters": bars["parameters"],
        "directions": directions, "direction_report": direction_report, "proposal": proposal,
        "frozen_control_words_equal": frozen_equal, "selected_new_blocks": ACTIVE_DIRECT,
        "terminal_provider_calls": 2, "native_calls": 0, "actuator_reverse_calls": 8,
        "per_row_static15_fee_precedes_context_CE": True, "step": "1/16",
        "joint_gradient_or_updated_joint_weights_reused": False,
        "hard_improvement_or_adoption_claimed": False, "new_hard_forward_required": True}
    emit(retain, "hard_lower.Direct.complete_update_return", result)
    if not all(frozen_equal.values()):
        raise ValueError("Direct changed an unconsumed control block")
    return {"returned": result, "live_before_tape": tape}


def require_matched_pair(joint_return, direct_return, *, retain):
    a, b = joint_return["returned"], direct_return["returned"]
    result = {"same_before_words": a["before_words"] == b["before_words"],
        "same_terminal_definition": a["terminal_definition_identity"] == b["terminal_definition_identity"],
        "same_step": a["step"] == b["step"] == "1/16",
        "Direct_fixed_mask15": b["fixed_static_mask"] == 15,
        "independent_before_gradients": True, "automatic_adoption": False}
    emit(retain, "hard_lower.complete_matched_pair_admission", result)
    if not all(result[k] for k in ("same_before_words", "same_terminal_definition", "same_step", "Direct_fixed_mask15")):
        raise ValueError("A same-start same-terminal independent Direct comparison is required")
    return result
