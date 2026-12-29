"""Exact finite-law learning with two binary output channels, not natural media."""

import argparse
from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path
import platform
import sys
import time

import numpy as np

PRIMITIVES = Path(__file__).resolve().parent.parent / "recursive_training_20261224"
sys.path.insert(0, str(PRIMITIVES))
from restricted_actor import policy_backup, root_objective
from risk_kernel import entropic_backup

PROTOCOL = dict(protocol_revision=2, dataset_seed=202612251, initial_seeds=[17, 71], train=48,
                validation=48, heldout=192, steps=120, learning_rate=0.03,
                gradient_norm_cap=10.0, parameter_bound=4.0, hidden=8,
                eta_evaluation=4.0, cost_per_unit=0.012,
                initialization_units=1, controller_units=1, decoder_units=2, refinement_units=5,
                hard_budget_units=15, max_refinements=2,
                objectives=["root_ce", "mean_conditional_ce", "risk_neutral"],
                static_schedules=[[], [0], [1], [0, 0], [0, 1], [1, 0], [1, 1]],
                static_selection="highest validation root CE; first listed wins exact ties",
                path_regularization_temperature=0.0)
SHAPES = dict(enc_w=(4, 8), enc_b=(8,), ref_h=(8, 8), ref_x=(4, 8),
              ref_m=(2, 8), ref_b=(8,), head_w=(8, 2), head_b=(2,),
              act_w=(11, 3), act_b=(3,))
SLICES, SIZE = {}, 0
for NAME, SHAPE in SHAPES.items():
    SLICES[NAME] = slice(SIZE, SIZE + math.prod(SHAPE))
    SIZE += math.prod(SHAPE)
BITS = np.array([[0., 0.], [0., 1.], [1., 0.], [1., 1.]])


def views(theta):
    return {name: theta[SLICES[name]].reshape(shape) for name, shape in SHAPES.items()}


def add(gradient, name, value):
    gradient[SLICES[name]] += np.asarray(value).ravel()


def initialize(seed):
    rng = np.random.default_rng(seed)
    theta = np.zeros(SIZE)
    p = views(theta)
    for name in ("enc_w", "ref_h", "ref_x", "head_w", "act_w"):
        scale = {"enc_w": 1., "ref_h": .6, "ref_x": .4,
                 "head_w": .8, "act_w": .2}[name]
        p[name][:] = rng.normal(0, scale / math.sqrt(p[name].shape[0]), p[name].shape)
    p["ref_m"][:] = rng.normal(0, .2, (2, 8))
    return theta


def dataset():
    rng = np.random.default_rng(PROTOCOL["dataset_seed"])
    n = sum(PROTOCOL[key] for key in ("train", "validation", "heldout"))
    x = rng.uniform(-1, 1, (n, 4))
    margin = np.column_stack((x[:, 0] + .75 * x[:, 1] * x[:, 2],
                              x[:, 1] - .75 * x[:, 0] * x[:, 3]))
    y = (margin >= 0).astype(float)
    output, start = {}, 0
    for name in ("train", "validation", "heldout"):
        end = start + PROTOCOL[name]
        output[name] = (x[start:end].copy(), y[start:end].copy())
        start = end
    return output


@dataclass
class Node:
    value: float
    gradient: np.ndarray
    hidden_gradient: np.ndarray
    moments: np.ndarray  # score, both-correct, accuracy A, accuracy B, work units
    atoms: list  # physical (probability, score, units), evaluation only


def mean_backup(payoff, logits):
    mass = np.exp(logits - np.max(logits))
    mass /= math.fsum(mass)
    value = float(mass @ payoff)
    return value, mass, mass * (payoff - value)


def terminal(p, h, target, eta, with_atoms):
    logits = BITS @ (h @ p["head_w"] + p["head_b"])
    correct = (BITS == target).astype(float)
    both = correct.prod(axis=1)
    score = .25 * correct.sum(axis=1) + .5 * both
    payoff = score - PROTOCOL["cost_per_unit"] * PROTOCOL["decoder_units"]
    if eta == 0:
        value, mass, law = mean_backup(payoff, logits)
    else:
        result = entropic_backup(payoff, logits, eta)
        value, mass, law = result.value, result.probabilities, result.logit_cotangent
    head_gradient = BITS.T @ law
    gradient = np.zeros(SIZE)
    add(gradient, "head_w", np.outer(h, head_gradient))
    add(gradient, "head_b", head_gradient)
    moments = np.array([mass @ score, mass @ both, mass @ correct[:, 0],
                        mass @ correct[:, 1], float(PROTOCOL["decoder_units"])])
    atoms = [(float(prob), float(q), PROTOCOL["decoder_units"])
             for prob, q in zip(mass, score)] if with_atoms else []
    return Node(value, gradient, p["head_w"] @ head_gradient, moments, atoms)


def refine(p, x, h, modality):
    update = np.tanh(h @ p["ref_h"] + x @ p["ref_x"]
                     + p["ref_m"][modality] + p["ref_b"])
    next_h = np.tanh(h + .4 * update)
    return next_h, update


def refine_pullback(p, x, h, next_h, update, modality, child):
    outer = child.hidden_gradient * (1. - next_h**2)
    inner = .4 * outer * (1. - update**2)
    gradient = child.gradient.copy()
    add(gradient, "ref_h", np.outer(h, inner))
    add(gradient, "ref_x", np.outer(x, inner))
    rows = np.zeros((2, 8))
    rows[modality] = inner
    add(gradient, "ref_m", rows)
    add(gradient, "ref_b", inner)
    return gradient, outer + p["ref_h"] @ inner


def visit(p, x, h, target, depth, counts, eta, with_atoms):
    stop = terminal(p, h, target, eta, with_atoms)
    if depth == PROTOCOL["max_refinements"]:
        return stop
    children, transitions = [], []
    for modality in (0, 1):
        next_h, update = refine(p, x, h, modality)
        next_counts = counts.copy()
        next_counts[modality] += 1
        child = visit(p, x, next_h, target, depth + 1, next_counts, eta, with_atoms)
        children.append(child)
        transitions.append((next_h, update))
    fee = PROTOCOL["cost_per_unit"] * PROTOCOL["refinement_units"]
    values = np.array([stop.value] + [child.value - fee for child in children])
    features = np.concatenate((h, [1. - depth / 2.], counts / 2.))
    logits = features @ p["act_w"] + p["act_b"]
    if eta == 0:
        value, physical, actor_gradient = mean_backup(values, logits)
        credit = physical
    else:
        backup = policy_backup(values, logits, np.zeros(3), eta=eta, temperature=0.)
        value, physical, credit = backup.value, backup.action_probabilities, backup.action_cotangent
        actor_gradient = backup.actor_logit_cotangent
    gradient = credit[0] * stop.gradient
    hidden_gradient = credit[0] * stop.hidden_gradient
    moments = physical[0] * stop.moments
    atoms = [(physical[0] * prob, q, units) for prob, q, units in stop.atoms]
    for modality, (child, (next_h, update)) in enumerate(zip(children, transitions)):
        child_gradient, child_hidden = refine_pullback(p, x, h, next_h, update, modality, child)
        gradient += credit[modality + 1] * child_gradient
        hidden_gradient += credit[modality + 1] * child_hidden
        child_moments = child.moments.copy()
        child_moments[-1] += PROTOCOL["refinement_units"]
        moments += physical[modality + 1] * child_moments
        atoms.extend((physical[modality + 1] * prob, q, units + PROTOCOL["refinement_units"])
                     for prob, q, units in child.atoms)
    add(gradient, "act_w", np.outer(features, actor_gradient))
    add(gradient, "act_b", actor_gradient)
    hidden_gradient += p["act_w"][:8] @ actor_gradient
    # One actual actor invocation at every visited nonterminal node. This is a
    # constant local fee; downstream controller visits remain action dependent.
    controller_units = PROTOCOL["controller_units"]
    value -= PROTOCOL["cost_per_unit"] * controller_units
    moments[-1] += controller_units
    atoms = [(prob, q, units + controller_units) for prob, q, units in atoms]
    return Node(float(value), gradient, hidden_gradient, moments, atoms)


def context(p, x, target, eta, schedule=None, with_atoms=False):
    h = np.tanh(x @ p["enc_w"] + p["enc_b"])
    initial_h = h
    if schedule is None:
        node = visit(p, x, h, target, 0, np.zeros(2), eta, with_atoms)
        encoder_gradient = node.hidden_gradient * (1. - initial_h**2)
        add(node.gradient, "enc_w", np.outer(x, encoder_gradient))
        add(node.gradient, "enc_b", encoder_gradient)
        extra_units = PROTOCOL["initialization_units"]
    else:
        for modality in schedule:
            h, _ = refine(p, x, h, modality)
        node = terminal(p, h, target, eta, with_atoms)
        extra_units = PROTOCOL["initialization_units"] + len(schedule) * PROTOCOL["refinement_units"]
    node.value -= PROTOCOL["cost_per_unit"] * extra_units
    node.moments[-1] += extra_units
    node.atoms = [(prob, q, units + extra_units) for prob, q, units in node.atoms]
    return node


def objective(theta, data, kind):
    p = views(theta)
    eta = 0. if kind == "risk_neutral" else PROTOCOL["eta_evaluation"]
    nodes = [context(p, x, y, eta) for x, y in zip(*data)]
    values = np.array([node.value for node in nodes])
    gradients = np.stack([node.gradient for node in nodes])
    if kind == "root_ce":
        root = root_objective(values, np.zeros(len(values)), eta=eta)
        value, gradient = root.value, root.pullback(gradients)
    else:
        value, gradient = float(values.mean()), gradients.mean(axis=0)
    return value, gradient, np.mean([node.moments for node in nodes], axis=0)


def metrics(theta, data, schedule=None):
    p = views(theta)
    nodes = [context(p, x, y, PROTOCOL["eta_evaluation"], schedule, True)
             for x, y in zip(*data)]
    values = np.array([node.value for node in nodes])
    root = root_objective(values, np.zeros(len(values)), eta=PROTOCOL["eta_evaluation"])
    moments = np.mean([node.moments for node in nodes], axis=0)
    atoms = [(prob / len(nodes), q, units) for node in nodes for prob, q, units in node.atoms]
    assert abs(math.fsum(row[0] for row in atoms) - 1.) < 1e-12
    assert all(row[2] <= PROTOCOL["hard_budget_units"] for row in atoms)
    returns = [(prob, q - PROTOCOL["cost_per_unit"] * units) for prob, q, units in atoms]
    lower = min(r for _, r in returns)
    flat_ce = lower - math.log(math.fsum(prob * math.exp(-PROTOCOL["eta_evaluation"] * (r-lower))
                                        for prob, r in returns)) / PROTOCOL["eta_evaluation"]
    assert abs(flat_ce - root.value) < 2e-12
    return dict(root_ce=root.value, mean_conditional_ce=float(values.mean()),
                mean_net_reward=float(moments[0] - PROTOCOL["cost_per_unit"] * moments[-1]),
                joint_score=float(moments[0]), both_correct=float(moments[1]),
                accuracy_a=float(moments[2]), accuracy_b=float(moments[3]),
                expected_units=float(moments[4]), max_units=max(row[2] for row in atoms),
                worst_context_ce=float(values.min()), context_count=len(nodes),
                terminal_atoms=len(atoms), flattened_ce_error=abs(flat_ce-root.value))


def gradient_checks(data):
    theta = initialize(PROTOCOL["initial_seeds"][0])
    small = (data[0][[0, 17, 41]], data[1][[0, 17, 41]])
    coordinates = [SLICES[name].start for name in ("enc_w", "ref_h", "ref_m", "head_w", "act_w")]
    records = []
    for kind in PROTOCOL["objectives"]:
        _, gradient, _ = objective(theta, small, kind)
        for index in coordinates:
            delta = np.zeros(SIZE)
            delta[index] = 1e-5
            finite = (objective(theta+delta, small, kind)[0] - objective(theta-delta, small, kind)[0]) / 2e-5
            error = abs(finite-gradient[index])
            assert error < 2e-8, (kind, index, finite, gradient[index])
            records.append(dict(objective=kind, coordinate=index, analytic=float(gradient[index]),
                                centered_difference=float(finite), absolute_error=error))
    first = context(views(theta), data[0][0], data[1][0], 4., with_atoms=True)
    flipped = context(views(theta), data[0][0], 1.-data[1][0], 4., with_atoms=True)
    assert [(p, c) for p, _, c in first.atoms] == [(p, c) for p, _, c in flipped.atoms]
    unfolded = metrics(theta, small)
    assert unfolded["max_units"] == PROTOCOL["hard_budget_units"]
    return dict(checks=len(records), target_flip_preserves_physical_law=True,
                training_subset_flattened_ce_error=unfolded["flattened_ce_error"],
                maximum_path_work_units=unfolded["max_units"],
                maximum_absolute_error=max(row["absolute_error"] for row in records),
                records=records)


def train(theta, data, kind, seed):
    first, second = np.zeros(SIZE), np.zeros(SIZE)
    trace, gradient_clips, parameter_clips = [], 0, 0
    start = time.perf_counter()
    for step in range(1, PROTOCOL["steps"] + 1):
        value, gradient, physical = objective(theta, data, kind)
        norm = np.linalg.norm(gradient)
        if norm > PROTOCOL["gradient_norm_cap"]:
            gradient *= PROTOCOL["gradient_norm_cap"] / norm
            gradient_clips += 1
        first = .9 * first + .1 * gradient
        second = .999 * second + .001 * gradient**2
        theta += PROTOCOL["learning_rate"] * (first / (1-.9**step)) / (np.sqrt(second / (1-.999**step)) + 1e-8)
        bound = PROTOCOL["parameter_bound"]
        parameter_clips += int(np.count_nonzero(np.abs(theta) > bound))
        np.clip(theta, -bound, bound, out=theta)
        assert np.all(np.isfinite(theta))
        if step == 1 or step % 30 == 0:
            row = dict(step=step, preupdate_objective=float(value), joint_score=float(physical[0]),
                       expected_units=float(physical[-1]), gradient_norm=float(norm))
            trace.append(row)
            print(json.dumps(dict(progress=kind, seed=seed, **row)), flush=True)
    return theta, dict(elapsed_seconds=time.perf_counter()-start, trace=trace,
                       gradient_clipped_steps=gradient_clips, clipped_parameter_coordinates=parameter_clips,
                       exact_training_context_trees=PROTOCOL["train"] * PROTOCOL["steps"])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--check-only", action="store_true")
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    data = dataset()
    hashes = {name: hashlib.sha256(x.tobytes()+y.tobytes()).hexdigest() for name, (x, y) in data.items()}
    frozen = dict(protocol=PROTOCOL, parameter_count=SIZE, data_hashes=hashes,
                  python=platform.python_version(), numpy=np.__version__,
                  sources={path.name: hashlib.sha256(path.read_bytes()).hexdigest()
                           for path in [Path(__file__), PRIMITIVES/"restricted_actor.py", PRIMITIVES/"risk_kernel.py"]})
    (args.output_dir/"protocol.json").write_text(json.dumps(frozen, indent=2)+"\n")
    checked = gradient_checks(data["train"])
    (args.output_dir/"gradient_checks.json").write_text(json.dumps(checked, indent=2)+"\n")
    if args.check_only:
        print(json.dumps(dict(gradient_checks=checked["checks"], max_error=checked["maximum_absolute_error"])))
        return
    results = []
    for seed in PROTOCOL["initial_seeds"]:
        initial = initialize(seed)
        for kind in PROTOCOL["objectives"]:
            theta, execution = train(initial.copy(), data["train"], kind, seed)
            validation = [metrics(theta, data["validation"], schedule) for schedule in PROTOCOL["static_schedules"]]
            selected = max(range(len(validation)), key=lambda index: validation[index]["root_ce"])
            selection = dict(index=selected, schedule=PROTOCOL["static_schedules"][selected],
                             validation_root_ce=validation[selected]["root_ce"])
            # Save selection before any heldout comparison, not merely before reporting it.
            selection_file = args.output_dir / f"selection_seed{seed}_{kind}.json"
            selection_file.write_text(json.dumps(selection, indent=2)+"\n")
            dynamic = {split: metrics(theta, data[split]) for split in ("train", "validation", "heldout")}
            static_results = [metrics(theta, data["heldout"], schedule) for schedule in PROTOCOL["static_schedules"]]
            filename = f"weights_seed{seed}_{kind}.npz"
            np.savez(args.output_dir/filename, theta=theta)
            row = dict(seed=seed, objective=kind, execution=execution, dynamic=dynamic,
                       static_selection=selection, static_validation=validation, static_heldout=static_results,
                       selected_static_heldout=static_results[selected], weights_file=filename,
                       weights_sha256=hashlib.sha256((args.output_dir/filename).read_bytes()).hexdigest(),
                       parameter_words_sha256=hashlib.sha256(theta.tobytes()).hexdigest(),
                       dynamic_minus_selected_static_root_ce=dynamic["heldout"]["root_ce"]-static_results[selected]["root_ce"])
            results.append(row)
            (args.output_dir/"results.json").write_text(json.dumps(dict(freeze=frozen, gradient_checks=checked, runs=results), indent=2)+"\n")
            print(json.dumps(dict(completed=kind, seed=seed, heldout=dynamic["heldout"],
                                  selected_static=selection,
                                  root_ce_gain_over_selected_static=row["dynamic_minus_selected_static_root_ce"])), flush=True)
    print(json.dumps(dict(completed_runs=len(results), results=str(args.output_dir/"results.json"))), flush=True)


if __name__ == "__main__":
    main()
