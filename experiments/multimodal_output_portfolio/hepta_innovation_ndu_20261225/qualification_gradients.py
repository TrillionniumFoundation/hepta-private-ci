"""Independent replay, complete root directional checks and declared omissions."""
from types import SimpleNamespace
import numpy as np
import innovation_core as core
from innovation_adjoint import ABLATIONS, gradients
from innovation_dependencies import fixture, q
from innovation_objective import checked_pair, evaluate, static_bypass_candidates

STEPS, TOLERANCE = (2e-5, 1e-5), 3e-7


def loss(parameters, observed, mean, goal):
    return evaluate(core.forward(parameters, observed, mean, goal)).loss


def directional(parameters, observed, mean, goal, direction, analytic, name):
    records = []
    for h in STEPS:
        positive, negative = fixture.perturb(parameters, direction, h), fixture.perturb(parameters, direction, -h)
        central = (loss(positive, observed, mean, goal)-loss(negative, observed, mean, goal))/(2*h)
        scaled = abs(analytic-central)/(1+abs(analytic)+abs(central))
        records.append({"name": name, "h": h, "analytic": float(analytic),
                        "central": float(central), "scaled_error": float(scaled)})
    if max(r["scaled_error"] for r in records) > TOLERANCE:
        raise AssertionError("full-root parameter direction failed: "+name)
    return records


def replay(tree, objective):
    n, moment, mass = len(tree.observed), np.zeros(len(tree.observed)), np.zeros(len(tree.observed))
    state_error, output_error = 0., 0.
    for path, node in tree.nodes.items():
        initial = q.initial_state(tree.parameters["body"], tree.encoded, tree.parameters["adapter"])
        inputs = [tree.encoded+tree.signed_offsets[edge] for edge in path for _ in range(core.TICKS)]
        sequence = np.stack(inputs) if inputs else tree.encoded
        full = q.rollout(tree.parameters["body"], sequence, len(inputs), state=initial)
        final = full.state(len(inputs))
        state_error = max(state_error, *(float(np.max(np.abs(a-b))) for a, b in zip(final.arrays(), node.state.arrays())))
        readout = 2*(final.boundary-q.LOW)/q.SPAN-1
        output = readout @ tree.parameters["head_w"]+tree.parameters["head_b"]
        output_error = max(output_error, float(np.max(np.abs(output-node.outputs))))
        token_weights = np.exp(output[:, :10]-output[:, :10].max(axis=1, keepdims=True))
        probabilities = token_weights/token_weights.sum(axis=1, keepdims=True)
        image = tree.observed.copy()
        image[:, core.MISSING] = q.sigmoid(output[:, 10:])
        quality = 1-np.mean((image-tree.public_goal.image)**2, axis=1)
        rewards = np.broadcast_to((.5*quality-core.PRICE*(4+17*len(path)))[:, None], (n, 10)).copy()
        rewards[np.arange(n), tree.public_goal.labels] += .5
        reach, prefix = np.ones(n), ()
        for edge in path:
            reach *= tree.nodes[prefix].policy[:, edge[0]]*.5
            prefix += (edge,)
        reach *= node.policy[:, 0]
        joint = reach[:, None]*probabilities
        mass += joint.sum(axis=1)
        moment += np.sum(joint*np.exp(-core.ETA*rewards), axis=1)
    flat_loss = np.log(moment.mean())/core.ETA
    atom_error = abs(flat_loss-objective.flat.loss)
    if state_error > 2e-12 or output_error > 2e-12 or atom_error > 3e-13 or np.max(np.abs(mass-1)) > 3e-14:
        raise AssertionError("independent path replay or 210-atom physical law differs")
    return {"independent_paths": 21, "atoms": n*210, "state_max_abs": state_error,
            "output_max_abs": output_error, "flat_loss_error": float(atom_error),
            "recursive_minus_physical_flat_value": float(-objective.loss+objective.flat.loss)}


def complete(parameters, observed, mean, goal, output):
    tree = core.forward(parameters, observed, mean, goal)
    objective = evaluate(tree)
    gradient, input_bar, diagnostics = gradients(tree, objective)
    if diagnostics["edge_reverse_sweeps"] != 20 or diagnostics["initial_reverse_sweeps"] != 1:
        raise AssertionError("full physical carry or single-initial reverse count differs")
    if objective.metrics["maximum_abs_z"] <= 1e-10:
        raise AssertionError("the fixed real-QVI fixture did not exercise intermediate innovation value risk")
    rng = np.random.default_rng(2026122571)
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
        checks += directional(parameters, observed, mean, goal, direction, fixture.contraction(gradient, direction), name)
    for j in range(2):
        direction = rng.normal(size=observed.shape)
        direction[:, core.MISSING] = 0.
        direction /= np.linalg.norm(direction)
        analytic = float(np.sum(input_bar*direction))
        for h in STEPS:
            central = (loss(parameters, observed+h*direction, mean, goal)
                       - loss(parameters, observed-h*direction, mean, goal))/(2*h)
            scaled = abs(analytic-central)/(1+abs(analytic)+abs(central))
            checks.append({"name": f"visible_input_{j}", "h": h, "analytic": analytic,
                           "central": float(central), "scaled_error": float(scaled)})
            if scaled > TOLERANCE:
                raise AssertionError("visible-input full root VJP differs")
    np.savez_compressed(output/"complete_gradient.npz", **gradient, observed=input_bar)
    np.savez_compressed(output/"full_tree_forward.npz", **{
        f"state_{i:02d}": np.concatenate([a.reshape(len(observed), -1) for a in node.state.arrays()], axis=1)
        for i, node in enumerate(tree.nodes.values())},
        outputs=np.stack([node.outputs for node in tree.nodes.values()]),
        policy=np.stack([node.policy for node in tree.nodes.values()]))
    return tree, objective, gradient, input_bar, {"directions": checks, "diagnostics": diagnostics,
        "metrics": objective.metrics, "replay": replay(tree, objective),
        "static_candidates": static_bypass_candidates(tree, objective)}


def omissions(tree, objective, gradient, input_bar, mean):
    records = {}
    for ablation in ABLATIONS[1:]:
        omitted, _, _ = gradients(tree, objective, ablation=ablation)
        difference = {k: gradient[k]-omitted[k] for k in gradient}
        norm = np.sqrt(sum(np.sum(v*v) for v in difference.values()))
        if norm < 1e-7:
            raise AssertionError("the declared omission did not exercise a nonzero path: "+ablation)
        direction = fixture.normalize(difference)
        analytic = fixture.contraction(gradient, direction)
        checks = directional(tree.parameters, tree.observed, mean, tree.public_goal, direction, analytic, ablation)
        bad = fixture.contraction(omitted, direction)
        bad_errors = [abs(bad-c["central"]) for c in checks]
        if min(bad_errors) < max(1e-7, 100*max(abs(c["analytic"]-c["central"]) for c in checks)):
            raise AssertionError("omission negative control is not distinguishable: "+ablation)
        records[ablation] = {"complete_checks": checks, "omitted_prediction": bad,
                            "omitted_absolute_errors": bad_errors, "gradient_difference_norm": float(norm)}
    terminal = sum(objective.weights.values())
    root_credit = -objective.value_bars[()]
    wrong_copy = input_bar.copy()
    wrong_copy[:, core.VISIBLE] += (root_credit-terminal)[:, None]*objective.flat.visible_difference/64
    direction = wrong_copy-input_bar
    if np.linalg.norm(direction) < 1e-8:
        raise AssertionError("nonunit terminal-credit copy path was not exercised")
    direction /= np.linalg.norm(direction)
    analytic, wrong = float(np.sum(input_bar*direction)), float(np.sum(wrong_copy*direction))
    copy_checks = []
    for h in STEPS:
        central = (loss(tree.parameters, tree.observed+h*direction, mean, tree.public_goal)
                   - loss(tree.parameters, tree.observed-h*direction, mean, tree.public_goal))/(2*h)
        if abs(analytic-central) > TOLERANCE or abs(wrong-central) < 1e-8:
            raise AssertionError("nonunit terminal-credit copy negative failed")
        copy_checks.append({"h": h, "complete": analytic, "central": float(central), "wrong_unit_mass": wrong})
    records["wrong_unit_mass_visible_copy"] = copy_checks
    return records


def information_and_identity(tree, objective, mean):
    goal = core.PublicGoal((tree.public_goal.labels+1) % 10, .1+.8*(1-tree.public_goal.image))
    other = core.forward(tree.parameters, tree.observed, mean, goal)
    for path, node in tree.nodes.items():
        alternative = other.nodes[path]
        if any(not np.array_equal(a, b) for a, b in zip(node.state.arrays(), alternative.state.arrays())):
            raise AssertionError("public score contract changed target-free physical evolution")
        for name in ("actor_features", "actor_logits", "policy", "outputs", "log_reach"):
            if not np.array_equal(getattr(node, name), getattr(alternative, name)):
                raise AssertionError("public score contract entered generator/actor features")
    if abs(evaluate(other).loss-objective.loss) < 1e-5:
        raise AssertionError("changed public scoring contract had no measurable score effect")
    rejections = []
    for name, action in (("wrong_tree", lambda: gradients(other, objective)),
                         ("nonpublic_goal", lambda: core.forward(tree.parameters, tree.observed, mean, None))):
        try:
            action()
        except ValueError:
            rejections.append(name)
        else:
            raise AssertionError("invalid identity/information boundary was accepted: "+name)
    minus, plus = ((1, -1),), ((1, 1),)
    node = SimpleNamespace(state=tree.nodes[minus].state)
    collision_tree = SimpleNamespace(nodes={minus: node, plus: node})
    values = {minus: np.zeros(len(tree.observed)), plus: np.zeros(len(tree.observed))}
    _, collision = checked_pair(collision_tree, values, (), 1)
    if not np.all(collision):
        raise AssertionError("equal complete public outcomes were not merged")
    values[plus] += 1.
    try:
        checked_pair(collision_tree, values, (), 1)
    except ValueError:
        rejections.append("collided_public_state_unequal_value")
    else:
        raise AssertionError("private duplicate-label continuation value was admitted")
    return {"public_goal_change_keeps_all_forward_words": True, "changed_score_is_effective": True,
            "rejections": rejections, "same_public_state_equal_value_merge_rows": int(collision.sum()),
            "hidden_target_conditional_law_not_supplied": True}
