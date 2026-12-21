"""Explicit-budget control over the frozen generator's potential-state catalog."""
import sys
from pathlib import Path

import numpy as np

PARENT = Path(__file__).resolve().parent.parent
if str(PARENT) not in sys.path:
    sys.path.insert(0, str(PARENT))
from frozen_generator import BASE_MACS, TEXT_MACS, IMAGE_MACS, ROUTES, SLICES, softmax
from linear_actor import terminal_mass, route_macs

BUDGETS = (5791, 5792, 6080, 7328, 8992, 9568, 10720, 11296,
           12064, 13792, 13920, 14496, 16992, 18000)
FEES = (0.0, 1e-6, 2.5e-6, 5e-6, 1e-5, 2.5e-5, 1e-4)
PRIMARY_FEE = 5e-6
FEATURE_UNIT = 18000
SEEDS = (1103, 2207, 3301)
ARMS = ("confidence", "state", "blind")
DYNAMIC = tuple(f"{family}_{arm}" for family in ("raw", "pre") for arm in ARMS) + ("original",)
STATIC = tuple("static_" + (route or "STOP") for route in ROUTES)
POLICIES = DYNAMIC + STATIC
NODES = ("x0", "xt", "xi")
PAYLOAD = ("p0", "pt", "pit", "image0", "image_i", "image_ti", "token0", "token1")


class BudgetUnavailable(ValueError):
    """The complete initial or static path cannot be admitted before execution."""


def cost_of_route(route, actor_macs=0):
    if route not in ROUTES:
        raise ValueError("Unknown route")
    return (BASE_MACS + TEXT_MACS * ("T" in route) + IMAGE_MACS * ("I" in route)
            + actor_macs * (1 if route == "" else 2))


def actor_cost(policy):
    return 0 if policy in STATIC else (1536 if policy == "original" else 288)


def static_route(policy):
    if policy not in STATIC:
        raise ValueError("Not a static policy")
    return "" if policy == "static_STOP" else policy[len("static_"):]


def feasible(policy, budget):
    if policy not in POLICIES or type(budget) is not int or budget < 0:
        raise ValueError("Invalid policy or integer budget")
    needed = cost_of_route(static_route(policy)) if policy in STATIC else BASE_MACS + actor_cost(policy)
    return needed <= budget


def legal_actions(used, spent, actor_macs, budget):
    if spent + actor_macs > budget:
        raise BudgetUnavailable("The next decision cannot fit")
    return [True,
            not used[0] and spent + actor_macs + TEXT_MACS + (0 if used[1] else actor_macs) <= budget,
            not used[1] and spent + actor_macs + IMAGE_MACS + (0 if used[0] else actor_macs) <= budget]


def state_features(context, probabilities, token, used, spent, actor_macs, budget):
    legal_actions(used, spent, actor_macs, budget)
    shape = token.shape
    flags = np.broadcast_to([*used, (budget - spent) / FEATURE_UNIT], (*shape, 3))
    confidence = np.take_along_axis(probabilities, token[..., None], -1)
    ordered = np.sort(probabilities, axis=-1)
    diagnostics = np.stack((ordered[..., -1], ordered[..., -1] - ordered[..., -2]), -1)
    return np.concatenate((context, flags, confidence, diagnostics), -1)


def decisions(generator, tree, parameters, policy, budget):
    """Evaluate only occupied decision states; -1 denotes zero occupancy.

    The generator catalog is an offline potential-state calculation, not an
    executed path. No controller is called at an unreachable catalog state.
    """
    if policy not in DYNAMIC or not feasible(policy, budget):
        raise BudgetUnavailable("Dynamic draft plus initial decision cannot fit")
    fee = actor_cost(policy)
    result = []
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
        if not occupied.any():
            result.append(chosen)
            continue
        x = tree[key][occupied].copy()
        x[..., 92] = (budget - spent) / FEATURE_UNIT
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
        probability = softmax(np.where(legal, logits, -np.inf))
        chosen[occupied] = probability.argmax(-1).astype(np.int8)
        result.append(chosen)
    return result


def law(tree, policy, budget, node_actions=None):
    if not feasible(policy, budget):
        raise BudgetUnavailable("No complete path for this configuration")
    if policy in STATIC:
        from frozen_generator import terminal_layout
        base = terminal_layout(tree)["base_mass"]
        mass = np.zeros_like(base)
        section = SLICES[ROUTES.index(static_route(policy))]
        mass[:, section] = base[:, section]
    else:
        if node_actions is None or len(node_actions) != 3:
            raise ValueError("Missing node decisions")
        shapes = ((len(tree["p0"]), 10), (len(tree["p0"]), 10, 10), (len(tree["p0"]), 10))
        root = node_actions[0]
        occupied = (tree["p0"] > 0,
                    ((root == 1) & (tree["p0"] > 0))[..., None] & (tree["pt"] > 0),
                    (root == 2) & (tree["p0"] > 0))
        fee = actor_cost(policy)
        states = (((False, False), BASE_MACS),
                  ((True, False), BASE_MACS + fee + TEXT_MACS),
                  ((False, True), BASE_MACS + fee + IMAGE_MACS))
        for action, shape, reached, (used, spent) in zip(node_actions, shapes, occupied, states):
            if action.shape != shape or action.dtype != np.int8 or not np.isin(action, (-1, 0, 1, 2)).all():
                raise ValueError("Invalid saved node actions")
            if np.any(action[~reached] != -1) or np.any(action[reached] < 0):
                raise ValueError("Saved decision occupancy differs from the exported law")
            if reached.any() and not np.asarray(legal_actions(used, spent, fee, budget))[action[reached]].all():
                raise ValueError("Saved actor decision is infeasible")
        probabilities = [np.eye(3)[np.maximum(action, 0)] for action in node_actions]
        mass = terminal_mass(tree, probabilities)
    macs = route_macs(actor_cost(policy))
    if (not np.isfinite(mass).all() or (mass < 0).any()
            or not np.allclose(mass.sum(1), 1, atol=2e-14, rtol=0)
            or np.any(mass[:, macs > budget] != 0)):
        raise ValueError("Illegal terminal law or positive mass beyond budget")
    return mass, macs
