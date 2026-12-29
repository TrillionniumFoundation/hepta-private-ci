"""Predeclared independent directions, uniform regression and omitted-chain witnesses."""
import hashlib
import numpy as np

from dependencies import core, fixture, uniform_adjoint
import recursive_adjoint as adjoint
import recursive_objective as utility


STEPS = (2e-5, 1e-5)
TOLERANCE = 2e-8


def loss(parameters, observed, labels, targets, mean):
    return utility.evaluate(core.forward(parameters, observed, mean), labels, targets).loss


def directional(parameters, direction, gradient, observed, labels, targets, mean, name):
    analytic = fixture.contraction(gradient, direction)
    rows = []
    for h in STEPS:
        low = loss(fixture.perturb(parameters, direction, -h), observed, labels, targets, mean)
        high = loss(fixture.perturb(parameters, direction, h), observed, labels, targets, mean)
        numeric = (high-low)/(2*h)
        error = abs(analytic-numeric)/(1+abs(analytic)+abs(numeric))
        rows.append({"name": name, "step": h, "analytic": analytic,
                     "numeric": numeric, "scaled_error": error})
    if max(row["scaled_error"] for row in rows) >= TOLERANCE:
        raise AssertionError("recursive full-gradient direction failed: "+name)
    return rows


def input_directions(parameters, observed, labels, targets, mean, direction, name):
    _, _, input_bar, _ = adjoint.loss_and_grad(parameters, observed, labels, targets, mean)
    analytic = float(np.sum(input_bar*direction))
    rows = []
    for h in STEPS:
        numeric = (loss(parameters, observed+h*direction, labels, targets, mean)
                   -loss(parameters, observed-h*direction, labels, targets, mean))/(2*h)
        rows.append({"name": name, "step": h, "analytic": analytic, "numeric": numeric,
                     "scaled_error": abs(analytic-numeric)/(1+abs(analytic)+abs(numeric))})
    if max(row["scaled_error"] for row in rows) >= TOLERANCE:
        raise AssertionError("recursive visible-input direction failed: "+name)
    assert np.all(input_bar[:, core.MISSING] == 0)
    return rows


def complete(parameters, observed, labels, targets, mean, output):
    tree = core.forward(parameters, observed, mean)
    objective = utility.evaluate(tree, labels, targets)
    gradient, input_bar, diagnostics = adjoint.gradients(tree, objective)
    flat = core.evaluate(tree, labels, targets)
    old_gradient, old_input, _ = uniform_adjoint.gradients(tree, flat)
    uniform = utility.evaluate(tree, labels, targets, profile=utility.UNIFORM_PROFILE)
    uniform_gradient, uniform_input, _ = adjoint.gradients(tree, uniform)
    gradient_errors = {k: float(np.max(np.abs(uniform_gradient[k]-old_gradient[k]))) for k in parameters}
    weight_error = max(float(np.max(np.abs(uniform.weights[k]-flat.weights[k]))) for k in tree.nodes)
    input_error = float(np.max(np.abs(uniform_input-old_input)))
    assert abs(uniform.loss-flat.loss) < 2e-13
    assert max(gradient_errors.values()) < 2e-12 and input_error < 2e-12 and weight_error < 2e-13
    assert abs(objective.loss-flat.loss) > 1e-10
    assert diagnostics["edge_reverse_sweeps"] == 6 and diagnostics["initial_reverse_sweeps"] == 1
    rng, rows = np.random.default_rng(202612291), []
    for name in parameters:
        direction = fixture.zero_direction(parameters)
        direction[name] = rng.normal(size=parameters[name].shape)
        rows.extend(directional(parameters, fixture.normalize(direction), gradient,
                                observed, labels, targets, mean, name))
    for name, columns in (("token_decoder", slice(0, 10)), ("image_decoder", slice(10, 42))):
        direction = fixture.zero_direction(parameters)
        direction["head_w"][:, columns] = rng.normal(size=direction["head_w"][:, columns].shape)
        direction["head_b"][columns] = rng.normal(size=direction["head_b"][columns].shape)
        rows.extend(directional(parameters, fixture.normalize(direction), gradient,
                                observed, labels, targets, mean, name))
    direction = fixture.normalize({k: rng.normal(size=v.shape) for k, v in parameters.items()})
    rows.extend(directional(parameters, direction, gradient, observed, labels, targets, mean, "shared_joint"))
    changed_targets = targets.copy()
    changed_targets[:, core.VISIBLE] = 1-observed[:, core.VISIBLE]
    visible_direction = rng.normal(size=observed.shape)
    visible_direction[:, core.MISSING] = 0.
    visible_direction /= np.linalg.norm(visible_direction)
    rows.extend(input_directions(parameters, observed, labels, changed_targets, mean,
                                 visible_direction, "visible_encoder_and_copy"))
    copy_only = {k: v.copy() for k, v in parameters.items()}
    copy_only["encoder_w"].fill(0.)
    rows.extend(input_directions(copy_only, observed, labels, changed_targets, mean,
                                 visible_direction, "copied_visible_path_only"))
    assert len(rows) == 28
    np.savez_compressed(output/"recursive_gradients.npz", **gradient, observed_bar=input_bar)
    np.savez_compressed(output/"uniform_regression_gradients.npz", **uniform_gradient, observed_bar=uniform_input)
    return {"directions": rows, "comparisons": len(rows),
            "maximum_scaled_error": max(row["scaled_error"] for row in rows),
            "uniform_loss_error": abs(uniform.loss-flat.loss), "uniform_gradient_errors": gradient_errors,
            "uniform_input_error": input_error, "uniform_weight_error": weight_error,
            "actual_qvi_recursive_loss": objective.loss, "actual_qvi_flat_loss": flat.loss,
            "actual_qvi_recursive_minus_flat": objective.loss-flat.loss,
            "metrics": objective.metrics, "reverse_accounting": diagnostics}


def omitted_paths(parameters, observed, labels, targets, mean):
    tree = core.forward(parameters, observed, mean)
    objective = utility.evaluate(tree, labels, targets)
    complete_gradient, _, _ = adjoint.gradients(tree, objective)
    records = []
    for name in ("omit_score", "omit_actor_state", "wrong_uniform_score"):
        wrong, _, _ = adjoint.gradients(tree, objective, ablation=name)
        direction = fixture.normalize({k: complete_gradient[k]-wrong[k] for k in parameters})
        checks = directional(parameters, direction, complete_gradient, observed, labels, targets, mean, name)
        wrong_analytic = fixture.contraction(wrong, direction)
        error = min(abs(wrong_analytic-row["numeric"]) for row in checks)
        assert error > 1e-9
        records.append({"ablation": name, "incorrect_analytic": wrong_analytic,
                        "minimum_incorrect_absolute_error": error, "complete_checks": checks})
    # With head_w=0, body/encoder/driver can affect utility only through actor inputs.
    isolated = {k: v.copy() for k, v in parameters.items()}
    isolated["head_w"].fill(0.)
    isolated_tree = core.forward(isolated, observed, mean)
    isolated_objective = utility.evaluate(isolated_tree, labels, targets)
    correct, _, diagnostics = adjoint.gradients(isolated_tree, isolated_objective)
    wrong, _, _ = adjoint.gradients(isolated_tree, isolated_objective, ablation="omit_actor_state")
    keys = ("encoder_w", "encoder_b", "body", "adapter", "driver_raw")
    direction = fixture.zero_direction(isolated)
    for key in keys:
        assert np.all(wrong[key] == 0)
        direction[key] = correct[key].copy()
    norm = float(np.sqrt(sum(np.sum(v*v) for v in direction.values())))
    assert norm > 1e-9 and diagnostics["actor_input_norm"] > 0
    checks = directional(isolated, fixture.normalize(direction), correct,
                         observed, labels, targets, mean, "actor_state_only")
    assert min(abs(row["numeric"]) for row in checks) > 1e-9
    return {"negative_controls": records, "actor_state_only_gradient_norm": norm,
            "actor_state_only_checks": checks, "comparisons": 8}


def tree_digest(tree):
    digest = hashlib.sha256()
    for path in sorted(tree.nodes, key=lambda x: (len(x), x)):
        node = tree.nodes[path]
        for value in (*node.state.arrays(), node.actor_features, node.actor_logits,
                      node.log_policy, node.policy, node.outputs, node.log_reach):
            digest.update(np.asarray(value).tobytes())
    return digest.hexdigest()


def target_separation(parameters, observed, labels, targets, mean):
    tree = core.forward(parameters, observed, mean)
    before = tree_digest(tree)
    original = utility.evaluate(tree, labels, targets)
    changed = utility.evaluate(tree, (labels+3) % 10, 1-targets)
    assert tree_digest(tree) == before
    rebuilt = core.forward(parameters, observed, mean)
    assert tree_digest(rebuilt) == before
    try:
        adjoint.gradients(rebuilt, original)
    except ValueError:
        pass
    else:
        raise AssertionError("objective credit was silently reused on another tree object")
    assert abs(original.loss-changed.loss) > 1e-8
    return {"visible_forward_sha256": before, "offline_reward_change": changed.loss-original.loss,
            "forward_unmodified_by_target_evaluation": True, "wrong_tree_object_rejected": True,
            "scope": "same frozen visible input/parameters; targets only enter the offline objective"}
