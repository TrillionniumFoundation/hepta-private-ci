"""Fixed-law versus total-input contracts, negatives and visible-law admission."""
import numpy as np
import conditional_core as core
from conditional_adjoint import gradients, total_input_gradient
from conditional_dependencies import fixture, q, risk
from conditional_objective import evaluate
from conditional_terminal import pullback
from conditional_qualification_support import STEPS, check, loss, parameter_direction, rebind, fixed_map
from qualification_full import same_physics
from target_law import JointTargetLaw, FrozenAffineLawMap


def negatives(tree, objective, gradient, input_bar, mean):
    wrong, _, _, _ = gradients(tree, objective, use_prior=True)
    difference = {key: gradient[key]-wrong[key] for key in gradient}
    norm = np.sqrt(sum(np.sum(v*v) for v in difference.values()))
    if norm <= 1e-7:
        raise AssertionError("prior weighting did not expose a nonzero full-generator error")
    direction = fixture.normalize(difference)
    checks = parameter_direction(tree.parameters, tree.observed, mean, tree.target_law,
                                 direction, gradient, "wrong_prior_terminal")
    bad = fixture.contraction(wrong, direction)
    if min(abs(bad-row["central"]) for row in checks) < max(1e-7,
            100*max(abs(row["analytic"]-row["central"]) for row in checks)):
        raise AssertionError("wrong-prior full-root direction is not distinguishable")
    terminal_mass = sum(objective.weights.values())
    root_leaf = objective.leaves[()]
    shared = terminal_mass[:, None]*np.sum(root_leaf.target_posterior[:, :, None]*root_leaf.difference, axis=1)/64
    shared[:, core.MISSING] = 0.
    correct_copy = sum(pullback(objective.leaves[path], weight)[1] for path, weight in objective.weights.items())
    difference_input = shared-correct_copy
    copy_norm = np.linalg.norm(difference_input)
    if copy_norm <= 1e-9:
        raise AssertionError("the general snapshot did not expose per-node copy tilts")
    copy_direction = difference_input/copy_norm
    copy_checks = []
    for h in STEPS:
        plus, minus = tree.observed+h*copy_direction, tree.observed-h*copy_direction
        central = (loss(tree.parameters, plus, mean, rebind(tree.target_law, plus))
                   -loss(tree.parameters, minus, mean, rebind(tree.target_law, minus)))/(2*h)
        row = check(np.sum(input_bar*copy_direction), central, "wrong_shared_visible_copy", h)
        row["wrong_shared_copy_prediction"] = float(np.sum((input_bar+difference_input)*copy_direction))
        if abs(row["wrong_shared_copy_prediction"]-central) < max(1e-9, 50*abs(row["analytic"]-central)):
            raise AssertionError("node-dependent visible-copy negative is not distinguishable")
        copy_checks.append(row)
    return {"prior_instead_of_posterior": {"gradient_difference_norm": float(norm),
        "wrong_prediction": bad, "complete_checks": checks},
        "one_shared_visible_difference": {"input_difference_norm": float(copy_norm), "complete_checks": copy_checks}}


def total_map(parameters, observed, mean, output):
    provider = fixed_map()
    law = provider.bind(observed)
    tree = core.forward(parameters, observed, mean, law)
    objective = evaluate(tree)
    gradient, partial, bars, diagnostics = gradients(tree, objective)
    total = total_input_gradient(tree, provider, partial, bars)
    extra = total-partial
    norm = np.linalg.norm(extra)
    if norm <= 1e-7:
        raise AssertionError("declared input-dependent posterior has no resolvable input VJP")
    rng = np.random.default_rng(2026122593)
    directions = []
    for j in range(2):
        direction = rng.normal(size=observed.shape)
        direction[:, core.MISSING] = 0.
        directions.append((f"total_input_{j}", direction/np.linalg.norm(direction)))
    directions.append(("omitted_external_law_input", extra/norm))
    checks = []
    for name, direction in directions:
        for h in STEPS:
            plus, minus = observed+h*direction, observed-h*direction
            central = (loss(parameters, plus, mean, provider.bind(plus))
                       -loss(parameters, minus, mean, provider.bind(minus)))/(2*h)
            row = check(np.sum(total*direction), central, name, h)
            if name == "omitted_external_law_input":
                row["wrong_partial_only"] = float(np.sum(partial*direction))
                if abs(row["wrong_partial_only"]-central) < max(1e-7, 100*abs(row["analytic"]-central)):
                    raise AssertionError("missing law input chain negative is not distinguishable")
            checks.append(row)
    copy = sum(pullback(objective.leaves[path], weight)[1] for path, weight in objective.weights.items())
    support = bars.images[:, :, core.VISIBLE].sum(axis=1)
    cancellation = np.max(np.abs(copy[:, core.VISIBLE]+support))
    if cancellation != 0 or diagnostics["copy_input_norm"] != 0:
        raise AssertionError("actual copied visible target pixels do not match the completion-law contract")
    np.savez_compressed(output/"frozen_map_gradient.npz", **gradient, partial_input=partial,
                        total_input=total, law_logits=bars.logits, support_images=bars.images,
                        map_weight=provider.weight, map_bias=provider.bias,
                        map_labels=provider.labels, map_templates=provider.missing_templates)
    return tree, objective, bars, partial, {"directions": checks, "central_comparisons": 6,
        "law_map_input_cotangent_norm": float(norm), "visible_copy_support_sum_max_abs": float(cancellation),
        "each_visible_error_is_zero_in_this_completion_contract": True,
        "law_map_source_id": provider.source_id, "metrics": objective.metrics,
        "fixed_map_was_not_fitted_to_any_realized_target": True}


def information_and_transfer(tree, objective, gradient, input_bar, mean, map_tree, map_bars, map_partial):
    law = tree.target_law
    permutation = [2, 0, 1]
    permuted = JointTargetLaw.bind(tree.observed, law.probabilities[:, permutation], law.labels[:, permutation],
                                   law.images[:, permutation], source_id=law.law_source_id)
    alternative = core.forward(tree.parameters, tree.observed, mean, permuted)
    other = evaluate(alternative)
    other_gradient, other_input, _, _ = gradients(alternative, other)
    permutation_error = max(abs(objective.loss-other.loss), np.max(np.abs(input_bar-other_input)),
                           *(np.max(np.abs(gradient[key]-other_gradient[key])) for key in gradient))
    if permutation_error > 3e-12:
        raise AssertionError("joint atom reordering changed value or derivatives")
    changed = JointTargetLaw.bind(tree.observed, law.probabilities, np.zeros_like(law.labels),
                                  np.full_like(law.images, .99), source_id=law.law_source_id)
    changed_tree = core.forward(tree.parameters, tree.observed, mean, changed)
    same_physics(tree, alternative)
    same_physics(tree, changed_tree)
    changed_value = evaluate(changed_tree)
    if abs(changed_value.loss-objective.loss) < 1e-5:
        raise AssertionError("declared law change did not change the score")
    perturbed_probability = .7*law.probabilities+.3/law.probabilities.shape[1]
    perturbed_law = rebind(law, tree.observed, probability=perturbed_probability)
    perturbed_tree = core.forward(tree.parameters, tree.observed, mean, perturbed_law)
    perturbed_value = evaluate(perturbed_tree)
    delta = float(.5*np.abs(perturbed_probability-law.probabilities).sum(axis=1).max())
    radius = risk.sharp_tv_radius(core.ETA, 1., delta)
    terminal_error = max(np.max(np.abs(objective.leaves[path].value-perturbed_value.leaves[path].value)) for path in tree.nodes)
    root_error = abs(objective.loss-perturbed_value.loss)
    if max(terminal_error, root_error) > radius+3e-13:
        raise AssertionError("declared common-joint-support TV modulus failed")
    other_parameters = {key: value.copy() for key, value in map_tree.parameters.items()}
    other_parameters["head_b"][0] += .01
    same_law_other_tree = core.forward(other_parameters, map_tree.observed, mean, map_tree.target_law)
    calls, rejected = [], []
    original_initial, original_rollout = q.initial_state, q.rollout

    def forbidden(*args, **kwargs):
        calls.append(True)
        raise AssertionError("invalid information/law entered physical forward")

    def rejection(name, action, error=ValueError):
        try:
            action()
        except error:
            rejected.append(name)
        else:
            raise AssertionError("required preflight refusal did not occur: "+name)

    invalid_input = tree.observed.copy()
    invalid_input[0, np.flatnonzero(core.MISSING)[0]] = .2
    mismatched = tree.observed.copy()
    mismatched[0, np.flatnonzero(core.VISIBLE)[0]] += 1e-4
    bad_mean = mean.copy()
    bad_mean[np.flatnonzero(core.MISSING)[0]] = .2
    bad_probability = law.probabilities.copy()
    bad_probability[0, 0] = 0.
    nonfinite = law.probabilities.copy()
    nonfinite[0, 0] = np.nan
    q.initial_state, q.rollout = forbidden, forbidden
    try:
        rejection("missing_law", lambda: core.forward(tree.parameters, tree.observed, mean, None))
        rejection("different_input_binding", lambda: core.forward(tree.parameters, mismatched, mean, law))
        rejection("hidden_pixel_injection", lambda: core.forward(tree.parameters, invalid_input, mean, law))
        rejection("unnormalized_probability", lambda: rebind(law, tree.observed, probability=2*law.probabilities))
        rejection("zero_probability_support", lambda: rebind(law, tree.observed, probability=bad_probability))
        rejection("nonfinite_probability", lambda: rebind(law, tree.observed, probability=nonfinite))
        rejection("invalid_image_support", lambda: rebind(law, tree.observed, images=np.full_like(law.images, 1.1)))
        rejection("invalid_label_support", lambda: JointTargetLaw.bind(tree.observed, law.probabilities,
            np.full_like(law.labels, 10), law.images, source_id=law.law_source_id))
        rejection("completion_visible_mismatch", lambda: JointTargetLaw.bind(tree.observed, law.probabilities,
            law.labels, law.images, source_id=law.law_source_id, contract="masked_completion"))
        rejection("invalid_parameter_set", lambda: core.forward({}, tree.observed, mean, law))
        rejection("invalid_observed_mean", lambda: core.forward(tree.parameters, tree.observed, bad_mean, law))
        rejection("realized_target_argument", lambda: core.forward(tree.parameters, tree.observed, mean, law,
            realized_target=np.arange(len(tree.observed))), TypeError)
        rejection("wrong_tree", lambda: gradients(alternative, objective))
        rejection("different_tree_same_joint_law", lambda: total_input_gradient(
            same_law_other_tree, fixed_map(), map_partial, map_bars))
        rejection("different_partial_input_object", lambda: total_input_gradient(
            map_tree, fixed_map(), map_partial.copy(), map_bars))
        rejection("missing_total_input_map", lambda: total_input_gradient(map_tree, None, map_partial, map_bars))
        provider = fixed_map()
        wrong_map = FrozenAffineLawMap(provider.weight*1.01, provider.bias, provider.labels, provider.missing_templates)
        rejection("wrong_total_input_map", lambda: total_input_gradient(map_tree, wrong_map, map_partial, map_bars))
    finally:
        q.initial_state, q.rollout = original_initial, original_rollout
    if calls or len(rejected) != 17:
        raise AssertionError("illegal information reached physics or refusal count differs")
    return {"joint_permutation_value_gradient_max_abs": float(permutation_error),
        "law_change_keeps_all_physical_actor_output_words": True,
        "realized_target_not_an_accepted_API_argument": True, "physical_calls_during_refusals": len(calls),
        "rejections": rejected, "common_joint_support_transfer": {"assumed_exact_tv": delta,
        "terminal_max_abs": float(terminal_error), "root_abs": float(root_error), "range_only_radius": radius,
        "tv_was_computed_only_because_both_complete_joint_supports_are_identical": True}}
