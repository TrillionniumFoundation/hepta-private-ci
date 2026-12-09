"""Exhaustive rational differentiation of complete random-STOP trees."""

from fractions import Fraction as F
import json
from pathlib import Path

from stopped_tree import (
    ComponentModel, WIDTH, ZERO, actor_gradient, dual, dot, enumerate_worlds,
    incorrect_flat_leaf_risk, incorrect_positive_income_padding,
    jensen_bias_bound, node_value, require, root_cluster_proper_risk,
    terminal_measure, terminals, vector_add, vector_scale,
)


POINTS = ((F(1, 3), F(1, 4), F(3, 4)),
          (F(2, 3), F(2, 5), F(1, 5)),
          (F(1, 2), F(1, 2), F(1, 2)))
TARGET = (F(2, 5), F(3, 5))


def weighted_spent(node):
    return (sum(weighted_spent(child) for child in node.children) / len(node.children)
            if node.children else F(node.spent))


def profile(point):
    model = ComponentModel(point)
    worlds = enumerate_worlds(model)
    population, population_law, path_cost = model.population()
    expected = dual(0)
    gradients = {name: ZERO for name in ("raw", "outside_subtree_baseline", "missing_STOP", "duplicated_prefix")}
    mean_law, wrong_mean_law = [F(), F()], [F(), F()]
    expected_cluster_risk = expected_wrong_flat_risk = expected_wrong_padding = F()
    expected_path_cost = expected_tree_cost = expected_outputs = expected_core = expected_actor = F()
    topology_counts = {}
    for world in worlds:
        probability = world.probability.value
        value = node_value(world.tree)
        expected += world.probability * value
        variants = {"raw": actor_gradient(world), "outside_subtree_baseline": actor_gradient(world, baseline=True),
                    "missing_STOP": actor_gradient(world, omit_stop=True),
                    "duplicated_prefix": actor_gradient(world, duplicate_prefix=True)}
        for name, gradient in variants.items():
            gradients[name] = vector_add(gradients[name], vector_scale(gradient, probability))
        score = ZERO
        for event in world.actor_events:
            score = vector_add(score, event.score)
        require(tuple(probability * value for value in score) == world.probability.derivative,
                "Actual unique decision scores do not differentiate the complete tree probability")
        labels = [leaf.terminal_label for leaf in terminals(world.tree)]
        measure = terminal_measure(world.tree)
        for i in range(2):
            mean_law[i] += probability * measure[i]
            wrong_mean_law[i] += probability * F(labels.count(i), len(labels))
        expected_cluster_risk += probability * root_cluster_proper_risk(world.tree, TARGET)
        expected_wrong_flat_risk += probability * incorrect_flat_leaf_risk(world.tree, TARGET)
        expected_wrong_padding += probability * incorrect_positive_income_padding(world.tree)
        expected_path_cost += probability * weighted_spent(world.tree)
        expected_tree_cost += probability * (world.core_calls + world.deliveries)
        expected_outputs += probability * world.deliveries
        expected_core += probability * world.core_calls
        expected_actor += probability * len(world.actor_events)
        key = (world.deliveries, len(world.actor_events))
        topology_counts[key] = topology_counts.get(key, F()) + probability
        require(all(leaf.spent <= model.initial_budget for leaf in terminals(world.tree)),
                "An actual complete output exceeded the declared hard budget")
    require(len(worlds) == 1156 and sum(w.probability.value for w in worlds) == 1,
            "The full variable-topology world population changed")
    require(gradients["raw"] == gradients["outside_subtree_baseline"] == expected.derivative,
            "The stopped whole-tree score or legal baseline changed the exact first derivative")
    require(gradients["missing_STOP"] != expected.derivative and gradients["duplicated_prefix"] != expected.derivative,
            "A known incorrect stopped-score construction escaped its negative control")
    require(all(value != 0 for value in expected.derivative), "A live conditional policy coordinate was unused")
    true_law = tuple(p.value for p in population_law)
    target_risk = dot(tuple(p - q for p, q in zip(true_law, TARGET, strict=True)),
                      tuple(p - q for p, q in zip(true_law, TARGET, strict=True)))
    require(tuple(mean_law) == true_law and expected_cluster_risk == target_risk,
            "Branch weights or independent-root-cluster proper risk lost its original population target")
    require(tuple(wrong_mean_law) != true_law and expected_wrong_flat_risk != target_risk,
            "The flat-leaf normalization/independence counterexample disappeared")
    bias = population.value - expected.value
    bound = jensen_bias_bound(model)
    require(F() <= bias <= bound and expected_wrong_padding < expected.value,
            "Conditional Jensen bound or absorbing STOP semantics failed")
    require(expected.derivative != population.derivative,
            "This component must expose the distinct finite-tree and population gradients")
    require(expected_path_cost == path_cost.value and expected_tree_cost == expected_core + expected_outputs,
            "Per-path feasibility and actual tree computation were conflated")
    return {
        "policy_coordinates": list(map(str, point)), "complete_worlds": len(worlds),
        "finite_tree_mean_inverse": str(expected.value), "population_inverse": str(population.value),
        "Jensen_downward_bias": str(bias), "uniform_Jensen_bias_upper": str(bound),
        "finite_tree_gradient": list(map(str, expected.derivative)),
        "raw_score_gradient": list(map(str, gradients["raw"])),
        "legal_outside_subtree_baseline_gradient": list(map(str, gradients["outside_subtree_baseline"])),
        "population_NDU_gradient": list(map(str, population.derivative)),
        "incorrect_missing_STOP_gradient": list(map(str, gradients["missing_STOP"])),
        "incorrect_duplicated_prefix_gradient": list(map(str, gradients["duplicated_prefix"])),
        "normalized_terminal_law": list(map(str, true_law)),
        "incorrect_uniform_flat_leaf_mean_law": list(map(str, wrong_mean_law)),
        "population_proper_risk": str(target_risk), "root_cluster_risk_expectation": str(expected_cluster_risk),
        "incorrect_flat_leaf_risk_expectation": str(expected_wrong_flat_risk),
        "incorrect_positive_income_after_STOP_mean_inverse": str(expected_wrong_padding),
        "topology_probability": [{"complete_outputs": k[0], "actual_actor_draws": k[1], "probability": str(v)}
                                 for k, v in sorted(topology_counts.items())],
        "expected_complete_path_service": str(expected_path_cost),
        "expected_actual_tree_service": str(expected_tree_cost),
        "expected_actual_core_calls": str(expected_core), "expected_actual_outputs": str(expected_outputs),
        "expected_actual_actor_draws": str(expected_actor),
        "hard_budget_per_output": 3,
        "negative_controls_detected": 6,
    }


def main():
    import sys
    destination = Path(sys.argv[1])
    rows = [profile(point) for point in POINTS]
    result = {"schema": "hepta.stopped-prefix-actor.exact-components.v1", "status": "passed",
              "profiles": rows, "total_complete_worlds": sum(row["complete_worlds"] for row in rows),
              "full_fraction_arithmetic": True, "neural_model_instantiations": 0,
              "random_draws": 0, "optimizer_updates": 0,
              "neural_dynamic_NDU_learning_qualified": False,
              "all_current_neural_or_historical_sources_modified": False}
    with destination.open("x") as handle:
        json.dump(result, handle, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps({"status": result["status"], "complete_worlds": result["total_complete_worlds"],
                      "neural_model_instantiations": 0, "negative_controls": 18}))


if __name__ == "__main__":
    main()
