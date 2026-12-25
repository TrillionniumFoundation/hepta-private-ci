"""Fixed-anchor Emit3 input VJP; root reuse creates no new physical forward."""
import numpy as np

def input_pullback(reference, anchor, tree, external):
    core, dep = reference.core, reference.dep
    q, model, kernel, terminal = dep.q, dep.model, dep.kernel, dep.terminal
    if external.tree is not tree:
        raise ValueError("The exact same physical tree and terminal law are required")
    anchor.validate(tree.parameters)
    if anchor.provider.bind(tree.observed).content_digest != external.law.content_digest:
        raise ValueError("The fixed baseline target map differs")
    node, p = tree.nodes[()], tree.parameters
    leaf = external.leaves[()]
    score = -core.ETA*leaf.value
    maximum = float(score.max())
    with np.errstate(under="ignore",invalid="ignore"):
        shifted = np.exp(score-maximum)
        weight = shifted/shifted.sum()
    if not np.isfinite(weight).all() or np.any(weight <= 0):
        raise FloatingPointError("Positive baseline context risk credit was lost")
    loss = (maximum+float(np.log(shifted.sum()))-float(np.log(len(weight))))/core.ETA+3*core.PRICE
    output_bar,copy_bar,law_bar,support_bar = terminal.pullback(leaf,weight)
    result = {key:np.zeros_like(value) for key,value in p.items()}
    result["head_w"] = node.readout.T @ output_bar
    result["head_b"] = output_bar.sum(axis=0)
    state_bar = q.zero_cotangent(node.state)
    state_bar.boundary += kernel.credit_product(output_bar @ p["head_w"].T,2/q.SPAN)
    body,xbar,adapter_bar = q.initial_pullback(p["body"],tree.encoded,p["adapter"],
                                              node.state,state_bar)
    result["body"] += body
    result["adapter"] += adapter_bar
    raw_bar = kernel.credit_product(xbar,model.tanh_derivative(tree.encoder_raw))
    result["encoder_w"] += tree.centered.T @ raw_bar
    result["encoder_b"] += raw_bar.sum(axis=0)
    observed_bar = copy_bar+raw_bar @ p["encoder_w"].T
    observed_bar += anchor.provider.pullback(tree.observed,external.law,law_bar,support_bar)
    observed_bar[:,core.MISSING] = 0.
    if (not all(np.isfinite(a).all() for a in (*result.values(),observed_bar))
            or np.any(anchor.restricted_gradient(result) != 0)):
        raise FloatingPointError("Fixed Emit3 must have zero derivative in the 78 free coordinates")
    return float(loss),result,observed_bar,{"initial_reverse_sweeps":1,
        "physical_forward_sweeps":0,"actor_reverse_sweeps":0,
        "parameter_cotangent_owner":"independent fixed anchor, not candidate free parameters",
        "context_risk_credit_mass":float(weight.sum())}

def constraint_input_pullback(reference, anchor, tree, external, *, margin=1e-10):
    if not np.isfinite(margin) or margin < 0:
        raise ValueError("A finite nonnegative fixed margin is required")
    from external_adjoint import gradients
    full,external_input,diagnostics = gradients(reference,tree,external,anchor.provider)
    baseline_loss,baseline_parameters,baseline_input,baseline_diagnostics = input_pullback(
        reference,anchor,tree,external)
    return {"constraint_value":external.loss-baseline_loss+margin,
        "external_loss_parameters":full,"external_loss_input":external_input,
        "constraint_free_gradient":anchor.restricted_gradient(full),
        "constraint_input":external_input-baseline_input,
        "baseline_loss":baseline_loss,"baseline_anchor_parameters":baseline_parameters,
        "baseline_loss_input":baseline_input,"external_diagnostics":diagnostics,
        "baseline_diagnostics":baseline_diagnostics}
