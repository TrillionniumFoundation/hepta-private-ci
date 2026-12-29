"""Non-entropic intermediate innovations, categorical action CE and root CE."""
from dataclasses import dataclass
import numpy as np
import innovation_core as core
import innovation_driver as driver
from innovation_dependencies import base, kernel

STATIC_ROUTES = ((), (1,), (2,), (1, 1), (1, 2), (2, 1), (2, 2))


@dataclass
class Objective:
    tree: object
    loss: float
    flat: object
    values: dict
    q_values: dict
    posteriors: dict
    steps: dict
    value_bars: dict
    actor_bars: dict
    preference_bars: dict
    weights: dict
    metrics: dict


def checked_pair(tree, values, path, action):
    minus, plus = path+((action, -1),), path+((action, 1),)
    children = np.stack((values[minus], values[plus]), axis=1)
    collision = core.identical_public_state(tree.nodes[minus].state, tree.nodes[plus].state)
    if np.any(collision & (children[:, 0] != children[:, 1])):
        raise ValueError("one public result class cannot have two continuation values")
    return children, collision


def actor_pullback(node, posterior, value_bar):
    """Differentiate pi=e+c*softmax, not an unconstrained softmax score."""
    if len(node.path) == 2:
        return np.zeros_like(node.actor_logits)
    ratio = posterior/node.policy
    centered = np.sum(node.soft_policy*ratio, axis=1, keepdims=True)-ratio
    derivative = kernel.credit_product(core.SOFT_MASS/core.ETA*node.soft_policy, centered)
    return kernel.credit_product(value_bar[:, None], derivative)


def evaluate(tree):
    if tree.profile != core.PROFILE:
        raise ValueError("the public-goal innovation tree profile is required")
    goal, n = tree.public_goal, len(tree.observed)
    flat = base.objective.evaluate(tree, goal.labels, goal.image)
    # That evaluator's terminal formula is generic in the node dictionary;
    # its legacy 7-leaf descriptive constants are explicitly replaced here.
    flat.metrics = {**flat.metrics, "leaves_per_context": 21, "joint_atoms_per_context": 210}
    values, q_values, posteriors, steps = {}, {}, {}, {}
    collisions = 0
    for path in sorted(tree.nodes, key=len, reverse=True):
        node, leaf = tree.nodes[path], flat.leaves[path]
        terminal = .5*(1-leaf["mse"])-np.log(leaf["conditional"])/core.ETA
        action_values = np.zeros((n, 3))
        action_values[:, 0] = terminal-3*core.PRICE
        if len(path) < 2:
            for action in (1, 2):
                children, collision = checked_pair(tree, values, path, action)
                step = driver.implicit_pair(children, node.readout)
                if np.any(step.z[collision] != 0):
                    raise AssertionError("a collapsed visible innovation must have z=0")
                steps[path, action] = step
                collisions += int(collision.sum())
                action_values[:, action] = step.value-17*core.PRICE
        value, posterior, _ = kernel.entropic(node.log_policy, action_values, core.ETA)
        values[path], q_values[path], posteriors[path] = value, action_values, posterior
    context_value = values[()]-core.PRICE
    root, context_posterior, _ = kernel.entropic(np.full((1, n), -np.log(n)),
                                                context_value[None, :], core.ETA)
    value_bars = {path: np.zeros(n) for path in tree.nodes}
    value_bars[()] = -context_posterior[0]
    actor_bars, preference_bars, weights = {}, {}, {}
    for path in sorted(tree.nodes, key=len):
        node = tree.nodes[path]
        action_bars = kernel.credit_product(value_bars[path][:, None], posteriors[path])
        weights[path] = -action_bars[:, 0]
        actor_bars[path] = actor_pullback(node, posteriors[path], value_bars[path])
        preference_bars[path] = np.zeros((n, 8))
        if len(path) < 2:
            for action in (1, 2):
                child_bar, features_bar = driver.pullback(steps[path, action], action_bars[:, action])
                preference_bars[path] += features_bar
                for column, sign in enumerate((-1, 1)):
                    value_bars[path+((action, sign),)] += child_bar[:, column]
    terminal_mass = sum(weight.sum() for weight in weights.values())
    if (any(np.any(weight <= 0) for weight in weights.values())
            or not np.isfinite(terminal_mass) or terminal_mass > 1+3e-13):
        raise FloatingPointError("positive contraction credits were lost")
    metrics = {"profile": core.PROFILE, "root_recursive_utility": float(root[0]),
        "mean_context_recursive_utility": float(context_value.mean()),
        "physical_flat_root_ce_eta4": flat.metrics["root_ce"],
        "physical_mean_conditional_ce_eta4": flat.metrics["mean_conditional_ce"],
        "mean_work": flat.metrics["mean_work"],
        "mean_correct_probability": flat.metrics["mean_correct_probability"],
        "mean_image_mse": flat.metrics["mean_image_mse"], "contexts": n,
        "physical_state_nodes": 21, "physical_edges": 20, "joint_atoms_per_context": 210,
        "visible_collisions_merged": collisions, "terminal_derivative_mass": float(terminal_mass),
        "maximum_abs_z": float(max(np.max(np.abs(s.z)) for s in steps.values())),
        "maximum_implicit_residual": float(max(np.max(np.abs(s.residual)) for s in steps.values())),
        "external_preference_parameters_trained": False,
        "public_goal_is_known_before_rollout": True,
        "unknown_target_conditional_law_provided": False,
        "physical_tariff": "abstract units, not measured MAC/FLOPs/latency",
        "recursive_cost_convention": "current edge cost outside implicit driver; no second full-path deduction"}
    return Objective(tree, float(-root[0]), flat, values, q_values, posteriors, steps,
                     value_bars, actor_bars, preference_bars, weights, metrics)


def static_bypass_candidates(tree, objective):
    """Seven whole-context fixed action schedules; physical innovations remain.

    Counterfactual full-tree evaluation, not an oracle choice and not a lazy
    runtime. A deployed bypass must skip all actor calls and charge 3+16*d.
    """
    if objective.tree is not tree:
        raise ValueError("objective belongs to a different physical tree")
    n, result = len(tree.observed), []
    for route in STATIC_ROUTES:
        values = {}
        for path in sorted(tree.nodes, key=len, reverse=True):
            if len(path) > len(route) or tuple(edge[0] for edge in path) != route[:len(path)]:
                continue
            if len(path) == len(route):
                leaf = objective.flat.leaves[path]
                values[path] = .5*(1-leaf["mse"])-np.log(leaf["conditional"])/core.ETA-2*core.PRICE
            else:
                action = route[len(path)]
                children, _ = checked_pair(tree, values, path, action)
                values[path] = driver.implicit_pair(children, tree.nodes[path].readout).value-16*core.PRICE
        root, _, _ = kernel.entropic(np.full((1, n), -np.log(n)),
                                     (values[()]-core.PRICE)[None, :], core.ETA)
        terminal_scores = [objective.flat.leaves[path]["log_moment"]
            -core.ETA*core.PRICE*(len(route)+1)-len(route)*np.log(2.)
            for path in tree.nodes if len(path) == len(route) and tuple(e[0] for e in path) == route]
        scores = np.stack(terminal_scores, axis=1)
        maximum = scores.max()
        flat_root = -(maximum+np.log(np.exp(scores-maximum).sum()/n))/core.ETA
        result.append({"candidate_id": "static_Emit" if not route else
            "static_"+"".join("AB"[a-1] for a in route), "route": list(route),
            "recursive_utility": float(root[0]), "physical_flat_root_ce_eta4": float(flat_root),
            "work": 3+16*len(route), "controller_calls": 0,
            "innovation_leaves": 2**len(route), "selection_performed": False})
    return result
