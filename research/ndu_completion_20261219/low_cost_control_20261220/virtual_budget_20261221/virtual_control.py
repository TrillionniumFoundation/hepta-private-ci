"""Frozen 18k actor coordinates with a separate physical admission/feasibility budget."""
import sys
from pathlib import Path

import numpy as np

ACTIVE = Path(__file__).resolve().parent.parent / "active_budget_20261220"
if str(ACTIVE) not in sys.path:
    sys.path.insert(0, str(ACTIVE))
from budget_control import (ARMS, BASE_MACS, BUDGETS, DYNAMIC, FEES, FEATURE_UNIT,
                            IMAGE_MACS, NODES, PARENT, PAYLOAD, POLICIES, PRIMARY_FEE,
                            ROUTES, SEEDS, SLICES, STATIC, TEXT_MACS, BudgetUnavailable,
                            actor_cost, cost_of_route, feasible, law, legal_actions, static_route)
from frozen_generator import softmax

FEATURE_BUDGET = 18000
PATH_POLICIES = ("raw_confidence", "pre_confidence", "original")


def complete_menu_budget(policy):
    return cost_of_route("TI", actor_cost(policy))


def state_features(context, probabilities, token, used, spent, actor_macs, budget):
    """Construct virtual remaining coordinates after validating the real liability."""
    legal_actions(used, spent, actor_macs, budget)
    flags = np.broadcast_to([*used, (FEATURE_BUDGET - spent) / FEATURE_UNIT], (*token.shape, 3))
    confidence = np.take_along_axis(probabilities, token[..., None], -1)
    ordered = np.sort(probabilities, axis=-1)
    diagnostics = np.stack((ordered[..., -1], ordered[..., -1] - ordered[..., -2]), -1)
    return np.concatenate((context, flags, confidence, diagnostics), -1)


def decisions(generator, tree, parameters, policy, budget):
    """Only occupied states call an actor; physical masks never use the virtual budget."""
    if policy not in DYNAMIC or not feasible(policy, budget):
        raise BudgetUnavailable("Physical draft plus initial actor cannot fit")
    fee, result = actor_cost(policy), []
    for key, used, spent in (
        ("x0", (False, False), BASE_MACS),
        ("xt", (True, False), BASE_MACS + fee + TEXT_MACS),
        ("xi", (False, True), BASE_MACS + fee + IMAGE_MACS),
    ):
        if key == "x0":
            occupied = tree["p0"] > 0
        elif key == "xt":
            occupied = ((result[0] == 1) & (tree["p0"] > 0))[..., None] & (tree["pt"] > 0)
        else:
            occupied = (result[0] == 2) & (tree["p0"] > 0)
        chosen = np.full(occupied.shape, -1, dtype=np.int8)
        if occupied.any():
            x = tree[key][occupied].copy()
            x[..., 92] = (FEATURE_BUDGET - spent) / FEATURE_UNIT
            legal = legal_actions(used, spent, fee, budget)
            if policy == "original":
                logits = generator.mlp("actor", x[..., :93])
            else:
                arm = policy.split("_", 1)[1]
                if arm != "confidence":
                    x[..., 93:] = 0
                if arm == "blind":
                    x[..., :90] = 0
                weight, bias = parameters
                if weight.shape != (96, 3) or bias.shape != (3,):
                    raise ValueError("Actor shape")
                logits = x @ weight + bias
            if not np.isfinite(logits).all():
                raise FloatingPointError("Nonfinite actor score")
            chosen[occupied] = softmax(np.where(legal, logits, -np.inf)).argmax(-1).astype(np.int8)
        result.append(chosen)
    return result
