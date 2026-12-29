"""Unexecuted local replacement port for one conditional MM4 proposal.

This reuses the actual 11-block constructor. It does not patch old training,
claim a hard-quality derivative, start native, or replace independent Direct.
The future wrapper must admit all inputs and a fresh live native session.
"""
import numpy as np
import mm4_live_reverse as full
import modal_proposals as proposal
import mm4_direction_math as old_direction
from natural400_common import owned, finite_all
from modal_recording import cost

STEP = 1.0/16.0


def _projection(parameters):
    """11 trainable new blocks; all original23 blocks remain fixed in this port."""
    result = {
        "T_weight": parameters["text_weight"], "T_bias": parameters["text_bias"],
        "I_weight": parameters["numeric_weights"][0], "I_bias": parameters["numeric_biases"][0],
        "A_weight": parameters["numeric_weights"][1], "A_bias": parameters["numeric_biases"][1],
        "V_weight": parameters["numeric_weights"][2], "V_bias": parameters["numeric_biases"][2],
        "modal_drive": parameters["drive_raw"], "critic_weight": parameters["critic_weight"],
        "critic_bias": parameters["critic_bias"]}
    finite_all(tuple(result.values()))
    if set(result) != set(proposal.NAMES):
        raise ValueError("Original complete simultaneous proposal layout")
    return {name: owned(result[name]) for name in proposal.NAMES}


def build_conditional(base, owner, control, rows, fees, adapter, terminal_provider, *,
                      terminal_definition_identity, proposal_source_sha256, recorder):
    """Full recursive scalar gradient on a declared continuous/fixed terminal.

    Replaces the shared arm's surrogate/contrast/partial-routing block in a
    NEW study. No target or fixed original baseline is opened by this entry.
    All final hard outputs require a separate admitted actual evaluation.
    """
    base.validate(); owner.validate(); control.validate()
    if any(row["critic_return"]["owner"].identity != control.identity for row in rows):
        raise ValueError("One exact shared critic in this conditional study")

    def retain(label, value):
        receipt = recorder.snapshot("full_ndu."+label, value)
        if type(receipt) is not dict or receipt.get("durable") is not True:
            raise ValueError("Actual typed durable receipt required")
        return receipt

    retain("training_scope", {"old_base_identity": base.identity,
        "actuator_identity": owner.identity, "critic_identity": control.identity,
        "terminal_definition_identity": terminal_definition_identity,
        "new_proposal_source_sha256": proposal_source_sha256,
        "step": STEP, "trainable_blocks": proposal.NAMES,
        "old23_blocks_held_fixed": True, "new_targets_or_codecs": 0,
        "independent_Direct_profile_not_replaced": True})
    # LiveTape is intentionally not sent through a generic recorder.call.
    # Its public requests/returns are retained by full.forward before use.
    live = full.forward(base, owner, rows, fees, adapter, terminal_provider,
        terminal_definition_identity=terminal_definition_identity, retain=retain)
    bars = full.pullback(live, retain=retain)
    directions = recorder.call("full_ndu.project_existing11_layout", cost(), _projection, bars["parameters"])
    current = proposal.arrays(owner, control)
    if any(directions[n].shape != current[n].shape for n in proposal.NAMES):
        raise ValueError("Complete actual new-block gradient layout")
    normalized = recorder.call("full_ndu.normalize_all_blocks", cost(), old_direction.normalize, directions)
    def construct(b, o, c, d, source_identity):
        return proposal.propose(b, o, c, d, step=STEP,
            proposal_source="continuous_surrogate_VJP",
            proposal_source_sha256=source_identity,
            retain=lambda value: retain("proposal_inner", value))
    candidate = recorder.call("full_ndu.construct_joint_proposal", cost(), construct,
        base, owner, control, normalized["directions"], proposal_source_sha256)
    result = {"schema": "ndu.full-pullback.conditional-training-return.v1",
        "objective_value": live.context_value, "full_reverse": bars,
        "raw11_directions": directions, "normalization": normalized, "candidate": candidate,
        "terminal_definition_identity": terminal_definition_identity,
        "objective_scope": "negative-risk recursive NDU of the declared terminal, fixed support and fees",
        "gradient_is_pre_projection_real_expression_evaluated_in_F64": True,
        "block_normalization_and_projection_are_optimizer_rules_not_derivatives": True,
        "new_native_LINEARIZE": 8, "new_native_VJP": 8,
        "old_base23_updated": False, "foundation_encoder_updated": False,
        "hard_quality_gradient": False, "hard_NDU_or_generalization_gain_proved": False,
        "new_hard_generation_and_same_budget_Direct_comparison_required": True,
        "automatic_adoption": False}
    retain("complete_training_return", result)
    return result
