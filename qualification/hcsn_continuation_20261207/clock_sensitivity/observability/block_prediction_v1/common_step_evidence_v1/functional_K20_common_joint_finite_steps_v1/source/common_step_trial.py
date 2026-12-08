"""Reuse the frozen actual joint gate without rewriting its arithmetic."""
import joint_step_trial as original

ALPHAS = original.ALPHAS


def run(g, baseline, historical, mapped, gradient_dot, alpha, cost, arrays):
    chosen, event = original.run(g, baseline, historical, mapped, gradient_dot, alpha, cost, arrays)
    # That legacy annotation refers to the old GN direction, not this common
    # direction; alpha=1 has never been run on the sealed common direction.
    del event["original_alpha_one_is_historical_only"]
    event.update({"direction_kind": "exact_previously_sealed_common_direction",
        "previous_GN_grid_is_revealed_historical_comparison": True,
        "common_alpha_one_ever_executed": False, "new_direction_or_gradient": False})
    return chosen, event
