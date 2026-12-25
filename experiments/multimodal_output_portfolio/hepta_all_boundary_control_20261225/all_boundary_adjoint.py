"""Exact all8 shared-tree root-CE pullback through the frozen real QVI."""
import numpy as np

import all_boundary_core as core
from base_dependencies import model, q


def gradients(tree, objective, *, ablation="complete"):
    if tree.profile != core.PROFILE or ablation not in (
            "complete", "omit_score", "omit_actor_state", "omit_lower_readout"):
        raise ValueError("wrong tree profile or undeclared qualification ablation")
    p, n = tree.parameters, len(tree.observed)
    result = {k: np.zeros_like(v) for k, v in p.items()}
    xbar, feature_bars, visited = np.zeros_like(tree.encoded), {}, {}
    score_norm, actor_norm, lower_norm = 0., 0., 0.
    order = sorted(tree.nodes, key=len, reverse=True)
    d = -np.expm1(-core.ETA*.5)
    for path in order:
        node, leaf, weight = tree.nodes[path], objective.leaves[path], objective.weights[path]
        centered_token = -leaf["probabilities"].copy()
        centered_token[np.arange(n), objective.labels] += 1.
        token_bar = (-weight*d*leaf["py"]/(core.ETA*leaf["conditional"]))[:, None]*centered_token
        image_bar = weight[:, None]*leaf["difference"]/64*q.sigmoid_derivative(node.outputs[:, 10:])
        output_bar = np.concatenate((token_bar, image_bar), axis=1)
        result["head_w"] += node.readout.T @ output_bar
        result["head_b"] += output_bar.sum(axis=0)
        feature_bar = output_bar @ p["head_w"].T
        mass = np.zeros((n, 3))
        mass[:, 0] = weight
        for action in node.segments:
            mass[:, action] = visited[path+(action,)]
        visited[path] = mass.sum(axis=1)
        actor_bar = (mass-node.policy*visited[path][:, None])/core.ETA
        if ablation == "omit_score":
            actor_bar.fill(0.)
        result["actor_w"] += node.actor_features.T @ actor_bar
        result["actor_b"] += actor_bar.sum(axis=0)
        actor_input_bar = actor_bar @ p["actor_w"].T
        if ablation == "omit_actor_state":
            actor_input_bar.fill(0.)
        feature_bar += actor_input_bar[:, :8]
        xbar += actor_input_bar[:, 8:13]
        score_norm += float(np.sum(actor_bar**2))
        actor_norm += float(np.sum(actor_input_bar[:, :13]**2))
        lower_norm += float(np.sum(feature_bar[:, :4]**2))
        if ablation == "omit_lower_readout":
            feature_bar[:, :4] = 0.
        feature_bars[path] = feature_bar
    state_bars = {path: q.zero_cotangent(node.state) for path, node in tree.nodes.items()}
    edge_count = 0
    for path in order:
        state_bar = state_bars[path]
        # All8 current coordinates. No upper4 average or history cotangent.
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
    raw_bar = (xbar+initial_input)*model.tanh_derivative(tree.encoder_raw)
    result["encoder_w"] = tree.centered.T @ raw_bar
    result["encoder_b"] = raw_bar.sum(axis=0)
    observed_bar = raw_bar @ p["encoder_w"].T
    observed_bar[:, core.VISIBLE] += visited[()][:, None]*objective.visible_difference/64
    observed_bar[:, core.MISSING] = 0.
    if any(not np.isfinite(v).all() for v in (*result.values(), observed_bar)):
        raise FloatingPointError("nonfinite all-boundary full-tree adjoint")
    return result, observed_bar, {"profile": core.PROFILE, "edge_reverse_sweeps": edge_count,
        "initial_reverse_sweeps": 1, "actor_score_norm": float(np.sqrt(score_norm)),
        "actor_input_norm": float(np.sqrt(actor_norm)), "lower_readout_cotangent_norm": float(np.sqrt(lower_norm)),
        "ablation": ablation}


def loss_and_grad(parameters, observed, labels, targets, mean, *, ablation="complete"):
    tree = core.forward(parameters, observed, mean)
    objective = core.evaluate(tree, labels, targets)
    gradient, input_bar, diagnostics = gradients(tree, objective, ablation=ablation)
    return objective.loss, gradient, input_bar, {**objective.metrics, **diagnostics}
