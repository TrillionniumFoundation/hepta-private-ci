"""Pre-training numerical qualification; no optimizer or training update is run; finite-difference perturbations are restored."""
from datetime import datetime, timezone
import json
import os
import sys
import time
import traceback

import numpy as np
import torch

from common import (PLAN, SEEDS, dump, initial, manifest, npz, options,
                    read_training, reference, require, runtime, tensor_data, verify)


def array(value):
    return value.detach().cpu().numpy().copy() if isinstance(value, torch.Tensor) else np.asarray(value)


def record(stream, value):
    stream.write(json.dumps(value, sort_keys=True, allow_nan=False) + "\n")
    stream.flush()
    os.fsync(stream.fileno())


def check(stream, name, actual, expected, atol=0.0, rtol=0.0):
    left, right = array(actual), array(expected)
    finite = bool(np.isfinite(left).all() and np.isfinite(right).all())
    same_shape = left.shape == right.shape
    delta = np.abs(left - right) if same_shape and finite else None
    passed = bool(delta is not None and np.all(delta <= atol + rtol * np.abs(right)))
    record(stream, dict(kind="numeric", name=name, passed=passed,
        actual_shape=list(left.shape), expected_shape=list(right.shape), finite=finite,
        absolute_tolerance=atol, relative_tolerance=rtol,
        max_absolute_error=float(delta.max()) if delta is not None else None))
    require(passed, "Numerical qualification failed: " + name)


def order_record(stream, name, tree, baseline=None):
    output = {}
    for field in ("p0", "pt"):
        value = array(tree[field])
        order = np.argsort(value, axis=-1, kind="stable")
        gap = float(np.diff(np.take_along_axis(value, order, -1), axis=-1).min()) if np.isfinite(value).all() else None
        same = baseline is None or np.array_equal(order, baseline[field])
        passed = bool(gap is not None and gap > 0 and same)
        record(stream, dict(kind="strict_sort", name=name, field=field, passed=passed,
                            minimum_adjacent_probability_gap=gap, same_full_order=bool(same)))
        require(passed, "Confidence ordering changed: " + name + "/" + field)
        output[field] = order
    return output


def qualify_seed(args, seed, data, references, stream, run):
    model, inventory = initial(args.inputs, seed)
    model.set_arm("joint")
    inputs, target, label = tensor_data(data, PLAN["qualification_rows"])
    fg, la = references["frozen_generator"], references["linear_actor"]
    old_tree = fg.FrozenGenerator(args.inputs / f"generator_{seed}.npz").tree(array(inputs))
    tree = model.tree(inputs)
    require(set(tree) == set(old_tree), "Incomplete tree comparison")
    prefix = f"seed{seed}"
    npz(args.output / f"{prefix}_tree.npz", {
        **{"torch_" + k: array(v) for k, v in tree.items()},
        **{"numpy_" + k: v for k, v in old_tree.items()}})
    for field in sorted(tree):
        tolerance = (PLAN["probability_atol"] if field in ("p0", "pt", "pit")
                     else 0.0 if field.startswith("token") else PLAN["feature_atol"])
        check(stream, prefix + "/tree/" + field, tree[field], old_tree[field], tolerance)
    ordering = order_record(stream, prefix + "/initial", tree)
    mean, scale = array(model.mean), array(model.scale)
    normalized = [(old_tree[k] - mean) / scale for k in ("x0", "xt", "xi")]
    parameters = (array(model.alpha), array(model.beta))
    old_actions = la.action_probabilities(normalized, parameters)
    actions = model.action_probabilities(tree)
    _, folded = model.exported()
    raw_actions = la.action_probabilities([old_tree[k] for k in ("x0", "xt", "xi")],
                                          (folded["weight"], folded["bias"]))
    for field, left, right, raw in zip(("x0", "xt", "xi"), actions, old_actions, raw_actions):
        check(stream, prefix + "/probability/" + field, left, right, PLAN["probability_atol"])
        check(stream, prefix + "/folded/" + field, raw, right, PLAN["probability_atol"])
    rewards = fg.terminal_rewards(old_tree, array(target), array(label))
    flat = np.concatenate([rewards[k].reshape(2, -1) for k in ("g0", "gt", "gti", "gi", "git")], -1)
    old_mass = la.terminal_mass(old_tree, old_actions)
    costs = la.route_macs(288)
    old_quality, old_macs = (old_mass * flat).sum(-1), (old_mass * costs).sum(-1)
    objective = model.objective(inputs, target, label)
    analytical_value, analytical_gradient = la.value_and_gradient(old_tree, rewards, normalized, parameters)
    npz(args.output / f"{prefix}_comparison.npz", dict(
        rewards_torch=array(model.flat_rewards(tree, target, label)), rewards_numpy=flat,
        mass_torch=array(objective["mass"]), mass_numpy=old_mass, costs_torch=array(model.costs),
        costs_numpy=costs, quality_torch=array(objective["quality"]), quality_numpy=old_quality,
        macs_torch=array(objective["macs"]), macs_numpy=old_macs,
        utility_torch=array(objective["utility"]), utility_numpy=analytical_value,
        **{kind + "_" + field: array(value) for kind, values in
           (("torch_action", actions), ("numpy_action", old_actions), ("folded_action", raw_actions))
           for field, value in zip(("x0", "xt", "xi"), values)},
        **{"order_" + k: v for k, v in ordering.items()}))
    require(old_mass.shape == (2, 320), "Wrong leaf count")
    check(stream, prefix + "/mass", objective["mass"], old_mass, PLAN["probability_atol"])
    check(stream, prefix + "/mass_sum", objective["mass"].sum(-1), np.ones(2), PLAN["mass_sum_atol"])
    check(stream, prefix + "/route_mass", objective["route_mass"],
          np.stack([old_mass[:, part].sum(-1) for part in fg.SLICES], -1), PLAN["probability_atol"])
    check(stream, prefix + "/costs", model.costs, costs)
    check(stream, prefix + "/rewards", model.flat_rewards(tree, target, label), flat, PLAN["reward_atol"])
    for field, expected in (("quality", old_quality), ("macs", old_macs),
                            ("utility", old_quality - fg.FEE * old_macs)):
        check(stream, prefix + "/" + field, objective[field], expected, PLAN["objective_atol"])
    check(stream, prefix + "/analytical_value", objective["utility"], analytical_value, PLAN["objective_atol"])
    static = model.objective(inputs, target, label, static=True)
    static_quality = (old_tree["p0"][..., None] * old_tree["pt"] * rewards["gt"]).sum((-1, -2))
    for field, expected in (("quality", static_quality), ("macs", np.full(2, 8992)),
                            ("utility", static_quality - fg.FEE * 8992)):
        check(stream, prefix + "/static_T/" + field, static[field], expected, PLAN["objective_atol"])
    objective["utility"].mean().backward()
    named = sorted(model.named_parameters())
    require(len(named) == 18 and len(model.theta) == 16, "Incomplete parameter qualification")
    rng, gradients, directions, saved = np.random.default_rng(seed + PLAN["direction_seed_offset"]), {}, {}, {}
    for name, parameter in named:
        require(parameter.grad is not None and bool(torch.isfinite(parameter.grad).all()), "Missing/nonfinite gradient")
        gradients[name] = array(parameter.grad)
        directions[name] = (2.0 * rng.integers(0, 2, size=tuple(parameter.shape)) - 1.0) / np.sqrt(parameter.numel())
        saved.update({"parameter_" + name: array(parameter), "autograd_" + name: gradients[name],
                      "direction_" + name: directions[name]})
    saved.update(analytical_alpha=analytical_gradient[0], analytical_beta=analytical_gradient[1])
    npz(args.output / f"{prefix}_gradients_directions.npz", saved)
    for name, expected in zip(("alpha", "beta"), analytical_gradient):
        check(stream, prefix + "/analytical_gradient/" + name, gradients[name], expected,
              PLAN["gradient_atol"], PLAN["gradient_rtol"])
    for name, parameter in named:
        original, direction = parameter.detach().clone(), torch.from_numpy(directions[name])
        check(stream, prefix + "/direction_norm/" + name, np.linalg.norm(directions[name]), 1.0, 2e-15)
        derivative = float((gradients[name] * directions[name]).sum())
        for step in PLAN["difference_steps"]:
            values = []
            try:
                with torch.no_grad():
                    for sign in (1, -1):
                        parameter.copy_(original + sign * step * direction)
                        perturbed = model.tree(inputs)
                        order_record(stream, f"{prefix}/{name}/{step}/{sign}", perturbed, ordering)
                        value = float(model.objective(inputs, target, label)["utility"].mean())
                        values.append(value)
                        record(stream, dict(kind="perturbation", seed=seed, parameter=name,
                                            step=step, sign=sign, mean_utility=value))
            finally:
                with torch.no_grad():
                    parameter.copy_(original)
            central = (values[0] - values[1]) / (2 * step)
            check(stream, f"{prefix}/directional/{name}/{step}", central, derivative,
                  PLAN["difference_atol"], PLAN["difference_rtol"])
            run["directional_checks_completed"] += 1
    for name, parameter in named:
        check(stream, prefix + "/restored/" + name, parameter, saved["parameter_" + name])
    run.update(passed=True, parameter_tensors=18, generator_tensors=16, inventory=inventory)


def main():
    args = options("Qualify fixed joint-learning derivatives without optimization").parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    started, before = time.perf_counter(), None
    result = dict(schema="hepta.joint-low-cost-training.qualification.v1", passed=False,
        publication=args.publication, source_freeze_sha256=args.freeze_sha256,
        started_utc=datetime.now(timezone.utc).isoformat(), actual_optimizer_updates=0, optimizer_updates=0, plan=PLAN,
        completed_seeds=[], runs=[], numerical_rows=PLAN["qualification_rows"],
        numerical_input_ids=PLAN["qualification_ids"], training_archive_decoded_rows=0)
    with (args.output / "checks.jsonl").open("x", encoding="utf-8") as stream:
        try:
            before = verify(args)
            dump(args.output / "IDENTITY_BEFORE.json", before)
            result["identity_before"] = before
            result["runtime"] = runtime()
            data = read_training(args.inputs)
            result.update(training_archive_decoded_rows=1078, decoded_training_members=["x", "target", "label", "id"])
            references = reference(args.inputs)
            for seed in SEEDS:
                run = dict(seed=seed, passed=False, directional_checks_completed=0)
                result["runs"].append(run)
                qualify_seed(args, seed, data, references, stream, run)
                result["completed_seeds"].append(seed)
            require(sum(run["directional_checks_completed"] for run in result["runs"]) == 108, "Incomplete derivative suite")
            result["passed"] = True
        except Exception:
            result["error"] = traceback.format_exc()
        finally:
            try:
                after = verify(args)
                dump(args.output / "IDENTITY_AFTER.json", after)
                result["identity_after"] = after
                require(before is not None and after == before, "Scientific identity changed")
            except Exception:
                result.update(passed=False, identity_after_error=traceback.format_exc())
    result.update(exit_code=0 if result["passed"] else 1,
                  elapsed_seconds=time.perf_counter() - started, ended_utc=datetime.now(timezone.utc).isoformat())
    dump(args.output / "RESULT.json", result)
    manifest(args.output)
    print(json.dumps(result, sort_keys=True, allow_nan=False))
    return result["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
