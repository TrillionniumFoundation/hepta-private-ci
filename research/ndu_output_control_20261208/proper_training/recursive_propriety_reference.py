"""Independent exact two-level NDU/propriety and conjugation reference.

The target is independent of generation. Original and conjugated aggregators
are evaluated on complete finite outcome trees. No neural/RNG/optimizer call.
"""

from fractions import Fraction as F
from itertools import product
import argparse
import hashlib
import json
from pathlib import Path

from proper_harmonic_reference import Dual, ZERO, derivative, encode, lift, plain, variable


PARENT_SHA = "91b8843d069f457ec0cd63350f1a96c1bf0e74c9210b40cf1bfd459475b0daf6"


def delta(i, j):
    return F(i == j)


def outcomes(p, q):
    P, Q = (p, 1-p), (q, 1-q)
    return [{"target": t, "first": i, "second": j,
             "mass": P[t]*Q[i]*Q[j],
             "S": delta(i, t)+delta(j, t)-delta(i, j),
             "G": 6/(5-delta(i, t)-delta(j, t)+delta(i, j))}
            for t, i, j in product(range(2), repeat=3)]


def evaluate_tree(p, q, partition, *, flow=F(1, 2), beta=F(1, 2)):
    rows = outcomes(p, q)
    grouped = {}
    for row in rows:
        key = tuple(row[name] for name in partition)
        grouped.setdefault(key, []).append(row)
    root_mass = 0
    root_conjugated_mass = 0
    root_q = sum(row["mass"]/row["G"] for row in rows)
    nodes = []
    for key, group in sorted(grouped.items()):
        mass = sum(row["mass"] for row in group)
        if plain(mass) == 0:
            if derivative(mass) != ZERO:
                raise ValueError("No one-sided zero-mass boundary derivative claim")
            continue
        conditional_q = sum(row["mass"]/row["G"] for row in group)/mass
        U1 = flow+beta/conditional_q
        root_mass += mass/U1
        root_conjugated_mass += mass*beta/(U1-flow)
        nodes.append({"key": key, "mass": mass, "q": conditional_q, "U1": U1})
    original = F(1, 2)+F(1, 2)/root_mass
    conjugated = F(1, 2)+F(1, 2)/root_conjugated_mass
    collapsed = F(1, 2)+F(1, 2)/root_q
    assert plain(conjugated) == plain(collapsed) and derivative(conjugated) == derivative(collapsed)
    return {"original": original, "conjugated": conjugated, "global_q": root_q,
            "original_denominator": root_mass, "nodes": nodes}


def positive_flow_counterexample():
    p, qstar = F(3, 4), F(63, 86)
    truth = evaluate_tree(p, variable(p), ("first", "second"))
    optimum = evaluate_tree(p, variable(qstar), ("first", "second"))
    expected_q = {(0, 0): F(3, 4), (0, 1): F(2, 3),
                  (1, 0): F(2, 3), (1, 1): F(11, 12)}
    assert {tuple(node["key"]): plain(node["q"]) for node in truth["nodes"]} == expected_q
    assert plain(truth["original"]) == F(5931, 5422)
    assert plain(optimum["original"]) == F(198, 181)
    assert plain(optimum["original"]-truth["original"]) == F(45, 981382)
    assert derivative(truth["original"])[0] == F(-38640, 7349521)
    assert derivative(optimum["original"])[0] == 0
    assert derivative(truth["conjugated"])[0] == 0
    assert plain(truth["conjugated"]) > plain(optimum["conjugated"])
    a, b, c = F(6, 7), F(22, 23), F(4, 5)
    assert (b-c)/(a+b-2*c) == qstar and a+b-2*c == F(172, 805) > 0
    for q in (F(i, 8) for i in range(9)):
        actual = evaluate_tree(p, q, ("first", "second"))
        assert plain(actual["original_denominator"]) == a*q*q+b*(1-q)**2+2*c*q*(1-q)
        assert plain(actual["original"]) <= plain(optimum["original"])
    coarse = evaluate_tree(p, p, ())
    assert plain(coarse["original"]) == F(153, 140)
    assert plain(coarse["original"]) != plain(truth["original"])
    return {"P_A": p, "unique_original_optimum_Q_A": qstar,
        "truth": truth, "original_optimum": optimum,
        "positive_quadratic_coefficient": a+b-2*c,
        "same_terminal_law_different_information_timing": {"coarse": coarse["original"], "fine": truth["original"]},
        "target_used_in_generation_or_prefix": False,
        "complete_terminal_outcomes_per_model": 8}


def positive_flow_family():
    rows = []
    for p, flow in product((F(1, 6), F(1, 4), F(1, 3), F(1, 2), F(2, 3), F(3, 4), F(5, 6)),
                           (F(0), F(1, 100), F(1, 2), F(1), F(10))):
        beta = F(1, 2)
        qa, qb, qc = 1-p/3, F(2, 3)+p/3, F(2, 3)
        phi = lambda x: x/(flow*x+beta)
        a, b, c = phi(qa), phi(qb), phi(qc)
        qstar = (b-c)/(a+b-2*c)
        denominator = (1-p)*(flow*qb+beta)+p*(flow*qa+beta)
        bias = p*(1-p)*flow*(1-2*p)/(3*denominator)
        assert qstar-p == bias
        true = evaluate_tree(p, variable(p), ("first", "second"), flow=flow)
        optimum = evaluate_tree(p, variable(qstar), ("first", "second"), flow=flow)
        assert derivative(optimum["original"])[0] == 0
        assert (qstar == p) == (flow == 0 or p == F(1, 2))
        assert plain(optimum["original"]) >= plain(true["original"])
        rows.append({"P_A": p, "positive_flow": flow, "optimum_Q_A": qstar,
                     "bias": bias, "truth_derivative": derivative(true["original"])[0]})
    return rows


def conjugated_tower():
    checks = 0
    for p, q, partition in product((F(1, 4), F(1, 2), F(3, 4)),
                                   (F(1, 5), F(2, 5), F(3, 5), F(4, 5)),
                                   ((), ("first",), ("first", "second"), ("target",))):
        result = evaluate_tree(p, variable(q), partition)
        expected = F(1, 2)+F(1, 2)/result["global_q"]
        assert plain(result["conjugated"]) == plain(expected)
        assert derivative(result["conjugated"]) == derivative(expected)
        checks += 1
    return {"value_and_gradient_partition_checks": checks,
            "partitions": ["trivial", "first_output", "two_outputs", "target_only_evaluator_information"],
            "target_only_partition_does_not_enter_generator": True,
            "different_aggregator_than_original_positive_flow_NDU": True}


def exogenous_conditional_sufficiency():
    target_laws, weights = (F(3, 4), F(1, 2)), (F(1, 3), F(2, 3))
    def value(qs):
        reciprocal = 0
        for p, q, weight in zip(target_laws, qs, weights):
            qlocal = evaluate_tree(p, q, ())["global_q"]
            local = F(1, 2)+F(1, 2)/qlocal
            reciprocal += weight/local
        return F(1, 2)+F(1, 2)/reciprocal
    optimum = value(target_laws)
    candidates = list(product((F(i, 4) for i in range(5)), repeat=2))
    for qs in candidates:
        actual = value(qs)
        assert plain(actual) <= plain(optimum)
        assert (plain(actual) == plain(optimum)) == (qs == target_laws)
    return {"fixed_exogenous_state_weights": weights, "true_conditional_laws": target_laws,
            "candidate_law_pairs": len(candidates), "unique_grid_optimum": target_laws,
            "state_law_and_flow_independent_of_generator_and_policy": True,
            "target_distribution_averaged_inside_each_local_reciprocal": True}


def run():
    parent = Path(__file__).with_name("proper_harmonic_reference.py")
    assert hashlib.sha256(parent.read_bytes()).hexdigest() == PARENT_SHA
    result = {"profile": "hepta.recursive-propriety-boundary.exact-reference.v1", "status": "passed",
        "neural_calls": 0, "random_draws": 0, "optimizer_updates": 0, "TRAIN_DEV_TEST_opened": False,
        "positive_flow_counterexample": positive_flow_counterexample(),
        "positive_flow_family": positive_flow_family(), "conjugated_tower": conjugated_tower(),
        "exogenous_conditional_sufficiency": exogenous_conditional_sufficiency(),
        "parent_source_sha256": PARENT_SHA,
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    return encode(result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = run()
    output = Path(args.output)
    with output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, sort_keys=True, indent=2, ensure_ascii=False)
        stream.write("\n")
    print(json.dumps({"status": "passed", "output": str(output),
                     "sha256": hashlib.sha256(output.read_bytes()).hexdigest()}))
