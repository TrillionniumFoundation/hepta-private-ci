"""Qualify the explicit-budget implementation on two reused training inputs."""
import gzip
import json
import traceback

import numpy as np

from budget_control import (SEEDS, BUDGETS, POLICIES, DYNAMIC, STATIC, ROUTES, SLICES,
                            BudgetUnavailable, cost_of_route, static_route,
                            feasible, legal_actions, decisions, law)
from common import (arguments, models, read_npz, verify_freeze, verify_manifest,
                    write_json, manifest, sha)
from frozen_generator import terminal_layout
from linear_actor import action_probabilities, terminal_mass, visible_features
from path_checks import checked_rollout, leaf_index, random_seed, serializable
from single_path import rollout as original_rollout


def followed_route(route, fee, budget):
    spent, used = 5792, [False, False]
    if spent + fee > budget:
        return False
    actions = list(route) + ([] if len(route) == 2 else [""])
    for letter in actions:
        action = {"": 0, "T": 1, "I": 2}[letter]
        if not legal_actions(used, spent, fee, budget)[action]:
            return False
        spent += fee + (0, 3200, 4928)[action]
        if action:
            used[action - 1] = True
    return spent <= budget


def fixtures(route):
    weight, bias = np.zeros((96, 3)), np.zeros(3)
    if route == "":
        bias[:] = [3, 2, 1]
    elif route in ("T", "I"):
        bias[:] = [0, 2, -1] if route == "T" else [0, -1, 2]
        weight[90 if route == "T" else 91, 0] = 3
    else:
        bias[:] = [0, 2, 1] if route == "TI" else [0, 1, 2]
    return weight, bias


def qualify(args, records):
    verify_manifest(args.prepared, "prepare", args.freeze, only=("train_inputs.npz",))
    data = read_npz(args.prepared / "train_inputs.npz")
    inputs, ids = data["x"][:2], data["id"][:2]
    boundaries = 0
    for budget in range(18001):
        for fee in (288, 1536):
            for route in ROUTES:
                expected = 5792 + 3200 * ("T" in route) + 4928 * ("I" in route)
                expected += fee * (1 if not route else 2)
                if followed_route(route, fee, budget) != (expected <= budget):
                    raise AssertionError("Complete-path admission differs from independent cost")
                boundaries += 1
        for policy in STATIC:
            if feasible(policy, budget) != (cost_of_route(static_route(policy)) <= budget):
                raise AssertionError("Static whole-route admission")
            boundaries += 1
    old_laws = new_laws = compatible_paths = 0
    for seed in SEEDS:
        generator, parameters = models(args, seed)
        tree = generator.tree(inputs)
        old_tree = generator.tree(inputs, actor_macs=1536)
        layout = terminal_layout(tree)
        for budget in BUDGETS:
            for policy in POLICIES:
                if not feasible(policy, budget):
                    continue
                chosen = decisions(generator, tree, parameters.get(policy), policy, budget) if policy in DYNAMIC else None
                mass, costs = law(tree, policy, budget, chosen)
                new_laws += 1
                if budget != 18000:
                    continue
                if policy == "original":
                    reference = terminal_mass(old_tree, generator.original_probabilities(old_tree, greedy=True))
                elif policy in DYNAMIC:
                    reference = terminal_mass(tree, action_probabilities(
                        visible_features(tree, policy.split("_", 1)[1]), parameters[policy], greedy=True))
                else:
                    reference = np.zeros_like(mass)
                    section = SLICES[ROUTES.index(static_route(policy))]
                    reference[:, section] = layout["base_mass"][:, section]
                if not np.array_equal(mass, reference):
                    raise AssertionError("B=18000 law differs from the retained implementation")
                old_laws += 1
                for index, input_id in enumerate(ids):
                    sample_seed = random_seed(seed, input_id)
                    actual = checked_rollout(generator, inputs[index:index + 1], parameters.get(policy),
                                             policy, budget, sample_seed)
                    arm = "original" if policy == "original" else (
                        "confidence" if policy in STATIC else policy.split("_", 1)[1])
                    prior = original_rollout(generator, inputs[index:index + 1], parameters.get(policy), arm,
                                             np.random.default_rng(sample_seed), greedy=True,
                                             static_route=static_route(policy) if policy in STATIC else None)
                    normalized = serializable(actual)
                    normalized.pop("budget")
                    for step in normalized["trace"]:
                        if "remaining_units" in step:
                            step["remaining_fraction"] = step.pop("remaining_units")
                    if normalized != serializable(prior):
                        raise AssertionError("B=18000 single path differs from the retained implementation")
                    leaf = leaf_index(actual)
                    if (mass[index, leaf] <= 0 or costs[leaf] != actual["macs"]
                            or layout["token"][index, leaf] != actual["token"]
                            or not np.allclose(layout["image"][index, leaf], actual["image"], atol=1e-12, rtol=0)):
                        raise AssertionError("Single path is not a supported catalog leaf")
                    records.append(dict(kind="B18000_compatibility", seed=seed, input_id=int(input_id),
                                        policy=policy, sample_seed=sample_seed, output=serializable(actual)))
                    compatible_paths += 1
        for index, input_id in enumerate(ids):
            for route in ROUTES:
                for policy, parameters_pair, fee in (("raw_blind", fixtures(route), 288),
                                                    ("static_" + (route or "STOP"), None, 0)):
                    for budget in (cost_of_route(route, fee), cost_of_route(route, fee) - 1):
                        observed = []
                        original = generator.linear
                        def counted(name, value):
                            observed.append(name)
                            return original(name, value)
                        generator.linear = counted
                        try:
                            out = checked_rollout(generator, inputs[index:index + 1], parameters_pair,
                                                  policy, budget, random_seed(seed, input_id))
                            if (budget == cost_of_route(route, fee)) != (out["route"] == route):
                                raise AssertionError("Boundary fixture took a wrong route")
                            leaf = leaf_index(out)
                            if (layout["token"][index, leaf] != out["token"] or not np.allclose(
                                    layout["image"][index, leaf], out["image"], atol=1e-12, rtol=0)):
                                raise AssertionError("Boundary payload differs from its potential-state leaf")
                            records.append(dict(kind="boundary", seed=seed, input_id=int(input_id),
                                                requested_route=route, policy=policy, output=serializable(out)))
                        except BudgetUnavailable:
                            if observed or feasible(policy, budget):
                                raise AssertionError("Admission executed work or rejected an available policy")
                            records.append(dict(kind="boundary_rejected", seed=seed, input_id=int(input_id),
                                                requested_route=route, policy=policy, budget=budget, linear_calls=0))
                        finally:
                            generator.linear = original
    return dict(integer_boundary_checks=boundaries, full_budget_law_comparisons=old_laws,
                budget_laws_checked=new_laws, full_budget_path_comparisons=compatible_paths,
                reused_training_input_ids=ids.tolist(), targets_read=False)


if __name__ == "__main__":
    args = arguments(__doc__, ())
    args.freeze = verify_freeze(args)
    args.output.mkdir(parents=True, exist_ok=False)
    records, report = [], dict(passed=False, source_freeze_sha256=args.freeze,
                              prepared_manifest_sha256=sha(args.prepared / "manifest.json"))
    try:
        report.update(qualify(args, records))
        if verify_freeze(args) != args.freeze:
            raise AssertionError("Source identity changed")
        report["passed"] = True
    except Exception:
        report["error"] = traceback.format_exc()
    finally:
        raw = json.dumps(records, sort_keys=True, allow_nan=False).encode()
        trace = args.output / "records.json.gz"
        with trace.open("xb") as handle:
            handle.write(gzip.compress(raw, mtime=0))
        report.update(records=len(records), records_sha256=sha(trace))
        write_json(args.output / "report.json", report)
        manifest(args.output, "qualification", args.freeze)
    print(json.dumps(report, sort_keys=True, allow_nan=False))
    raise SystemExit(0 if report["passed"] else 1)
