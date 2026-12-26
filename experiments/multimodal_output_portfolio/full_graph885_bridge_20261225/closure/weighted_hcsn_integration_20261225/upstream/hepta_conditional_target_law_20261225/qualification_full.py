"""Complete conditional-law physical derivatives, singleton regression and replay."""
import numpy as np
import conditional_core as core
from conditional_adjoint import gradients
from conditional_dependencies import fixture, old_adjoint, old_core, old_objective, q, model
from conditional_objective import evaluate, static_bypass_candidates
from conditional_qualification_support import STEPS, check, loss, parameter_direction, rebind
from target_law import JointTargetLaw, digest_arrays


def same_physics(left, right):
    if set(left.nodes) != set(right.nodes):
        raise AssertionError("target law changed the declared physical topology")
    for path, node in left.nodes.items():
        other = right.nodes[path]
        arrays = list(zip(node.state.arrays(), other.state.arrays()))
        arrays += [(getattr(node, name), getattr(other, name)) for name in
                   ("readout", "actor_features", "actor_logits", "policy", "outputs", "log_reach")]
        if any(a.dtype != b.dtype or a.shape != b.shape or a.tobytes() != b.tobytes() for a, b in arrays):
            raise AssertionError("target score/law altered physical, actor or decoder words")


def singleton(parameters, observed, mean, labels, target):
    public_image = target.copy()
    public_image[:, core.VISIBLE] = .2+.6*(1-target[:, core.VISIBLE])
    goal = old_core.PublicGoal(labels, public_image)
    old_tree = old_core.forward(parameters, observed, mean, goal)
    old_value = old_objective.evaluate(old_tree)
    old_gradient, old_input, _ = old_adjoint.gradients(old_tree, old_value)
    source = digest_arrays("declared.singleton-public-score.v1", (labels, public_image))
    law = JointTargetLaw.bind(observed, np.ones((len(observed), 1)), labels[:, None],
                              public_image[:, None, :], source_id=source)
    tree = core.forward(parameters, observed, mean, law)
    value = evaluate(tree)
    gradient, input_bar, law_bar, _ = gradients(tree, value)
    same_physics(tree, old_tree)
    parameter_error = max(np.max(np.abs(gradient[name]-old_gradient[name])) for name in gradient)
    input_error, loss_error = np.max(np.abs(input_bar-old_input)), abs(value.loss-old_value.loss)
    old_static, new_static = old_objective.static_bypass_candidates(old_tree, old_value), static_bypass_candidates(tree, value)
    static_error = max(abs(a[key]-b[key]) for a, b in zip(old_static, new_static)
                       for key in ("recursive_utility", "physical_flat_root_ce_eta4"))
    if max(parameter_error, input_error, loss_error, static_error) > 3e-12 or np.any(law_bar.logits != 0):
        raise AssertionError("singleton does not recover the qualified public-goal objective/VJP")
    duplicate = JointTargetLaw.bind(observed, np.broadcast_to([.2, .3, .5], (len(observed), 3)),
        np.repeat(labels[:, None], 3, axis=1), np.repeat(public_image[:, None, :], 3, axis=1), source_id=source)
    duplicate_tree = core.forward(parameters, observed, mean, duplicate)
    duplicate_value = evaluate(duplicate_tree)
    duplicate_gradient, duplicate_input, duplicate_law_bar, _ = gradients(duplicate_tree, duplicate_value)
    duplicate_error = max(abs(duplicate_value.loss-value.loss), np.max(np.abs(duplicate_input-input_bar)),
        *(np.max(np.abs(duplicate_gradient[name]-gradient[name])) for name in gradient))
    if duplicate_error > 3e-12 or np.max(np.abs(duplicate_law_bar.logits)) > 3e-15:
        raise AssertionError("identical joint target support atoms changed the objective or VJP")
    return {"loss_error": float(loss_error), "parameter_max_abs": float(parameter_error),
        "fixed_law_input_max_abs": float(input_error), "all_seven_static_max_abs": float(static_error),
        "duplicate_support_max_abs": float(duplicate_error), "all_forward_words_equal": True,
        "general_score_fixture_is_not_a_masked_completion_posterior": True}


def replay(tree, objective):
    n, law = len(tree.observed), tree.target_law
    moment, mass = np.zeros(n), np.zeros(n)
    state_error, output_error = 0., 0.
    for path, node in tree.nodes.items():
        initial = q.initial_state(tree.parameters["body"], tree.encoded, tree.parameters["adapter"])
        inputs = [tree.encoded+tree.signed_offsets[edge] for edge in path for _ in range(core.TICKS)]
        sequence = np.stack(inputs) if inputs else tree.encoded
        full = q.rollout(tree.parameters["body"], sequence, len(inputs), state=initial)
        final = full.state(len(inputs))
        state_error = max(state_error, *(float(np.max(np.abs(a-b))) for a, b in zip(final.arrays(), node.state.arrays())))
        readout = 2*(final.boundary-q.LOW)/q.SPAN-1
        outputs = readout @ tree.parameters["head_w"]+tree.parameters["head_b"]
        output_error = max(output_error, float(np.max(np.abs(outputs-node.outputs))))
        _, token = model.log_softmax(outputs[:, :10])
        image = tree.observed.copy()
        image[:, core.MISSING] = q.sigmoid(outputs[:, 10:])
        quality = 1-np.mean((image[:, None, :]-law.images)**2, axis=2)
        rewards = .5*quality[:, :, None]-core.PRICE*(4+17*len(path))
        rewards = rewards+.5*(np.arange(10)[None, None, :] == law.labels[:, :, None])
        reach, prefix = np.ones(n), ()
        for edge in path:
            reach *= tree.nodes[prefix].policy[:, edge[0]]*.5
            prefix += (edge,)
        reach *= node.policy[:, 0]
        joint = reach[:, None, None]*law.probabilities[:, :, None]*token[:, None, :]
        mass += joint.sum(axis=(1, 2))
        moment += np.sum(joint*np.exp(-core.ETA*rewards), axis=(1, 2))
    flat = -np.log(moment.mean())/core.ETA
    error = abs(flat-objective.metrics["physical_flat_root_ce_eta4"])
    if max(state_error, output_error) > 2e-12 or error > 3e-13 or np.max(np.abs(mass-1)) > 3e-14:
        raise AssertionError("independent QVI replay or single-target-law atom factor differs")
    return {"independent_paths": 21, "atoms": n*21*law.probabilities.shape[1]*10,
        "state_max_abs": state_error, "output_max_abs": output_error, "flat_ce_error": float(error),
        "joint_mass_max_abs": float(np.max(np.abs(mass-1))), "target_law_factors_per_atom": 1}


def complete(parameters, observed, mean, law, output):
    tree = core.forward(parameters, observed, mean, law)
    objective = evaluate(tree)
    gradient, input_bar, law_bar, diagnostics = gradients(tree, objective)
    rng = np.random.default_rng(2026122592)
    directions = []
    for name, value in parameters.items():
        direction = fixture.zero_direction(parameters)
        direction[name] = rng.normal(size=value.shape)
        directions.append((name, fixture.normalize(direction)))
    for part, columns in (("token_head", slice(0, 10)), ("image_head", slice(10, 42))):
        direction = fixture.zero_direction(parameters)
        direction["head_w"][:, columns] = rng.normal(size=direction["head_w"][:, columns].shape)
        directions.append((part, fixture.normalize(direction)))
    direction = fixture.zero_direction(parameters)
    direction["body"][68:76] = rng.normal(size=8)
    directions.append(("initial_base_bias", fixture.normalize(direction)))
    for j in range(4):
        directions.append((f"shared_{j}", fixture.normalize({k: rng.normal(size=v.shape) for k, v in parameters.items()})))
    checks = []
    for name, direction in directions:
        checks += parameter_direction(parameters, observed, mean, law, direction, gradient, name)
    for j in range(2):
        direction = rng.normal(size=observed.shape)
        direction[:, core.MISSING] = 0.
        direction /= np.linalg.norm(direction)
        for h in STEPS:
            plus, minus = observed+h*direction, observed-h*direction
            central = (loss(parameters, plus, mean, rebind(law, plus))
                       -loss(parameters, minus, mean, rebind(law, minus)))/(2*h)
            checks.append(check(np.sum(input_bar*direction), central, f"conditional_input_{j}", h))
    law_checks = []
    for kind, bar, value in (("law_logits", law_bar.logits, np.log(law.probabilities)),
                              ("support_images", law_bar.images, law.images)):
        for j in range(2):
            direction = rng.normal(size=value.shape)
            direction /= np.linalg.norm(direction)
            for h in STEPS:
                if kind == "law_logits":
                    _, plus = model.log_softmax(value+h*direction)
                    _, minus = model.log_softmax(value-h*direction)
                    positive, negative = rebind(law, observed, probability=plus), rebind(law, observed, probability=minus)
                else:
                    positive = rebind(law, observed, images=value+h*direction)
                    negative = rebind(law, observed, images=value-h*direction)
                central = (loss(parameters, observed, mean, positive)-loss(parameters, observed, mean, negative))/(2*h)
                law_checks.append(check(np.sum(bar*direction), central, f"{kind}_{j}", h))
    if len(checks) != 36 or len(law_checks) != 8 or diagnostics["edge_reverse_sweeps"] != 20 or diagnostics["initial_reverse_sweeps"] != 1:
        raise AssertionError("declared full directional extent or physical reverse count differs")
    np.savez_compressed(output/"complete_gradient.npz", **gradient, conditional_input=input_bar,
                        law_logits=law_bar.logits, support_images=law_bar.images)
    np.savez_compressed(output/"full_tree_forward.npz", **{
        f"state_{i:02d}": np.concatenate([a.reshape(len(observed), -1) for a in node.state.arrays()], axis=1)
        for i, node in enumerate(tree.nodes.values())},
        outputs=np.stack([node.outputs for node in tree.nodes.values()]),
        policy=np.stack([node.policy for node in tree.nodes.values()]))
    return tree, objective, gradient, input_bar, law_bar, {"directions": checks,
        "full_law_directions": law_checks, "diagnostics": diagnostics, "metrics": objective.metrics,
        "replay": replay(tree, objective), "static_candidates": static_bypass_candidates(tree, objective)}
