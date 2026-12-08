"""Exact finite law-control/coupling witnesses; no external or neural imports."""

from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path


Q = (F(1, 4), F(3, 4))
STATES = (0, 1)


def encoded(value):
    if isinstance(value, F):
        return {"numerator": value.numerator, "denominator": value.denominator}
    if isinstance(value, dict):
        return {str(key): encoded(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [encoded(item) for item in value]
    return value


def kernel(a, b):
    return F(a == b)


def risk(p):
    return sum((p[s] - Q[s]) ** 2 for s in STATES)


def product_pair(p):
    return {(i, j): p[i] * p[j] for i, j in itertools.product(STATES, repeat=2)}


def pair_expectation(student_pair):
    assert sum(student_pair.values()) == 1
    left = tuple(sum(v for (i, _), v in student_pair.items() if i == s) for s in STATES)
    right = tuple(
        sum(v for (_, j), v in student_pair.items() if j == s) for s in STATES
    )
    assert left == right
    target_pair = product_pair(Q)
    terms = []
    for (z0, z1), pz in student_pair.items():
        for (y0, y1), py in target_pair.items():
            raw = kernel(z0, z1) + kernel(y0, y1)
            raw -= sum(kernel(z, y) for z in (z0, z1) for y in (y0, y1)) / 2
            assert -2 <= raw <= 2 and 3 + raw > 0
            terms.append(
                {
                    "student": [z0, z1],
                    "target": [y0, y1],
                    "probability": pz * py,
                    "risk": raw,
                }
            )
    expectation = sum(row["probability"] * row["risk"] for row in terms)
    marginal = left[1]
    match = sum(v for (i, j), v in student_pair.items() if i == j)
    formula = match - 2 * sum(left[s] * Q[s] for s in STATES) + sum(v * v for v in Q)
    assert expectation == formula
    return {
        "pair": [[list(key), value] for key, value in sorted(student_pair.items())],
        "marginal_one": marginal,
        "marginal_proper_risk": risk(left),
        "actual_U_statistic_expectation": expectation,
        "flat_reciprocal_NDU": 1 / (3 + expectation),
        "full_events": terms,
    }


def coupling_checks():
    witnesses = {
        "correct_iid": product_pair(Q),
        "wrong_uniform_anti": {
            (0, 0): F(0),
            (0, 1): F(1, 2),
            (1, 0): F(1, 2),
            (1, 1): F(0),
        },
        "correct_marginal_anti": {
            (0, 0): F(0),
            (0, 1): F(1, 4),
            (1, 0): F(1, 4),
            (1, 1): F(1, 2),
        },
        "shared_policy_correct_marginal": {
            (0, 0): F(1, 4),
            (0, 1): F(0),
            (1, 0): F(0),
            (1, 1): F(3, 4),
        },
    }
    actual = {name: pair_expectation(pair) for name, pair in witnesses.items()}
    assert actual["correct_iid"]["actual_U_statistic_expectation"] == 0
    assert actual["wrong_uniform_anti"]["actual_U_statistic_expectation"] == -F(3, 8)
    assert actual["correct_marginal_anti"]["actual_U_statistic_expectation"] == -F(1, 8)
    assert actual["shared_policy_correct_marginal"][
        "actual_U_statistic_expectation"
    ] == F(3, 8)
    assert actual["wrong_uniform_anti"]["flat_reciprocal_NDU"] == F(8, 21)
    vertices = [
        {(0, 0): F(1), (0, 1): F(0), (1, 0): F(0), (1, 1): F(0)},
        witnesses["wrong_uniform_anti"],
        {(0, 0): F(0), (0, 1): F(0), (1, 0): F(0), (1, 1): F(1)},
    ]
    vertex_values = [
        pair_expectation(pair)["actual_U_statistic_expectation"] for pair in vertices
    ]
    assert vertex_values == [F(9, 8), -F(3, 8), F(1, 8)]
    components = [(F(1, 4), F(0)), (F(1, 2), F(1, 2)), (F(1, 4), F(1))]
    mean = sum(weight * p for weight, p in components)
    average_risk = sum(weight * risk((1 - p, p)) for weight, p in components)
    dispersion = sum(weight * 2 * (p - mean) ** 2 for weight, p in components)
    assert average_risk == risk((1 - mean, mean)) + dispersion
    assert (average_risk, dispersion) == (F(3, 8), F(1, 4))
    return {
        "cases": actual,
        "exchangeable_coupling_polytope_three_vertex_risks": vertex_values,
        "shared_prefix_identity": {
            "mixture_probability_one": mean,
            "average_component_risk": average_risk,
            "mixture_risk": risk((1 - mean, mean)),
            "embedding_variance": dispersion,
        },
    }


def flow(policy):
    """Policy[t][s] is the flip probability, sampled locally per request."""
    law = (F(1), F(0))
    laws, occupations = [law], []
    cost = F(0)
    for table in policy:
        row = {
            (s, a): law[s] * (table[s] if a else 1 - table[s])
            for s in STATES
            for a in STATES
        }
        assert all(v >= 0 for v in row.values()) and sum(row.values()) == 1
        assert all(sum(row[s, a] for a in STATES) == law[s] for s in STATES)
        law = tuple(
            sum(v for (s, a), v in row.items() if s ^ a == destination)
            for destination in STATES
        )
        cost += sum(v for (_, a), v in row.items() if a)
        occupations.append(row)
        laws.append(law)
    return laws, occupations, cost


def linear_bellman(terminal, multiplier):
    values = [tuple(terminal)]
    for _ in range(2):
        tail = values[-1]
        values.append(
            tuple(min(multiplier * a + tail[s ^ a] for a in STATES) for s in STATES)
        )
    return list(reversed(values))


def deterministic_policies():
    return [
        ((F(bits[0]), F(bits[1])), (F(bits[2]), F(bits[3])))
        for bits in itertools.product(STATES, repeat=4)
    ]


def candidate_certificate(policy, multiplier):
    laws, occupation, cost = flow(policy)
    p = laws[-1]
    gradient = tuple(2 * (p[s] - Q[s]) for s in STATES)
    candidate_linear = sum(gradient[s] * p[s] for s in STATES) + multiplier * cost
    values = linear_bellman(gradient, multiplier)
    brute_linear = []
    deterministic = []
    for competitor in deterministic_policies():
        comp_law, _, comp_cost = flow(competitor)
        linear = (
            sum(gradient[s] * comp_law[-1][s] for s in STATES) + multiplier * comp_cost
        )
        objective = risk(comp_law[-1]) + multiplier * comp_cost
        brute_linear.append(linear)
        deterministic.append(
            {
                "policy": competitor,
                "terminal": comp_law[-1],
                "cost": comp_cost,
                "risk": risk(comp_law[-1]),
                "objective": objective,
                "linearized": linear,
            }
        )
    assert len(deterministic) == 16 and min(brute_linear) == values[0][0]
    gap = candidate_linear - values[0][0]
    assert gap >= 0
    return {
        "policy": policy,
        "laws": laws,
        "occupation": [
            [[list(key), value] for key, value in sorted(row.items())]
            for row in occupation
        ],
        "cost": cost,
        "risk": risk(p),
        "multiplier": multiplier,
        "penalized_objective": risk(p) + multiplier * cost,
        "terminal_gradient": gradient,
        "linear_bellman": values,
        "candidate_linearized_objective": candidate_linear,
        "linearization_gap": gap,
        "all_16_deterministic_policies": deterministic,
    }


def control_checks():
    penalized = candidate_certificate(((F(1, 4), F(0)), (F(1, 2), F(0))), F(1, 2))
    assert penalized["laws"] == [(F(1), F(0)), (F(3, 4), F(1, 4)), (F(3, 8), F(5, 8))]
    assert penalized["cost"] == F(5, 8) and penalized["risk"] == F(1, 32)
    assert (
        penalized["penalized_objective"] == F(11, 32)
        and penalized["linearization_gap"] == 0
    )
    assert min(
        row["objective"] for row in penalized["all_16_deterministic_policies"]
    ) == F(5, 8)
    penalized["global_optimum_NDU_c0_3"] = 1 / (3 + penalized["penalized_objective"])
    assert penalized["global_optimum_NDU_c0_3"] == F(32, 107)
    constrained = candidate_certificate(((F(1, 4), F(0)), (F(1, 3), F(0))), F(1))
    budget = F(1, 2)
    assert constrained["cost"] == budget and constrained["risk"] == F(1, 8)
    constrained["budget"] = budget
    constrained["dual_gap_bound"] = constrained["linearization_gap"] + constrained[
        "multiplier"
    ] * (budget - constrained["cost"])
    assert constrained["dual_gap_bound"] == 0
    constrained["global_optimum_NDU_c0_3"] = 1 / (3 + constrained["risk"])
    assert constrained["global_optimum_NDU_c0_3"] == F(8, 25)
    return {"penalized": penalized, "expected_budget_constrained": constrained}


def main():
    output = Path(__file__).resolve().parent / "EXACT_RESULT_V1.json"
    result = {
        "schema": "hepta.finite-law-control.exact-witness.v1",
        "status": "passed",
        "arithmetic": "fractions.Fraction",
        "checker_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "target_one": Q[1],
        "coupling": coupling_checks(),
        "dynamic_control": control_checks(),
        "neural_forwards": 0,
        "autograd_calls": 0,
        "optimizer_steps": 0,
        "actual_Hepta_dynamics_qualified": False,
        "scope": "Exact finite counterexamples and global flow certificates, under the separately stated assumptions.",
    }
    raw = (json.dumps(encoded(result), sort_keys=True, indent=2) + "\n").encode()
    with output.open("xb") as stream:
        stream.write(raw)
    print(
        json.dumps(
            {
                "path": str(output),
                "bytes": len(raw),
                "sha256": hashlib.sha256(raw).hexdigest(),
                "status": result["status"],
            },
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
