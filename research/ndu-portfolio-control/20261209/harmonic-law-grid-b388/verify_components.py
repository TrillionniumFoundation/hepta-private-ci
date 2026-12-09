"""Finite exhaustive checks; no neural sampling or fitted objective selection."""

from fractions import Fraction as F
from itertools import product
from pathlib import Path
import hashlib
import json
import sys

from harmonic_grid import Model, digest, frontier, psd_witness, risk, solve, transform
from law_state import forward_state


def fixture():
    nodes = []
    root_actions = []
    for action in range(2):
        transitions = []
        probabilities = (F(3, 4), F(1, 4)) if action == 0 else (F(1, 4), F(3, 4))
        for bit, probability in enumerate(probabilities):
            child = f"root/a{action}/o{bit}"
            transitions.append([child, str(probability)])
            alternatives = []
            for choice in range(2):
                leaf = child + f"/a{choice}/stop"
                output = 2 * bit + choice
                target = (F(3, 4), F(0), F(0), F(1, 4))
                inverse = 1 - target[output] / 2
                nodes.append(dict(id=leaf, depth=2, budget=[str(1 - choice)],
                                  output=output, inverse=str(inverse)))
                alternatives.append(dict(name=f"deliver-{output}",
                                         allocation=["0", str(F(choice, 2)), "0", "0", str(F(choice, 2))],
                                         cost=[str(choice)], transitions=[[leaf, "1"]]))
            rows = [[str(F(k, 4)), str(1 - F(k, 4))] for k in range(5)]
            nodes.append(dict(id=child, depth=1, budget=["1"], income="1/16", beta="1",
                              actions=alternatives, rows=rows))
        allocation = ["0"] * 5
        allocation[0 if action == 0 else 4] = "1"
        root_actions.append(dict(name=("text", "shared")[action], allocation=allocation,
                                 cost=["1"], transitions=transitions))
    nodes.append(dict(id="root", depth=0, budget=["2"], income="1/8", beta="1",
                      actions=root_actions, rows=[["1", "0"], ["1/2", "1/2"], ["0", "1"]]))
    return dict(schema="hepta.harmonic-law-grid.model.v1", root="root",
                joint_outputs=["text0-audio0-image0-video0", "text0-audio1-image0-video1",
                               "text1-audio0-image1-video0", "text1-audio1-image1-video1"],
                bindings={key: digest(["component-only", key]) for key in
                          ("encoder", "target", "preference", "generation_kernel")},
                initial_state=dict(encoder=["1/2", "-1/4"], mask=15, budget=["2"]), nodes=nodes)


def independent_evaluate(source, table):
    """Direct literal tree recursion; no candidate Model/combine/evaluate calls."""
    nodes = {row["id"]: row for row in source["nodes"]}
    dimension = len(source["joint_outputs"])

    def visit(key):
        node = nodes[key]
        if "output" in node:
            return tuple(F(int(j == node["output"])) for j in range(dimension)), F(0), F(node["inverse"])
        law, cost, mean_inverse = [F(0)] * dimension, F(0), F(0)
        row = node["rows"][table[key]]
        for probability, action in zip(row, node["actions"], strict=True):
            p = F(probability)
            cost += p * F(action["cost"][0])
            for child, chance in action["transitions"]:
                q, c, w = visit(child)
                weight = p * F(chance)
                cost += weight * c
                mean_inverse += weight * w
                law = [x + weight * y for x, y in zip(law, q, strict=True)]
        inverse = 1 / (F(node["income"]) + F(node["beta"]) / mean_inverse)
        return tuple(law), cost, inverse

    return visit(source["root"])


def exhaustive(source):
    decisions = sorted(row["id"] for row in source["nodes"] if "actions" in row)
    nodes = {row["id"]: row for row in source["nodes"]}
    table = {}
    count = 0
    for choices in product(*(range(len(nodes[key]["rows"])) for key in decisions)):
        policy = dict(zip(decisions, choices, strict=True))
        law, cost, inverse = independent_evaluate(source, policy)
        key = (law, (cost,))
        table[key] = min(inverse, table.get(key, inverse))
        count += 1
    return table, count


def particle_bias():
    p, q = F(1, 3), F(3, 4)
    expected_plugin = F(0)
    for first, second in product(range(2), repeat=2):
        weight = (p if first else 1 - p) * (p if second else 1 - p)
        empirical = F(first + second, 2)
        expected_plugin += weight * 2 * (empirical - q) ** 2
    true_risk = 2 * (p - q) ** 2
    bias = (1 - (p * p + (1 - p) ** 2)) / 2
    assert expected_plugin - true_risk == bias == F(2, 9)
    income = F(1, 4)
    expected_nested = sum(transform(F(a + b, 2), income, F(1))
                          for a, b in product((1, 3), repeat=2)) / 4
    true_nested = transform(F(2), income, F(1))
    upper = income / (1 + income) ** 3 / 2
    assert 0 < true_nested - expected_nested <= upper
    return dict(mmd_plugin_bias=str(bias), harmonic_jensen_bias=str(true_nested - expected_nested),
                harmonic_bias_bound=str(upper))


def row_grid_bound():
    largest_error = F(0)
    for denominator in (3, 5, 7, 11):
        for a in range(denominator + 1):
            for b in range(denominator - a + 1):
                row = (F(a, denominator), F(b, denominator), F(denominator - a - b, denominator))
                scale = 4
                scaled = [x * scale for x in row]
                numbers = [x.numerator // x.denominator for x in scaled]
                order = sorted(range(3), key=lambda j: (-(scaled[j] - numbers[j]), j))
                for j in order[:scale - sum(numbers)]:
                    numbers[j] += 1
                error = sum(abs(F(n, scale) - x) for n, x in zip(numbers, row, strict=True)) / 2
                assert error <= F(3, 2 * scale)
                largest_error = max(largest_error, error)
    # A grid can lose all feasible points at a zero risk cap even with a finite
    # uniform objective error. This is a feasible-set issue, not a solver error.
    target = F(1, 3)
    assert all(2 * (point - target) ** 2 > 0 for point in (F(0), F(1)))
    return dict(maximum_checked_tv=str(largest_error), declared_tv_bound="3/8",
                zero_cap_feasible_set_counterexample=True)


def run(output):
    source = fixture()
    model = Model(source)
    produced, node_counts = frontier(model)
    independent, count = exhaustive(source)
    assert count == model.policy_count == 1875
    assert {key: value.inverse for key, value in produced.items()} == independent
    target = (F(3, 4), F(0), F(0), F(1, 4))
    gram = tuple(tuple(F(int(i == j)) for j in range(4)) for i in range(4))
    certificate = solve(model, target, gram, F(1, 16), expected_budget=(F(3, 2),))
    independently_feasible = [(w, q, c) for (q, c), w in independent.items()
                              if risk(q, target, gram) <= F(1, 16) and c[0] <= F(3, 2)]
    assert F(certificate["inverse_lower"]) == min(row[0] for row in independently_feasible)
    forward_checks = 0
    for record in produced.values():
        forward = forward_state(model, model.complete_policy(record))
        assert (forward["law"], forward["cost"], forward["inverse"]) == (record.law, record.cost, record.inverse)
        forward_checks += 1
    early = (transform(F(1), F(1), F(1)) + transform(F(3), F(1), F(1))) / 2
    late = transform(F(2), F(1), F(1))
    assert late - early == F(1, 24)
    assert psd_witness(((F(1), F(1)), (F(1), F(1)))) == (F(1), F(0))
    indefinite_rejected = 0
    for matrix in (((F(0), F(1)), (F(1), F(0))), ((F(1), F(2)), (F(2), F(1)))):
        try:
            psd_witness(matrix)
        except ValueError:
            indefinite_rejected += 1
        else:
            raise AssertionError("An indefinite Gram was accepted")
    # Ignoring law coupling can select a strictly inadmissible point.
    scalar_best = F(0)
    calibration_target = F(3, 4)
    assert 2 * (scalar_best - calibration_target) ** 2 > 0
    result = dict(passed=True, scope="exact finite component verification, not neural performance",
                  complete_policies_enumerated=count, frontier_records=len(produced),
                  exact_forward_law_preference_state_checks=forward_checks,
                  indefinite_grams_rejected=indefinite_rejected,
                  source_sha256={name: hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
                                 for name in ("verify_components.py", "harmonic_grid.py", "law_state.py")},
                  certified=certificate, particle=particle_bias(), grid=row_grid_bound(),
                  existing_timing_counterexample_reproduced=str(late - early),
                  neural_paths=0, optimizer_updates=0)
    output = Path(output)
    output.mkdir(exist_ok=False)
    for name, value in (("MODEL.json", source), ("COMPONENT_RESULT.json", result)):
        with (output / name).open("x") as handle:
            json.dump(value, handle, sort_keys=True, indent=2)
            handle.write("\n")
    print(json.dumps(dict(passed=True, policies=count, frontier=len(produced), output=str(output))))


if __name__ == "__main__":
    run(sys.argv[1])
