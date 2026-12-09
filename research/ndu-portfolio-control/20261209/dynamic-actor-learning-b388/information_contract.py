"""Only declared discrete history may enter changing coarse-policy metadata."""

from common import require
from fixed_family import ACTIONS, FEES


def history_codes(previous_actions, state, control):
    require(isinstance(previous_actions, tuple) and len(previous_actions) <= 3
            and all(action in ACTIONS[:-1] for action in previous_actions), "Only completed pre-STOP action labels are history")
    content = 0
    verified_revision = verified_step = -1
    for index, action in enumerate(previous_actions):
        if action == "verify":
            require(verified_revision != content, "The claimed history contains forbidden fresh verification")
            verified_revision, verified_step = content, index + 1
        else:
            content += 1
    require(state.steps == len(previous_actions) and state.content_revision == state.core_transition_count == content
            and state.verified_revision == verified_revision and state.verified_step == verified_step
            and state.verify_fresh == (verified_revision == content) and state.stopped is False,
            "Recorded action labels and actual discrete generator history disagree")
    remaining = 190 - 10 - sum(FEES[action] for action in previous_actions)
    require(control.initial == 190 * .0001 and control.remaining == remaining * .0001,
            "A resource observation is not determined by the declared integer action history")
    return [(ACTIONS.index(action) + 1) / 8 for action in previous_actions] + [0.0] * (3 - len(previous_actions))


def history_clock_values(state, control):
    require(control.elapsed_cpu_seconds == control.elapsed_wall_seconds == 0
            and control.cpu_limit_seconds is control.wall_limit_seconds is None,
            "Actual timing is a reported cost, never an undeclared policy signal")
    require(state.feedback_external is False, "No external feedback channel is admitted")
    return [control.remaining, control.initial, control.remaining / control.initial,
            state.steps, control.horizon, control.remaining_steps(state), 0.0, 0.0, -1, -1,
            state.content_revision, state.verified_revision, state.verified_step,
            -1 if state.verified_step < 0 else state.steps - state.verified_step,
            float(state.verify_fresh), float(state.stopped), 0.0]
