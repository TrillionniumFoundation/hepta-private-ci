"""Explicit common actor architecture with two declared information sets."""

import torch

from common import require
from information_contract import history_clock_values, history_codes


PROFILES = ("input_history", "live_state")


def assemble(initial_continuous, feedback, clocks, coverage):
    """Inputs are explicit; this function never receives the current core state."""
    return torch.cat((initial_continuous, feedback, clocks, coverage), -1)


def controlled_features(model, initial, current, control, profile, previous_actions):
    require(profile in PROFILES and model.observation == "full_public"
            and model.ordered_width == 320 and model.public_width == 11777 and model.feature_width == 12120,
            "The exact common full-public feature architecture changed")
    require(initial.steps == initial.content_revision == initial.core_transition_count == 0
            and initial.public_sha256 == current.public_sha256, "The encoded initial information changed")
    # Both profiles execute both assemblies, avoiding a different feature
    # computation budget. Only the selected tensor is passed to the actor.
    initial_features = model.features(initial, control)
    live_features = model.features(current, control)
    split = model.ordered_width + model.public_width
    encoded_history = initial.shared.new_tensor([history_codes(previous_actions, current, control)])
    clocks = initial.shared.new_tensor([history_clock_values(current, control)])
    coverage = torch.stack([initial.public_input[m + "_mask"].flatten(1).mean(1)
                            for m in ("image", "audio", "video")], -1)
    require(torch.equal(live_features[:, split + 3:], torch.cat((clocks, coverage), -1)),
            "The alleged discrete-history metadata contains a different channel")
    coarse = assemble(initial_features[:, :split], encoded_history, clocks, coverage)
    require(coarse.shape == live_features.shape and bool(torch.isfinite(coarse).all()), "Invalid input-history features")
    chosen = coarse if profile == "input_history" else live_features
    return chosen, {"information_profile": profile, "common_original_feature_calls": 2,
                    "initial_continuous_width": split, "removed_live_feedback_width": 3 if profile == "input_history" else 0,
                    "complete_previous_action_labels": list(previous_actions),
                    "action_history_codes": encoded_history[0].tolist(),
                    "former_feedback_slots_hold_history_ids_not_verification_values": profile == "input_history",
                    "declared_history_clock_width": 17, "public_coverage_width": 3,
                    "current_continuous_state_enters_actor": profile == "live_state",
                    "future_noise_or_private_target_enters_actor": False,
                    "physical_clock_policy_signal": False}, {"initial_features": initial_features,
                    "live_features": live_features, "input_history_features": coarse}
