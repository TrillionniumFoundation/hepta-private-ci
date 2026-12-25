"""Exact shared-tree root-CE gradient, reusing the frozen full-state QVI VJP."""
import numpy as np
import controlled_qvi as model
from controlled_objective import evaluate
from physics import q


def gradients(tree, objective, *, ablation="complete"):
    """Omission modes are deliberately incorrect qualification controls."""
    if ablation not in ("complete", "omit_score", "omit_actor_state"):
        raise ValueError("unknown adjoint qualification mode")
    p, n = tree.parameters, len(tree.observed)
    result = {name: np.zeros_like(value) for name, value in p.items()}
    xbar = np.zeros_like(tree.encoded)
    feature_bars, visited = {}, {}
    score_norm, actor_feature_norm, decoder_feature_norm = 0., 0., 0.
    reverse_order = sorted(tree.nodes, key=len, reverse=True)
    d = -np.expm1(-model.ETA*.5)
    for path in reverse_order:
        node, leaf = tree.nodes[path], objective.leaves[path]
        weight = objective.weights[path]
        centered = -leaf["probabilities"].copy()
        centered[np.arange(n), objective.labels] += 1
        token_bar = (-weight*d*leaf["py"]/(model.ETA*leaf["conditional"]))[:, None]*centered
        image_bar = (weight[:, None]*leaf["difference"]/64
                     *q.sigmoid_derivative(node.outputs[:, 10:]))
        output_bar = np.concatenate((token_bar, image_bar), axis=1)
        result["head_w"] += node.readout.T @ output_bar
        result["head_b"] += output_bar.sum(axis=0)
        feature_bar = output_bar @ p["head_w"].T
        decoder_feature_norm += float(np.sum(feature_bar**2))
        action_mass = np.zeros((n, 3))
        action_mass[:, 0] = weight
        for action in node.segments:
            action_mass[:, action] = visited[path+(action,)]
        visited[path] = action_mass.sum(axis=1)
        actor_bar = (action_mass-node.policy*visited[path][:, None])/model.ETA
        if ablation == "omit_score":
            actor_bar.fill(0.)
        score_norm += float(np.sum(actor_bar**2))
        result["actor_w"] += node.actor_features.T @ actor_bar
        result["actor_b"] += actor_bar.sum(axis=0)
        actor_input_bar = actor_bar @ p["actor_w"].T
        if ablation == "omit_actor_state":
            actor_input_bar.fill(0.)
        actor_feature_norm += float(np.sum(actor_input_bar[:, :13]**2))
        feature_bar += actor_input_bar[:, :8]
        xbar += actor_input_bar[:, 8:13]
        feature_bars[path] = feature_bar
    state_bars = {path: q.zero_cotangent(node.state) for path, node in tree.nodes.items()}
    cumulative_bars = {path: np.zeros_like(node.cumulative) for path, node in tree.nodes.items()}
    edge_sweeps = 0
    for path in reverse_order:
        generation = len(path)
        feature_bar, state_bar = feature_bars[path], state_bars[path]
        state_bar.boundary[:, 4:] += feature_bar[:, 4:]*2/q.SPAN
        if generation == 0:
            state_bar.boundary[:, 4:] += feature_bar[:, :4]*2/q.SPAN
            continue
        cumulative_bars[path] += feature_bar[:, :4]/(model.TICKS*generation)
        parent, action = path[:-1], path[-1]
        segment = tree.nodes[parent].segments[action]
        boundary_bar = np.zeros((model.TICKS+1, n, 8))
        boundary_bar[1:, :, 4:] = cumulative_bars[path][None, :, :]*2/q.SPAN
        body_bar, inputs_bar, previous_bar = q.pullback(segment, boundary_bar, terminal=state_bar)
        edge_sweeps += 1
        result["body"] += body_bar
        driver_bar = inputs_bar.sum(axis=0)
        xbar += driver_bar
        slope = model.OFFSET*model.tanh_derivative(p["driver_raw"][action-1])
        result["driver_raw"][action-1] += driver_bar.sum(axis=0)*slope
        for destination, incoming in zip(state_bars[parent].arrays(), previous_bar.arrays()):
            destination += incoming
        cumulative_bars[parent] += cumulative_bars[path]
    initial_body, initial_input, initial_adapter = q.initial_pullback(
        p["body"], tree.encoded, p["adapter"], tree.nodes[()].state, state_bars[()])
    result["body"] += initial_body
    result["adapter"] += initial_adapter
    xbar += initial_input
    encoder_bar = xbar*model.tanh_derivative(tree.encoder_raw)
    result["encoder_w"] = tree.centered.T @ encoder_bar
    result["encoder_b"] = encoder_bar.sum(axis=0)
    input_bar = encoder_bar @ p["encoder_w"].T
    input_bar[:, model.VISIBLE] += visited[()][:, None]*objective.visible_difference/64
    input_bar[:, model.MISSING] = 0.  # The observation mask is fixed.
    if any(not np.isfinite(v).all() for v in (*result.values(), input_bar)):
        raise FloatingPointError("nonfinite complete tree adjoint")
    diagnostics = {"edge_reverse_sweeps": edge_sweeps, "initial_reverse_sweeps": 1,
                   "actor_score_norm": float(np.sqrt(score_norm)),
                   "actor_input_norm": float(np.sqrt(actor_feature_norm)),
                   "decoder_readout_norm": float(np.sqrt(decoder_feature_norm)),
                   "ablation": ablation}
    return result, input_bar, diagnostics


def loss_and_grad(parameters, observed, labels, targets, mean, *, ablation="complete"):
    tree = model.forward(parameters, observed, mean)
    objective = evaluate(tree, labels, targets)
    gradient, input_bar, diagnostics = gradients(tree, objective, ablation=ablation)
    return objective.loss, gradient, input_bar, {**objective.metrics, **diagnostics}


def gradient_step(parameters, gradient, step_size):
    """New restricted optimizer profile: freeze base initial bias, not its VJP.

    All other stored parameters use [-16,16] boxes. This is not asserted to be
    the same bounded parameter family as jointly moving the two redundant
    initial biases. A caller must evaluate the candidate's actual tree loss.
    """
    if not np.isfinite(step_size) or step_size <= 0 or set(parameters) != set(gradient):
        raise ValueError("invalid gradient-step contract")
    result = {name: np.clip(value-step_size*gradient[name], -16., 16.)
              for name, value in parameters.items()}
    result["body"][68:76] = parameters["body"][68:76]
    if any(not np.isfinite(v).all() for v in result.values()):
        raise FloatingPointError("nonfinite projected update")
    return result
