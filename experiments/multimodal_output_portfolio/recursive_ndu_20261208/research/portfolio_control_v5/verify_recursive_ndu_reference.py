"""Independent exact arithmetic audit; imports no candidate kernel or solver."""

from fractions import Fraction as F
from itertools import product
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
RESULT = ROOT / "portfolio_math/FINITE_RECURSIVE_NDU_RESULT.json"
NAMES = (
    "STOP",
    "REFINE_TEXT_AND_DELIVER",
    "REFINE_IMAGE_AND_DELIVER",
    "BALANCED_AND_DELIVER",
    "QUERY",
)


def assert_equal(actual, expected):
    assert F(actual) == expected, (actual, expected)


def terminal(state, action):
    """Hand-reconstructed law and direct closed-form conditional utility."""
    if action == 0:
        return F(1), [(F(1), F(1))]
    if action == 3:
        return F(3, 2), [(F(1), F(2))]
    p = F(1, 2) if state == -1 else F(3, 4) if action - 1 == state else F(1, 4)
    # H(9,1;p,1-p)=9/(9-8p); instant and beta both 1/2.
    return F(1, 2) + F(9, 2) / (9 - 8 * p), [(p, F(9)), (1 - p, F(1))]


def policy(a, b, c):
    if a != 4:
        u, leaves = terminal(-1, a)
        paths = [(prob, value, 1, (NAMES[a],)) for prob, value in leaves]
        tree = (NAMES[a],)
    else:
        u0, leaf0 = terminal(0, b)
        u1, leaf1 = terminal(1, c)
        u = F(7, 4) * u0 * u1 / (u0 + u1)
        paths = [
            (prob / 2, value, 2, ("QUERY", NAMES[action]))
            for action, leaves in ((b, leaf0), (c, leaf1))
            for prob, value in leaves
        ]
        tree = ("QUERY", NAMES[b], NAMES[c])
    shortfall = sum((prob for prob, value, _, _ in paths if value < 2), F(0))
    cost = sum((prob * credits for prob, _, credits, _ in paths), F(0))
    return u, shortfall, cost, paths, tree


def main():
    raw = RESULT.read_bytes()
    assert (
        hashlib.sha256(raw).hexdigest()
        == "0d7299f92b90d6a0f896bb1a34824ea7e03b99acb37142be9647bf2bf384e4f5"
    )
    result = json.loads(raw)
    expected = [policy(*actions) for actions in product(range(5), range(4), range(4))]
    assert len(result["policies"]) == len(expected) == 80
    unique_trees = {}
    leaves_checked = 0
    for index, (row, independent) in enumerate(
        zip(result["policies"], expected, strict=True)
    ):
        u, a, cost, paths, tree = independent
        assert row["id"] == f"policy-{index:03d}"
        assert_equal(row["utility"], u)
        assert_equal(row["shortfall"], a)
        assert_equal(row["expected_cost"], cost)
        assert row["maximum_path_cost"] == max(p[2] for p in paths)
        actual_paths = [
            (
                F(p["probability"]),
                F(p["terminal_utility"]),
                p["cost"],
                tuple(p["actions"]),
            )
            for p in row["complete_terminal_law"]
        ]
        assert actual_paths == paths
        for p in row["complete_terminal_law"]:
            assert (
                p["delivered"] == ["text", "image"] and p["duration"] == p["cost"] <= 2
            )
            assert_equal(p["shortfall"], F(F(p["terminal_utility"]) < 2))
        assert sum(p[0] for p in paths) == 1
        unique_trees[tree] = (u, a, cost)
        leaves_checked += len(paths)
    assert len(unique_trees) == 4 + 4 * 4 == 20
    assert max(u for u, *_ in expected) == F(7, 4)
    assert max(
        u for tree, (u, a, c) in unique_trees.items() if tree[0] != "QUERY"
    ) == F(3, 2)
    for row, state in zip(result["bellman_nodes"], (-1, 0, 1), strict=True):
        values = [terminal(state, a)[0] for a in range(4)]
        if state == -1:
            values.append(F(7, 4))
        assert [F(item["value"]) for item in row["action_values"]] == values
        assert_equal(row["value"], max(values))
        assert row["chosen_action"] == NAMES[values.index(max(values))]
    dual_checks = 0
    for row in result["constrained_root_coin_solutions"]:
        cap = F(row["cap"])
        optimum = F(2, 3) - F(8, 21) * min(cap, F(1, 4))
        multiplier = F(8, 21) if cap < F(1, 4) else F(0)
        assert_equal(row["inverse_utility_objective"], optimum)
        assert_equal(row["utility"], 1 / optimum)
        assert_equal(row["lambda_inverse_utility_units"], multiplier)
        slacks = [1 / u + multiplier * (a - cap) - optimum for u, a, *_ in expected]
        assert min(slacks) == 0
        assert all(slack >= 0 for slack in slacks)
        dual_checks += len(slacks)
        support = [
            (int(p["policy_id"].split("-")[1]), F(p["weight"])) for p in row["support"]
        ]
        assert sum(w for _, w in support) == 1
        assert sum(w / expected[i][0] for i, w in support) == optimum
        shortfall = sum(w * expected[i][1] for i, w in support)
        assert shortfall <= cap
        assert_equal(row["shortfall"], shortfall)
    assert dual_checks == 400
    # Independent scalar witnesses, with no candidate harmonic helper.
    early = 1 / (F(1, 2) / 1 + F(1, 2) / 5)
    late = F(1, 2) + F(1, 2) / (F(1, 2) / 1 + F(1, 2) / 9)
    assert (early, late) == (F(5, 3), F(7, 5))
    k1 = F(1, 2) + F(9, 2)
    k2 = F(1, 4) + F(1, 2) * F(9, 5) + F(9, 4)
    assert (k1, k2) == (F(5), F(17, 5))
    h = F(8, 5)
    derivatives = (h * h * F(1, 2), h * h * F(1, 2) / 16)
    assert derivatives == (F(32, 25), F(2, 25)) and sum(derivatives) == F(34, 25)
    counter = result["counterexamples"]
    assert_equal(
        counter["same_terminal_distribution_different_information_timing"][
            "early_resolution_utility"
        ],
        early,
    )
    assert_equal(
        counter["same_terminal_distribution_different_information_timing"][
            "late_resolution_utility"
        ],
        late,
    )
    assert_equal(counter["conditional_plugin_bias"]["expected_K1_plugin"], k1)
    assert_equal(counter["conditional_plugin_bias"]["expected_K2_plugin"], k2)
    assert [
        F(x)
        for x in counter["continuation_sensitivity_not_a_probability_tilt"][
            "derivatives"
        ]
    ] == list(derivatives)
    summary = {
        "schema": "hepta.independent-recursive-ndu-fraction-review.v1",
        "candidate_result_sha256": hashlib.sha256(raw).hexdigest(),
        "candidate_solver_imported": False,
        "complete_markov_tables_rebuilt": 80,
        "distinct_root_history_trees_rebuilt": len(unique_trees),
        "complete_terminal_outcomes_checked": leaves_checked,
        "all_bellman_nodes_checked": 3,
        "dual_inequalities_checked": dual_checks,
        "caps_checked": 5,
        "optimal_deterministic_utility": "7/4",
        "best_no_query_utility": "3/2",
        "constrained_cap_one_eighth_utility": "21/13",
        "counterexample_scalar_values_independently_recomputed": True,
        "scope": "registered finite harmonic profile and single independent root policy coin class",
        "physical_cost_scope": "exact hard pathwise credits and duration; no additional monetary penalty",
        "general_NDU_global_optimality_claimed": False,
        "Q32_parity_claimed": False,
        "new_neural_requests": 0,
        "new_optimizer_updates": 0,
        "passed": True,
    }
    out = ROOT / "audit/FINITE_RECURSIVE_NDU_INDEPENDENT_REVIEW.json"
    out.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, sort_keys=True))


if __name__ == "__main__":
    main()
