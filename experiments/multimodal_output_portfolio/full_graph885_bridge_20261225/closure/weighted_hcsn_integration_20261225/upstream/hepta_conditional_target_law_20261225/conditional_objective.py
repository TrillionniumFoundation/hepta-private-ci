"""Condition on the visible joint target law at Emit, then recurse over physics."""
from dataclasses import dataclass
import numpy as np
import conditional_core as core
from conditional_dependencies import driver, kernel, old_objective
from conditional_terminal import terminal


@dataclass
class Objective:
    tree: object
    loss: float
    leaves: dict
    values: dict
    posteriors: dict
    steps: dict
    value_bars: dict
    actor_bars: dict
    preference_bars: dict
    weights: dict
    metrics: dict


def flat_metrics(tree, leaves):
    law, n = tree.target_law, len(tree.observed)
    paths = list(tree.nodes)
    path_log = {path: node.log_reach+node.log_policy[:, 0] for path, node in tree.nodes.items()}
    scores = np.stack([path_log[path]+leaves[path].log_moment
                       +core.ETA*core.PRICE*(4+17*len(path)) for path in paths], axis=1)
    maximum = scores.max()
    root_log = maximum+np.log(np.exp(scores-maximum).sum()/n)
    row_max = scores.max(axis=1)
    context_log = row_max+np.log(np.exp(scores-row_max[:, None]).sum(axis=1))
    path_probability = {path: np.exp(value) for path, value in path_log.items()}
    if (not np.isfinite(scores).all() or not np.allclose(sum(path_probability.values()), 1., rtol=0, atol=3e-14)):
        raise FloatingPointError("invalid complete target/path physical moment")
    return {"physical_flat_root_ce_eta4": float(-root_log/core.ETA),
        "physical_mean_conditional_ce_eta4": float(-context_log.mean()/core.ETA),
        "mean_work": float(np.mean(sum(path_probability[path]*(4+17*len(path)) for path in paths))),
        "law_expected_correct_probability": float(np.mean(sum(path_probability[path]
            *np.sum(law.probabilities*leaves[path].target_probability, axis=1) for path in paths))),
        "law_expected_image_mse": float(np.mean(sum(path_probability[path]
            *np.sum(law.probabilities*leaves[path].mse, axis=1) for path in paths))),
        "joint_atoms_per_context": 21*law.probabilities.shape[1]*10}


def evaluate(tree):
    if getattr(tree, "profile", None) != core.PROFILE:
        raise ValueError("the independent conditional-target physical profile is required")
    tree.target_law.validate_for(tree.observed)
    n = len(tree.observed)
    leaves = {path: terminal(node.outputs, tree.observed, tree.target_law) for path, node in tree.nodes.items()}
    values, posteriors, steps = {}, {}, {}
    collisions = 0
    for path in sorted(tree.nodes, key=len, reverse=True):
        node = tree.nodes[path]
        action_values = np.zeros((n, 3))
        action_values[:, 0] = leaves[path].value-3*core.PRICE
        if len(path) < 2:
            for action in (1, 2):
                children, collision = old_objective.checked_pair(tree, values, path, action)
                step = driver.implicit_pair(children, node.readout)
                if np.any(step.z[collision] != 0):
                    raise AssertionError("collapsed visible innovations must have z=0")
                steps[path, action] = step
                collisions += int(collision.sum())
                action_values[:, action] = step.value-17*core.PRICE
        value, posterior, _ = kernel.entropic(node.log_policy, action_values, core.ETA)
        values[path], posteriors[path] = value, posterior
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
        actor_bars[path] = old_objective.actor_pullback(node, posteriors[path], value_bars[path])
        preference_bars[path] = np.zeros((n, 8))
        if len(path) < 2:
            for action in (1, 2):
                child_bar, features_bar = driver.pullback(steps[path, action], action_bars[:, action])
                preference_bars[path] += features_bar
                for column, sign in enumerate((-1, 1)):
                    value_bars[path+((action, sign),)] += child_bar[:, column]
    mass = sum(weight.sum() for weight in weights.values())
    if any(np.any(weight <= 0) for weight in weights.values()) or not np.isfinite(mass) or mass > 1+3e-13:
        raise FloatingPointError("positive contraction credits were lost")
    metrics = {"profile": core.PROFILE, "root_recursive_utility": float(root[0]),
        "mean_context_recursive_utility": float(context_value.mean()), **flat_metrics(tree, leaves),
        "contexts": n, "physical_state_nodes": 21, "physical_edges": 20,
        "target_atoms": tree.target_law.probabilities.shape[1], "law_content_sha256": tree.target_law.content_digest,
        "law_source_id": tree.target_law.law_source_id, "law_contract": tree.target_law.contract,
        "visible_collisions_merged": collisions, "terminal_derivative_mass": float(mass),
        "maximum_abs_z": float(max(np.max(np.abs(s.z)) for s in steps.values())),
        "maximum_implicit_residual": float(max(np.max(np.abs(s.residual)) for s in steps.values())),
        "realized_target_used": False, "declared_law_is_a_learned_real_posterior": False,
        "external_preference_or_law_parameters_trained": False,
        "law_provider": "exogenous declared law; no learned posterior inference cost/speed claim",
        "physical_tariff": "abstract units, not measured MAC/FLOPs/latency"}
    return Objective(tree, float(-root[0]), leaves, values, posteriors, steps,
                     value_bars, actor_bars, preference_bars, weights, metrics)


def static_bypass_candidates(tree, objective):
    if getattr(tree, "profile", None) != core.PROFILE or objective.tree is not tree:
        raise ValueError("the exact conditional physical tree is required")
    n, result = len(tree.observed), []
    for route in old_objective.STATIC_ROUTES:
        values = {}
        for path in sorted(tree.nodes, key=len, reverse=True):
            if len(path) > len(route) or tuple(edge[0] for edge in path) != route[:len(path)]:
                continue
            if len(path) == len(route):
                values[path] = objective.leaves[path].value-2*core.PRICE
            else:
                action = route[len(path)]
                children, _ = old_objective.checked_pair(tree, values, path, action)
                values[path] = driver.implicit_pair(children, tree.nodes[path].readout).value-16*core.PRICE
        root, _, _ = kernel.entropic(np.full((1, n), -np.log(n)),
                                     (values[()]-core.PRICE)[None, :], core.ETA)
        scores = np.stack([objective.leaves[path].log_moment
            +core.ETA*core.PRICE*(3+16*len(route))-len(route)*np.log(2.)
            for path in tree.nodes if len(path) == len(route) and tuple(e[0] for e in path) == route], axis=1)
        maximum = scores.max()
        flat_root = -(maximum+np.log(np.exp(scores-maximum).sum()/n))/core.ETA
        result.append({"candidate_id": "static_Emit" if not route else
            "static_"+"".join("AB"[a-1] for a in route), "route": list(route),
            "recursive_utility": float(root[0]), "physical_flat_root_ce_eta4": float(flat_root),
            "work": 3+16*len(route), "controller_calls": 0,
            "innovation_leaves": 2**len(route), "selection_performed": False})
    return result
