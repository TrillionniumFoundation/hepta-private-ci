"""VJP of external_loss=-physical CE; no weighted implicit preferences."""
import numpy as np
from external_objective import ExternalObjective

ABLATIONS = ("complete", "omit_actor_score", "omit_actor_state",
             "omit_visible_kernel_state", "omit_child_carry",
             "omit_initial_deposition", "omit_law_input")

def gradients(reference, tree, objective, provider, *, ablation="complete"):
    core, dep = reference.core, reference.dep
    q, model, kernel, terminal = dep.q, dep.model, dep.kernel, dep.terminal
    if (type(objective) is not ExternalObjective or objective.tree is not tree
            or tree.profile != core.PROFILE or ablation not in ABLATIONS
            or type(provider) is not dep.target_law.FrozenAffineLawMap):
        raise ValueError("Exact external objective, tree and target provider required")
    if provider.bind(tree.observed).content_digest != objective.law.content_digest:
        raise ValueError("The frozen target law belongs to a different input/provider")
    p, n = tree.parameters, len(tree.observed)
    state_bars = {h: q.zero_cotangent(node.state) for h,node in tree.nodes.items()}
    actor_bars, signal_bars = {}, {}
    score_norm = signal_norm = 0.
    for h,node in tree.nodes.items():
        actor_bar = np.zeros((n,3))
        signal_input = np.zeros((n,15))
        if len(h) < 2:
            ratio = objective.action_weights[h]/node.policy
            centered = ratio-kernel.credit_product(node.soft_policy,ratio).sum(axis=1,keepdims=True)
            actor_bar = kernel.credit_product(
                kernel.credit_product(node.soft_policy,centered),core.ACTION_INTERIOR/core.ETA)
            for action in (1,2):
                prob = node.signals[action].probability_plus
                plus = objective.subtree_weights[h+((action,1),)]
                minus = objective.subtree_weights[h+((action,-1),)]
                prob_bar = kernel.credit_product(plus/prob-minus/(1-prob),1/core.ETA)
                local = tree.visible_kernel.pullback(node.signals[action],prob_bar)
                signal_norm += float(np.sum(local**2))
                if ablation != "omit_visible_kernel_state":signal_input += local
        score_norm += float(np.sum(actor_bar**2))
        if ablation == "omit_actor_score":actor_bar.fill(0.)
        actor_bars[h],signal_bars[h] = actor_bar,signal_input
    result = {key:np.zeros_like(value) for key,value in p.items()}
    xbar, observed_bar = np.zeros_like(tree.encoded),np.zeros_like(tree.observed)
    actor_input_norm = 0.
    own = {h:objective.terminal_weights[:,j] for j,h in enumerate(objective.paths)}
    for h in sorted(tree.nodes,key=len,reverse=True):
        node = tree.nodes[h]
        output_bar,copy_bar,law_bar,support_bar = terminal.pullback(objective.leaves[h],own[h])
        result["head_w"] += node.readout.T @ output_bar
        result["head_b"] += output_bar.sum(axis=0)
        feature_bar = output_bar @ p["head_w"].T
        observed_bar += copy_bar
        if ablation != "omit_law_input":
            observed_bar += provider.pullback(tree.observed,objective.law,law_bar,support_bar)
        actor_bar = actor_bars[h]
        result["actor_w"] += node.actor_features.T @ actor_bar
        result["actor_b"] += actor_bar.sum(axis=0)
        actor_input = actor_bar @ p["actor_w"].T
        actor_input_norm += float(np.sum(actor_input[:,:13]**2))
        if ablation == "omit_actor_state":actor_input.fill(0.)
        visible_input = actor_input+signal_bars[h]
        feature_bar += visible_input[:,:8]
        xbar += visible_input[:,8:13]
        state_bars[h].boundary += kernel.credit_product(feature_bar,2/q.SPAN)
    edges = 0
    for h in sorted(tree.nodes,key=len,reverse=True):
        if not h:continue
        parent,(action,sign) = h[:-1],h[-1]
        trace = tree.nodes[parent].segments[action,sign]
        body,inputs,carry = q.pullback(trace,np.zeros((core.TICKS+1,n,8)),
                                       terminal=state_bars[h])
        result["body"] += body
        held_bar = inputs.sum(axis=0)
        xbar += held_bar
        slope = core.OFFSET*model.tanh_derivative(p["driver_raw"][action-1]+sign*core.DELTA)
        result["driver_raw"][action-1] += kernel.credit_product(held_bar.sum(axis=0),slope)
        if ablation != "omit_child_carry":
            for destination,incoming in zip(state_bars[parent].arrays(),carry.arrays()):
                destination += incoming
        edges += 1
    initial_bar = state_bars[()].copy()
    initial_mass_norm = float(np.linalg.norm(initial_bar.active))
    if ablation == "omit_initial_deposition":initial_bar.active.fill(0.)
    body,inputs,adapter_bar = q.initial_pullback(p["body"],tree.encoded,p["adapter"],
                                                tree.nodes[()].state,initial_bar)
    result["body"] += body
    result["adapter"] += adapter_bar
    raw_bar = kernel.credit_product(xbar+inputs,model.tanh_derivative(tree.encoder_raw))
    result["encoder_w"] += tree.centered.T @ raw_bar
    result["encoder_b"] += raw_bar.sum(axis=0)
    observed_bar += raw_bar @ p["encoder_w"].T
    observed_bar[:,core.MISSING] = 0.
    if not all(np.isfinite(a).all() for a in (*result.values(),observed_bar)):
        raise FloatingPointError("Nonfinite complete external-risk adjoint")
    return result,observed_bar,{"ablation":ablation,"edge_reverse_sweeps":edges,
        "initial_reverse_sweeps":1,"terminal_loss_credit_mass":float(objective.terminal_weights.sum()),
        "actor_score_norm":float(np.sqrt(score_norm)),
        "actor_input_norm":float(np.sqrt(actor_input_norm)),
        "visible_kernel_input_norm":float(np.sqrt(signal_norm)),
        "initial_active_cotangent_norm":initial_mass_norm,
        "direct_preference_state_cotangent":0.,
        "optimized_parameter_blocks":tuple(result),
        "visible_kernel_or_target_law_weights_optimized":False}
