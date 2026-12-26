"""Complete shared-tree loss VJP through physical noise and frozen preferences."""
import numpy as np
import innovation_core as core
from innovation_dependencies import kernel, model, q
from innovation_objective import evaluate

ABLATIONS = ("complete", "omit_score", "omit_actor_state", "omit_preference_state",
             "omit_child_carry", "wrong_unfloored_score")


def gradients(tree, objective, *, ablation="complete"):
    if tree.profile != core.PROFILE or objective.tree is not tree or ablation not in ABLATIONS:
        raise ValueError("exact physical tree identity and declared gradient profile required")
    p, n = tree.parameters, len(tree.observed)
    result = {k: np.zeros_like(v) for k, v in p.items()}
    xbar, feature_bars = np.zeros_like(tree.encoded), {}
    score_norm, actor_norm, preference_norm = 0., 0., 0.
    terminal_mass = np.zeros(n)
    order = sorted(tree.nodes, key=len, reverse=True)
    d = -np.expm1(-core.ETA*.5)
    for path in order:
        node, leaf, weight = tree.nodes[path], objective.flat.leaves[path], objective.weights[path]
        centered_token = -leaf["probabilities"].copy()
        centered_token[np.arange(n), tree.public_goal.labels] += 1.
        token_factor = -kernel.credit_product(kernel.credit_product(weight, d), leaf["py"])
        token_factor /= core.ETA*leaf["conditional"]
        token_bar = kernel.credit_product(token_factor[:, None], centered_token)
        image_bar = kernel.credit_product(weight[:, None], leaf["difference"]/64)
        image_bar = kernel.credit_product(image_bar, q.sigmoid_derivative(node.outputs[:, 10:]))
        output_bar = np.concatenate((token_bar, image_bar), axis=1)
        result["head_w"] += node.readout.T @ output_bar
        result["head_b"] += output_bar.sum(axis=0)
        feature_bar = output_bar @ p["head_w"].T
        actor_bar = objective.actor_bars[path].copy()
        if ablation == "omit_score":
            actor_bar.fill(0.)
        elif ablation == "wrong_unfloored_score":
            actor_bar = kernel.credit_product(objective.value_bars[path][:, None],
                                              (node.policy-objective.posteriors[path])/core.ETA)
        result["actor_w"] += node.actor_features.T @ actor_bar
        result["actor_b"] += actor_bar.sum(axis=0)
        actor_input_bar = actor_bar @ p["actor_w"].T
        if ablation == "omit_actor_state":
            actor_input_bar.fill(0.)
        feature_bar += actor_input_bar[:, :8]
        xbar += actor_input_bar[:, 8:13]
        preference_bar = objective.preference_bars[path]
        if ablation != "omit_preference_state":
            feature_bar += preference_bar
        score_norm += float(np.sum(actor_bar**2))
        actor_norm += float(np.sum(actor_input_bar[:, :13]**2))
        preference_norm += float(np.sum(preference_bar**2))
        feature_bars[path] = feature_bar
        terminal_mass += weight
    state_bars = {path: q.zero_cotangent(node.state) for path, node in tree.nodes.items()}
    edge_count = 0
    for path in order:
        state_bar = state_bars[path]
        state_bar.boundary += feature_bars[path]*2/q.SPAN
        if not path:
            continue
        parent, edge = path[:-1], path[-1]
        action, sign = edge
        segment = tree.nodes[parent].segments[edge]
        body_bar, input_bar, previous = q.pullback(
            segment, np.zeros((core.TICKS+1, n, 8)), terminal=state_bar)
        result["body"] += body_bar
        edge_count += 1
        driver_bar = input_bar.sum(axis=0)
        xbar += driver_bar
        slope = core.OFFSET*model.tanh_derivative(p["driver_raw"][action-1]+sign*core.DELTA)
        result["driver_raw"][action-1] += kernel.credit_product(driver_bar.sum(axis=0), slope)
        if ablation != "omit_child_carry":
            for destination, incoming in zip(state_bars[parent].arrays(), previous.arrays()):
                destination += incoming
    base_bar, initial_input, adapter_bar = q.initial_pullback(
        p["body"], tree.encoded, p["adapter"], tree.nodes[()].state, state_bars[()])
    result["body"] += base_bar
    result["adapter"] += adapter_bar
    raw_bar = kernel.credit_product(xbar+initial_input, model.tanh_derivative(tree.encoder_raw))
    result["encoder_w"] = tree.centered.T @ raw_bar
    result["encoder_b"] = raw_bar.sum(axis=0)
    observed_bar = raw_bar @ p["encoder_w"].T
    observed_bar[:, core.VISIBLE] += kernel.credit_product(
        terminal_mass[:, None], objective.flat.visible_difference/64)
    observed_bar[:, core.MISSING] = 0.
    if any(not np.isfinite(v).all() for v in (*result.values(), observed_bar)):
        raise FloatingPointError("nonfinite innovation full-tree adjoint")
    return result, observed_bar, {"profile": core.PROFILE, "edge_reverse_sweeps": edge_count,
        "initial_reverse_sweeps": 1, "actor_score_norm": float(np.sqrt(score_norm)),
        "actor_input_norm": float(np.sqrt(actor_norm)),
        "preference_input_norm": float(np.sqrt(preference_norm)),
        "terminal_credit_mass": float(terminal_mass.sum()), "ablation": ablation}


def loss_and_grad(parameters, observed, mean, public_goal, *, ablation="complete"):
    tree = core.forward(parameters, observed, mean, public_goal)
    objective = evaluate(tree)
    gradient, input_bar, diagnostics = gradients(tree, objective, ablation=ablation)
    return objective.loss, gradient, input_bar, {**objective.metrics, **diagnostics}
