"""Two reused training inputs qualify virtual coordinates against physical execution."""
import gzip
import json
import traceback

import numpy as np

from virtual_control import (BUDGETS, DYNAMIC, NODES, ROUTES, SEEDS, BudgetUnavailable,
                             actor_cost, complete_menu_budget, cost_of_route, decisions,
                             feasible, law, legal_actions)
from common_virtual import (STAGE_HASHES, arguments, manifest, models, read_npz, sha,
                            verify_freeze, write_json)
from virtual_checks import (ObservedGenerator, checked_rollout, common_scientific_fields,
                            leaf_index, random_seed, serializable)
from virtual_single_path import rollout
import budget_control as physical_control
import budget_single_path as physical_path
from frozen_generator import terminal_layout


def fixture(route):
    weight, bias = np.zeros((96, 3)), np.zeros(3)
    if route == "":
        bias[:] = [3, 2, 1]
    elif route in ("T", "I"):
        bias[:] = [0, 2, -1] if route == "T" else [0, -1, 2]
        weight[90 if route == "T" else 91, 0] = 3
    else:
        bias[:] = [0, 2, 1] if route == "TI" else [0, 1, 2]
    return weight, bias


def complete_path_permitted(route, fee, budget):
    if 5792 + fee > budget:
        return False
    spent, used = 5792, [False, False]
    for letter in list(route) + ([""] if len(route) < 2 else []):
        action = {"": 0, "T": 1, "I": 2}[letter]
        if not legal_actions(used, spent, fee, budget)[action]:
            return False
        spent += fee + (0, 3200, 4928)[action]
        if action:
            used[action - 1] = True
    return spent <= budget


def qualify(args, records):
    data = read_npz(args.baseline / "prepared/train_inputs.npz")
    inputs, ids = data["x"][:2], data["id"][:2]
    boundaries = 0
    for budget in range(18001):
        for fee in (288, 1536):
            for route in ROUTES:
                expected = 5792 + 3200 * ("T" in route) + 4928 * ("I" in route) + fee * (1 if not route else 2)
                if complete_path_permitted(route, fee, budget) != (expected <= budget):
                    raise AssertionError("Physical route liability differs from complete integer fee")
                boundaries += 1
    law_checks = full_menu_laws = path_checks = full_menu_paths = rejected = fixtures = 0
    largest_error = 0.0
    for seed in SEEDS:
        generator, parameters = models(args, seed)
        tree, reference_laws, reference_paths = generator.tree(inputs), {}, {}
        layout = terminal_layout(tree)
        for policy in DYNAMIC:
            action = physical_control.decisions(generator, tree, parameters.get(policy), policy, 18000)
            reference_laws[policy] = law(tree, policy, 18000, action)
            for index, input_id in enumerate(ids):
                arm = "original" if policy == "original" else policy.split("_", 1)[1]
                old = physical_path.rollout(generator, inputs[index:index + 1], parameters.get(policy), arm,
                                           np.random.default_rng(random_seed(seed, input_id)), budget=18000)
                reference_paths[policy, index] = old
                records.append(dict(kind="old_18k_reference", seed=seed, input_id=int(input_id),
                                    policy=policy, output=serializable(old)))
        for budget in BUDGETS:
            for policy in DYNAMIC:
                if not feasible(policy, budget):
                    for index, input_id in enumerate(ids):
                        observed = ObservedGenerator(generator)
                        arm = "original" if policy == "original" else policy.split("_", 1)[1]
                        try:
                            rollout(observed, inputs[index:index + 1], parameters.get(policy), arm,
                                    np.random.default_rng(random_seed(seed, input_id)), budget=budget)
                        except BudgetUnavailable:
                            if observed.calls:
                                raise AssertionError("Admission rejection executed a neural layer")
                        else:
                            raise AssertionError("An unavailable physical request was admitted")
                        records.append(dict(kind="rejected", seed=seed, input_id=int(input_id), policy=policy,
                                            budget=budget, neural_calls=observed.calls))
                        rejected += 1
                    continue
                chosen = decisions(generator, tree, parameters.get(policy), policy, budget)
                mass, macs = law(tree, policy, budget, chosen)
                law_checks += 1
                if budget >= complete_menu_budget(policy):
                    if not all(np.array_equal(a, b) for a, b in zip((mass, macs), reference_laws[policy])):
                        raise AssertionError("Complete physical menu changed the old 18k law/costs")
                    full_menu_laws += 1
                for index, input_id in enumerate(ids):
                    out = checked_rollout(generator, inputs[index:index + 1], parameters.get(policy),
                                          policy, budget, random_seed(seed, input_id))
                    records.append(dict(kind="virtual_path", seed=seed, input_id=int(input_id), policy=policy,
                                        output=serializable(out)))
                    leaf = leaf_index(out)
                    error = float(np.max(np.abs(layout["image"][index, leaf] - out["image"])))
                    probability = float(np.prod([sample["probability"] for sample in out["samples"]]))
                    if (mass[index, leaf] <= 0 or macs[leaf] != out["macs"]
                            or layout["token"][index, leaf] != out["token"] or error > 1e-12
                            or abs(probability - mass[index, leaf]) > 1e-12):
                        raise AssertionError("Actual path is not supported by its exact virtual law")
                    largest_error = max(largest_error, error)
                    path_checks += 1
                    if budget >= complete_menu_budget(policy):
                        if common_scientific_fields(out) != common_scientific_fields(reference_paths[policy, index]):
                            raise AssertionError("Full-menu token/image/route/cost/decisions/RNG differ from old 18k")
                        full_menu_paths += 1
        for index, input_id in enumerate(ids):
            for route in ROUTES:
                for budget in (cost_of_route(route, 288) - 1, cost_of_route(route, 288)):
                    if not feasible("raw_blind", budget):
                        observed = ObservedGenerator(generator)
                        try:
                            rollout(observed, inputs[index:index + 1], fixture(route), "blind",
                                    np.random.default_rng(random_seed(seed, input_id)), budget=budget)
                        except BudgetUnavailable:
                            if observed.calls:
                                raise AssertionError("Exact admission boundary executed neural work")
                        else:
                            raise AssertionError("The below-STOP boundary was admitted")
                        records.append(dict(kind="boundary_rejected", seed=seed, input_id=int(input_id),
                                            requested_route=route, budget=budget, neural_calls=observed.calls))
                        rejected += 1
                        continue
                    out = checked_rollout(generator, inputs[index:index + 1], fixture(route), "raw_blind",
                                          budget, random_seed(seed, input_id))
                    records.append(dict(kind="route_fixture", seed=seed, input_id=int(input_id),
                                        requested_route=route, output=serializable(out)))
                    if (out["route"] == route) != (budget == cost_of_route(route, 288)):
                        raise AssertionError("Real mask failed to enforce a complete-route boundary")
                    fixtures += 1
    return dict(integer_boundary_checks=boundaries, feasible_laws_checked=law_checks,
        complete_menu_laws_equal_to_18k=full_menu_laws, actual_virtual_paths=path_checks,
        complete_menu_common_path_equalities=full_menu_paths, pre_neural_rejections=rejected,
        route_boundary_fixture_paths=fixtures, max_catalog_image_abs_error=largest_error,
        reused_training_input_ids=ids.tolist(), targets_read=False, targets_hashed=False,
        ignored_equality_metadata=["budget", "feature_budget", "additional_dispatch_linear_macs",
                                   "trace[*].physical_remaining_units"])


if __name__ == "__main__":
    args = arguments(__doc__)
    freeze = verify_freeze(args)
    args.output.mkdir(parents=True, exist_ok=False)
    records, report = [], dict(passed=False, source_freeze_sha256=freeze,
                              prepared_manifest_sha256=STAGE_HASHES["prepared"])
    try:
        report.update(qualify(args, records))
        if verify_freeze(args) != freeze:
            raise AssertionError("Published identity changed during qualification")
        report["passed"] = True
    except Exception:
        report["error"] = traceback.format_exc()
    finally:
        target = args.output / "records.json.gz"
        with target.open("xb") as handle:
            handle.write(gzip.compress(json.dumps(records, sort_keys=True, allow_nan=False).encode(), mtime=0))
        report.update(records=len(records), records_sha256=sha(target))
        write_json(args.output / "report.json", report)
        manifest(args.output, "qualification", freeze)
    print(json.dumps(report, sort_keys=True, allow_nan=False))
    raise SystemExit(0 if report["passed"] else 1)
