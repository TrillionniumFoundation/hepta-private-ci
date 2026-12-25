"""Mechanism comparator using both COMPLETE known laws and parent values.

It does not edit a checkpoint, infer an unknown law, or supply an implemented
runtime guarantee under environment uncertainty. The zero threshold is fixed.
"""
from fractions import Fraction as F

def action_value(law, parent_values, state_index, action):
    if not law["masks"][state_index][action]:
        raise ValueError("legal action required")
    if action in (0, 4, 5):
        return law["rewards"][state_index][action]
    return sum((p * (parent_values[child] - fee)
                for p, child, fee in law["edges"][state_index][action]), F(0))

def gate(parent_actions, candidate_actions, laws, parent_values):
    if set(laws) != {"independent", "learned"} or set(parent_values) != set(laws):
        raise ValueError("exactly two complete declared laws required")
    n = len(parent_actions)
    if len(candidate_actions) != n or any(law["n"] != n for law in laws.values()):
        raise ValueError("complete state extent")
    if any(len(v) != n or not all(type(x) is F for x in v) for v in parent_values.values()):
        raise ValueError("complete exact parent values required")
    actions, overridden, proposed, checks, retained = [], 0, 0, 0, 0
    for i, (parent, candidate) in enumerate(zip(parent_actions, candidate_actions)):
        if parent == candidate:
            actions.append(parent)
            continue
        proposed += 1
        advantages = [action_value(law, parent_values[name], i, candidate) - parent_values[name][i]
                      for name, law in laws.items()]
        checks += len(advantages)
        if all(a >= 0 for a in advantages):
            actions.append(candidate)
            retained += 1
        else:
            actions.append(parent)
            overridden += 1
    return actions, {
        "source_candidate": "robust_f32", "baseline": "parent",
        "candidate_different_actions": proposed, "overridden_to_parent": overridden,
        "retained_different_actions": retained, "exact_advantage_checks": checks,
        "fixed_threshold": "0", "new_checkpoint_or_actor": False,
        "uses_complete_known_laws_and_parent_state_values": True,
        "implemented_unknown_environment_runtime_guarantee": False,
    }
