"""Nodewise recursive adjoint assembled over the frozen complete QVI pullback."""
import numpy as np

from dependencies import core, model, q
import recursive_objective as utility
from recursive_kernel import credit_product


def gradients(tree, objective, *, ablation="complete"):
    if (tree.profile != core.PROFILE or objective.tree is not tree
            or objective.profile not in utility.TEMPERATURES
            or ablation not in ("complete", "omit_score", "omit_actor_state", "wrong_uniform_score")):
        raise ValueError("wrong graph/utility profile or undeclared adjoint ablation")
    p, n = tree.parameters, len(tree.observed)
    result = {k: np.zeros_like(v) for k, v in p.items()}
    xbar, feature_bars = np.zeros_like(tree.encoded), {}
    score_norm, actor_norm = 0., 0.
    order = sorted(tree.nodes, key=len, reverse=True)
    d = -np.expm1(-core.ETA*.5)
    for path in order:
        node, leaf, weight = tree.nodes[path], objective.leaves[path], objective.weights[path]
        centered_token = -leaf["probabilities"].copy()
        centered_token[np.arange(n), objective.labels] += 1.
        token_factor = credit_product(-weight, d*leaf["py"]/(core.ETA*leaf["conditional"]))
        token_bar = credit_product(token_factor[:, None], centered_token)
        image_factor = credit_product(weight[:, None], leaf["difference"]/64)
        image_bar = credit_product(image_factor, q.sigmoid_derivative(node.outputs[:, 10:]))
        output_bar = np.concatenate((token_bar, image_bar), axis=1)
        result["head_w"] += node.readout.T @ output_bar
        result["head_b"] += output_bar.sum(axis=0)
        feature_bar = output_bar @ p["head_w"].T
        actor_bar = objective.actor_bars[path].copy()
        if ablation == "omit_score":
            actor_bar.fill(0.)
        elif ablation == "wrong_uniform_score":
            actor_bar *= utility.TEMPERATURES[objective.profile][len(path)]/core.ETA
        result["actor_w"] += node.actor_features.T @ actor_bar
        result["actor_b"] += actor_bar.sum(axis=0)
        actor_input_bar = actor_bar @ p["actor_w"].T
        if ablation == "omit_actor_state":
            actor_input_bar.fill(0.)
        feature_bar += actor_input_bar[:, :8]
        xbar += actor_input_bar[:, 8:13]
        score_norm += float(np.sum(actor_bar**2))
        actor_norm += float(np.sum(actor_input_bar[:, :13]**2))
        feature_bars[path] = feature_bar
    state_bars = {path: q.zero_cotangent(node.state) for path, node in tree.nodes.items()}
    edge_count = 0
    for path in order:
        state_bar = state_bars[path]
        state_bar.boundary += feature_bars[path]*2/q.SPAN
        if not path:
            continue
        parent, action = path[:-1], path[-1]
        segment = tree.nodes[parent].segments[action]
        boundary_bars = np.zeros((core.TICKS+1, n, 8))
        body_bar, input_bar, previous = q.pullback(segment, boundary_bars, terminal=state_bar)
        result["body"] += body_bar
        edge_count += 1
        driver_bar = input_bar.sum(axis=0)
        xbar += driver_bar
        result["driver_raw"][action-1] += (driver_bar.sum(axis=0)*core.OFFSET
                                          *model.tanh_derivative(p["driver_raw"][action-1]))
        for destination, incoming in zip(state_bars[parent].arrays(), previous.arrays()):
            destination += incoming
    base_bar, initial_input, adapter_bar = q.initial_pullback(
        p["body"], tree.encoded, p["adapter"], tree.nodes[()].state, state_bars[()])
    result["body"] += base_bar
    result["adapter"] += adapter_bar
    raw_bar = credit_product(xbar+initial_input, model.tanh_derivative(tree.encoder_raw))
    result["encoder_w"] = tree.centered.T @ raw_bar
    result["encoder_b"] = raw_bar.sum(axis=0)
    observed_bar = raw_bar @ p["encoder_w"].T
    terminal_context_credit = sum(objective.weights.values())
    observed_bar[:, core.VISIBLE] += credit_product(terminal_context_credit[:, None],
                                                     objective.visible_difference/64)
    observed_bar[:, core.MISSING] = 0.
    if any(not np.isfinite(v).all() for v in (*result.values(), observed_bar)):
        raise FloatingPointError("nonfinite full recursive QVI adjoint")
    return result, observed_bar, {"utility_profile": objective.profile,
        "edge_reverse_sweeps": edge_count, "initial_reverse_sweeps": 1,
        "actor_score_norm": float(np.sqrt(score_norm)),
        "actor_input_norm": float(np.sqrt(actor_norm)), "ablation": ablation}


def loss_and_grad(parameters, observed, labels, targets, mean, *,
                  profile=utility.PROFILE, ablation="complete"):
    tree = core.forward(parameters, observed, mean)
    objective = utility.evaluate(tree, labels, targets, profile=profile)
    gradient, input_bar, diagnostics = gradients(tree, objective, ablation=ablation)
    return objective.loss, gradient, input_bar, {**objective.metrics, **diagnostics}
