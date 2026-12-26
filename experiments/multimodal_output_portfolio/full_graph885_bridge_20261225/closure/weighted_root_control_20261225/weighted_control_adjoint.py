"""Full mixed-objective VJP: actor, innovation law, preferences and targets."""
import numpy as np
import weighted_control_core as core
from weighted_control_dependencies import adapter, kernel, model, original_actor_pullback, q, target_law, terminal
from weighted_control_objective import evaluate

ABLATIONS = ("complete", "omit_actor_score", "omit_actor_state", "omit_preference_state",
             "omit_visible_kernel_state", "omit_child_carry", "omit_initial_deposition",
             "omit_law_input")


def gradients(tree, objective, provider, *, ablation="complete"):
    if (tree.profile != core.PROFILE or objective.tree is not tree or ablation not in ABLATIONS
            or type(provider) is not target_law.FrozenAffineLawMap):
        raise ValueError("the exact new tree, objective and frozen target map are required")
    if provider.bind(tree.observed).content_digest != objective.law.content_digest:
        raise ValueError("the conditional law belongs to another frozen provider")
    p, n = tree.parameters, len(tree.observed)
    value_bars = {path: np.zeros(n) for path in tree.nodes}
    value_bars[()] = -objective.context_posterior.copy()
    actor_bars, signal_bars, state_bars, terminal_weights = {}, {}, {}, {}
    preference_norm = signal_norm = score_norm = 0.
    for path in sorted(tree.nodes, key=len):
        node = tree.nodes[path]
        action_bars = kernel.credit_product(value_bars[path][:, None], objective.action_posteriors[path])
        terminal_weights[path] = -action_bars[:, 0]
        actor_bars[path] = original_actor_pullback(node, objective.action_posteriors[path], value_bars[path])
        if ablation == "omit_actor_score":
            actor_bars[path].fill(0.)
        state_bars[path] = q.zero_cotangent(node.state)
        signal_bars[path] = np.zeros((n, 15))
        score_norm += float(np.sum(actor_bars[path]**2))
        if len(path) < 2:
            for action in (1, 2):
                local = adapter.pullback(objective.implicit_steps[path, action],
                                         action_bars[:, action].tolist())
                preference = adapter.qvi_cotangent(local, node.state)
                preference_norm += float(np.sum(preference.boundary**2))
                if ablation != "omit_preference_state":
                    for destination, incoming in zip(state_bars[path].arrays(), preference.arrays()):
                        destination += incoming
                if any(value is None for value in local.probability_plus):
                    raise ValueError("the bounded innovation law has an absent branch")
                signal_input = tree.visible_kernel.pullback(node.signals[action],
                                                            np.array(local.probability_plus))
                signal_norm += float(np.sum(signal_input**2))
                if ablation != "omit_visible_kernel_state":
                    signal_bars[path] += signal_input
                for column, sign in enumerate((-1, 1)):
                    value_bars[path+((action, sign),)] += np.array([row[column] for row in local.children])
    terminal_mass = sum(float(w.sum()) for w in terminal_weights.values())
    if (any(np.any(w <= 0) for w in terminal_weights.values()) or terminal_mass > 1+3e-13
            or not np.isfinite(terminal_mass)):
        raise FloatingPointError("positive contraction loss credit was lost")
    result = {key: np.zeros_like(value) for key, value in p.items()}
    xbar, observed_bar = np.zeros_like(tree.encoded), np.zeros_like(tree.observed)
    actor_state_norm = 0.
    for path in sorted(tree.nodes, key=len, reverse=True):
        node = tree.nodes[path]
        output_bar, copy_bar, law_bar, support_bar = terminal.pullback(
            objective.leaves[path], terminal_weights[path])
        result["head_w"] += node.readout.T @ output_bar
        result["head_b"] += output_bar.sum(axis=0)
        feature_bar = output_bar @ p["head_w"].T
        observed_bar += copy_bar
        if ablation != "omit_law_input":
            observed_bar += provider.pullback(tree.observed, objective.law, law_bar, support_bar)
        actor_bar = actor_bars[path]
        result["actor_w"] += node.actor_features.T @ actor_bar
        result["actor_b"] += actor_bar.sum(axis=0)
        actor_input = actor_bar @ p["actor_w"].T
        actor_state_norm += float(np.sum(actor_input[:, :13]**2))
        if ablation == "omit_actor_state":
            actor_input.fill(0.)
        visible_input = actor_input+signal_bars[path]
        feature_bar += visible_input[:, :8]
        xbar += visible_input[:, 8:13]
        state_bars[path].boundary += feature_bar*2/q.SPAN
    edges = 0
    for path in sorted(tree.nodes, key=len, reverse=True):
        if not path:
            continue
        parent, (action, sign) = path[:-1], path[-1]
        trace = tree.nodes[parent].segments[action, sign]
        body, inputs, carry = q.pullback(trace, np.zeros((core.TICKS+1, n, 8)),
                                         terminal=state_bars[path])
        result["body"] += body
        held_bar = inputs.sum(axis=0)
        xbar += held_bar
        slope = core.OFFSET*model.tanh_derivative(p["driver_raw"][action-1]+sign*core.DELTA)
        result["driver_raw"][action-1] += kernel.credit_product(held_bar.sum(axis=0), slope)
        if ablation != "omit_child_carry":
            for destination, incoming in zip(state_bars[parent].arrays(), carry.arrays()):
                destination += incoming
        edges += 1
    initial_bar = state_bars[()].copy()
    initial_mass_gradient_norm = float(np.linalg.norm(initial_bar.active))
    if ablation == "omit_initial_deposition":
        initial_bar.active.fill(0.)
    body, inputs, adapter_bar = q.initial_pullback(p["body"], tree.encoded, p["adapter"],
                                                 tree.nodes[()].state, initial_bar)
    result["body"] += body
    result["adapter"] += adapter_bar
    raw_bar = kernel.credit_product(xbar+inputs, model.tanh_derivative(tree.encoder_raw))
    result["encoder_w"] += tree.centered.T @ raw_bar
    result["encoder_b"] += raw_bar.sum(axis=0)
    observed_bar += raw_bar @ p["encoder_w"].T
    observed_bar[:, core.MISSING] = 0.
    if not all(np.isfinite(value).all() for value in (*result.values(), observed_bar)):
        raise FloatingPointError("nonfinite complete weighted-control adjoint")
    return result, observed_bar, {"ablation": ablation, "edge_reverse_sweeps": edges,
        "initial_reverse_sweeps": 1, "terminal_loss_credit_mass": terminal_mass,
        "actor_score_norm": float(np.sqrt(score_norm)),
        "actor_input_norm": float(np.sqrt(actor_state_norm)),
        "preference_state_norm": float(np.sqrt(preference_norm)),
        "visible_kernel_input_norm": float(np.sqrt(signal_norm)),
        "initial_active_cotangent_norm": initial_mass_gradient_norm,
        "optimized_parameter_blocks": tuple(result),
        "visible_kernel_or_target_law_weights_optimized": False}


def loss_and_grad(parameters, observed, mean, visible_kernel, provider, *, ablation="complete"):
    if type(provider) is not target_law.FrozenAffineLawMap:
        raise ValueError("the fixed synthetic conditional law map must be explicit")
    tree = core.forward(parameters, observed, mean, visible_kernel)
    objective = evaluate(tree, provider.bind(observed))
    gradient, input_bar, diagnostics = gradients(tree, objective, provider, ablation=ablation)
    return objective.loss, gradient, input_bar, {**objective.metrics, **diagnostics}
