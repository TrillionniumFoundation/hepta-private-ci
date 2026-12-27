"""Exact action/suffix decomposition; consumes already-saved policy values."""
from fractions import Fraction as F


def backup(graph, values, state, action):
    reward, edges = graph[state][action]
    return reward + sum((p * values[child] for child, p in edges), F(0))


def decompose(graph, left, right, state, la, ra):
    ll, lr = (backup(graph, left, state, a) for a in (la, ra))
    rl, rr = (backup(graph, right, state, a) for a in (la, ra))
    if (ll, rr) != (left[state], right[state]):
        raise ValueError("stored value/action identity")
    delta = right[state] - left[state]
    right_suffix = {"action_effect": rr-rl, "downstream_gap_after_left_action": rl-ll}
    left_suffix = {"downstream_gap_after_right_action": rr-lr, "action_effect": lr-ll}
    if sum(right_suffix.values(), F(0)) != delta or sum(left_suffix.values(), F(0)) != delta:
        raise ValueError("exact one-step decomposition")
    return {"continuation_value_delta": delta,
            "left_suffix_left_action": ll, "left_suffix_right_action": lr,
            "right_suffix_left_action": rl, "right_suffix_right_action": rr,
            "holding_right_suffix": right_suffix, "holding_left_suffix": left_suffix,
            "right_policy_single_state_override_value_gain": rl-rr,
            "new_one_step_action_backups": 4,
            "scope": "Fixed one-state policy counterfactual, not a neural parameter intervention"}


def controls():
    graph = [{1: (F(0), [(1,F(1))]), 2: (F(0), [(2,F(1))])},
             {4: (F(3), []), 5: (F(1), [])}, {4: (F(4), []), 5: (F(2), [])}]
    r = decompose(graph, [F(3),F(3),F(4)], [F(2),F(1),F(2)], 0, 1, 2)
    assert r["holding_right_suffix"] == {"action_effect": F(1), "downstream_gap_after_left_action": F(-2)}
    assert r["right_policy_single_state_override_value_gain"] == -1
    same = [{1: (F(0), [(1,F(1))]), 2: (F(0), [(2,F(1))])},
            {4: (F(3), [])}, {4: (F(1), [])}]
    s = decompose(same, [F(3),F(3),F(1)], [F(1),F(3),F(1)], 0, 1, 2)
    assert s["holding_right_suffix"] == {"action_effect": F(-2), "downstream_gap_after_left_action": F(0)}
    assert s["right_policy_single_state_override_value_gain"] == 2
    return {"status": "PASS_TWO_SYNTHETIC_ONE_STEP_CONTROLS",
            "new_Actor": 0, "new_policy_value_DP": 0,
            "scope": "Mathematical controls, not Hepta quality results"}


if __name__ == "__main__":
    import json
    print(json.dumps(controls(), sort_keys=True))
