"""Exact finite-support reference for a fixed-deadline sensing task.

The reward always concerns the same terminal hidden state. Actions do not
change the environment. This is an isolated reference, not an HIA consumer,
production owner, trained policy or Gaussian numerical qualification.
"""

from fractions import Fraction as F
from functools import lru_cache

MAX_PARAMETER_PAIRS = 4
MAX_HORIZON = 6


def canonical_belief(rows):
    """Exact (p,h,s,mass) atoms, at most four parameter pairs/eight atoms."""
    merged = {}
    for p, h, sign, mass in rows:
        if not all(isinstance(x, F) for x in (p, h, mass)):
            raise TypeError("p, h and mass must be explicit Fractions")
        if type(sign) is not int or sign not in (-1, 1):
            raise ValueError("hidden signs must be integer -1 or +1")
        if not F(1, 2) <= p <= 1 or not 0 <= h <= F(1, 2) or mass < 0:
            raise ValueError("atom outside the declared model")
        if mass:
            key = (p, h, sign)
            merged[key] = merged.get(key, F(0)) + mass
    if (not merged or len({(p, h) for p, h, sign in merged}) > MAX_PARAMETER_PAIRS
            or sum(merged.values()) != 1):
        raise ValueError("belief needs at most four parameter pairs and exact unit mass")
    return tuple((*key, mass) for key, mass in sorted(merged.items()))


def propagate(belief):
    """One latent transition; the current belief is after its own time point."""
    rows = []
    for p, h, sign, mass in belief:
        rows.extend(((p, h, sign, mass * (1 - h)),
                     (p, h, -sign, mass * h)))
    return canonical_belief(rows)


def condition(next_belief, observation):
    if type(observation) is not int or observation not in (-1, 1):
        raise ValueError("observation must be integer -1 or +1")
    rows = [(p, h, sign, mass * (p if sign == observation else 1 - p))
            for p, h, sign, mass in next_belief]
    evidence = sum((row[3] for row in rows), F(0))
    if not evidence:
        return evidence, None
    return evidence, canonical_belief((p, h, sign, mass / evidence)
                                      for p, h, sign, mass in rows)


def terminal_plus(belief, remaining):
    """P(S_deadline=+1), never a reward for the moving current state."""
    mean = sum((mass * sign * (1 - 2 * h) ** remaining
                for p, h, sign, mass in belief), F(0))
    return (1 + mean) / 2


def solve(belief, horizon, sensing_cost, waiting_cost, abstention_reward):
    belief = canonical_belief(belief)
    if type(horizon) is not int or not 0 <= horizon <= MAX_HORIZON:
        raise ValueError("horizon must be an integer from 0 to 6")
    if not all(isinstance(x, F) for x in
               (sensing_cost, waiting_cost, abstention_reward)):
        raise TypeError("costs and abstention reward must be explicit Fractions")
    if not 0 <= waiting_cost <= sensing_cost or not 0 <= abstention_reward <= 1:
        raise ValueError("require 0<=waiting_cost<=sensing_cost and 0<=abstention<=1")
    counts = {"belief_nodes": 0, "observation_branches": 0,
              "zero_evidence_branches": 0}

    @lru_cache(maxsize=None)
    def visit(state, remaining):
        counts["belief_nodes"] += 1
        positive = terminal_plus(state, remaining)
        choices = [(1 - positive, ("commit_minus",)),
                   (positive, ("commit_plus",)),
                   (abstention_reward, ("abstain",))]
        if remaining:
            moved = propagate(state)
            value, policy, _ = visit(moved, remaining - 1)
            choices.append((value - waiting_cost, ("wait", policy)))
            sensed = -sensing_cost
            children = []
            for observation in (-1, 1):
                counts["observation_branches"] += 1
                probability, posterior = condition(moved, observation)
                if posterior is None:
                    counts["zero_evidence_branches"] += 1
                    children.append(("unreachable",))
                else:
                    value, policy, _ = visit(posterior, remaining - 1)
                    sensed += probability * value
                    children.append(policy)
            choices.append((sensed, ("observe", *children)))
        # Stable order resolves exact ties: commit, abstain, wait, observe.
        best = max(choices, key=lambda item: item[0])
        return best[0], best[1], tuple((policy[0], value) for value, policy in choices)

    value, policy, action_values = visit(belief, horizon)
    return {"value": value, "policy": policy, "action_values": action_values,
            "counts": counts, "memo_entries": visit.cache_info().currsize}
