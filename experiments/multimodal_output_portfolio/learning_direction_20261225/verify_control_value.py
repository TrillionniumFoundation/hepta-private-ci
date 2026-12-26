"""Enumerate a finite information-acquisition illustration; no learned model."""

import argparse
import itertools
import json
import math
from pathlib import Path


OUTPUTS = tuple(itertools.product((0, 1), repeat=2))
QUERY_COST = 0.08
CONTROL_COST = 0.02


def ce(values, probabilities, eta):
    if eta == 0:
        return math.fsum(p * v for p, v in zip(probabilities, values))
    shift = min(values)
    return shift - math.log(
        math.fsum(p * math.exp(-eta * (v - shift)) for p, v in zip(probabilities, values))
    ) / eta


def score(output, truth):
    correct = sum(x == y for x, y in zip(output, truth))
    return (0.0, 0.25, 1.0)[correct]


def observe(state, action, truth):
    # The controller never receives truth. It becomes visible only through this
    # explicitly defined, paid observation kernel after its action is selected.
    return truth if action == state else None


def optimal_output(signal, eta):
    posterior = OUTPUTS if signal is None else (signal,)
    probabilities = [1 / len(posterior)] * len(posterior)
    return max(
        OUTPUTS,
        key=lambda output: ce([score(output, y) for y in posterior], probabilities, eta),
    )


def conditional_value(state, action, eta, controller_cost=0.0):
    query_cost = 0.0 if action == "emit" else QUERY_COST
    returns = []
    for truth in OUTPUTS:
        signal = observe(state, action, truth)
        output = optimal_output(signal, eta)
        returns.append(score(output, truth) - query_cost - controller_cost)
    return ce(returns, [0.25] * 4, eta)


def run():
    rows = []
    for eta in (0.0, 1.0, 4.0):
        table = {
            action: [conditional_value(state, action, eta) for state in ("A", "B")]
            for action in ("emit", "A", "B")
        }
        static_values = {a: ce(v, [0.5, 0.5], eta) for a, v in table.items()}
        selected_actions = {
            state: max(table, key=lambda action: table[action][index])
            for index, state in enumerate(("A", "B"))
        }
        assert selected_actions == {"A": "A", "B": "B"}
        free_control = [max(table[a][i] for a in table) for i in range(2)]
        paid_control = [v - CONTROL_COST for v in free_control]
        dynamic = ce(paid_control, [0.5, 0.5], eta)
        best_static = max(static_values.values())
        no_information = table["emit"][0]
        assert math.isclose(no_information, table["emit"][1], abs_tol=1e-14)
        assert math.isclose(ce(free_control, [0.5, 0.5], eta), 1 - QUERY_COST, abs_tol=1e-14)
        assert math.isclose(dynamic, 1 - QUERY_COST - CONTROL_COST, abs_tol=1e-14)
        assert dynamic > best_static
        # Revealing more information is non-degrading before costs, and ignoring
        # an uninformative signal preserves the original output law exactly.
        assert 1 >= no_information
        assert math.isclose(table["A"][1] + QUERY_COST, no_information, abs_tol=1e-14)
        assert math.isclose(table["B"][0] + QUERY_COST, no_information, abs_tol=1e-14)
        rows.append({
            "eta": eta,
            "conditional_table": table,
            "static_root_values": static_values,
            "selected_actions_from_observed_state_only": selected_actions,
            "best_static_root": best_static,
            "free_controller_root": ce(free_control, [0.5, 0.5], eta),
            "paid_dynamic_root": dynamic,
            "paid_dynamic_minus_best_static": dynamic - best_static,
            "uniform_controller_cost_threshold": 1 - QUERY_COST - best_static,
            "perfect_information_value_before_cost": 1 - no_information,
        })
    correlated_cost_checks = []
    for eta in (1.0, 4.0):
        # One output action, no observed signal: r=Y and C=Y on the same
        # outcome. Collapsing r to CE(r) before combining C loses correlation.
        truth = (0.0, 1.0)
        base_value = ce(truth, [0.5, 0.5], eta)
        actual_joint = ce([y - y for y in truth], [0.5, 0.5], eta)
        invalid_separation = ce([base_value - y for y in truth], [0.5, 0.5], eta)
        assert actual_joint == 0.0
        assert invalid_separation < 0.0
        correlated_cost_checks.append({
            "eta": eta,
            "actual_joint_net_ce": actual_joint,
            "invalid_separated_ce": invalid_separation,
        })
    return {
        "scope": "Exact finite illustration of information value; no training or natural-media experiment",
        "query_cost": QUERY_COST,
        "controller_cost": CONTROL_COST,
        "truth_atoms_per_context": len(OUTPUTS),
        "contexts": 2,
        "all_assertions_passed": True,
        "correlated_cost_counterexamples": correlated_cost_checks,
        "rows": rows,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = run()
    data = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(data)
    print(data, end="")
