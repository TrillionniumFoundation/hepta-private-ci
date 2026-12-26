"""Deterministic exact qualification; synthetic algebra, no model-quality claims."""
import argparse
import hashlib
import itertools
import json
import platform
import random
import sys
import time
from dataclasses import replace
from fractions import Fraction as F
from pathlib import Path

from affine_transport import (
    AffineShard, Contract, add, global_solve, identity, infinity_norm, inverse,
    local_solve, matrix, merge_endpoints, multiply, perturbation_budget, scale,
    solve_spd, transpose,
)


def encode(value):
    if isinstance(value, F):
        return str(value)
    if isinstance(value, (tuple, list)):
        return [encode(x) for x in value]
    if isinstance(value, dict):
        return {k: encode(v) for k, v in value.items()}
    return value


def oracle(rows, targets, precision, prior):
    """Independent raw-row equations and Gauss-Jordan elimination."""
    n, d, q = len(rows), len(rows[0]), len(targets[0])
    equations = []
    for i in range(d):
        left = [sum((rows[s][i] * rows[s][j] for s in range(n)), F(0))
                + precision[i][j] for j in range(d)]
        right = [sum((rows[s][i] * targets[s][a] for s in range(n)), F(0))
                 + sum((precision[i][j] * prior[j][a] for j in range(d)), F(0))
                 for a in range(q)]
        equations.append(left + right)
    for i in range(d):
        pivot = next(j for j in range(i, d) if equations[j][i])
        equations[i], equations[pivot] = equations[pivot], equations[i]
        divisor = equations[i][i]
        for c in range(i, d + q):
            equations[i][c] /= divisor
        for j in range(d):
            if j == i:
                continue
            factor = equations[j][i]
            for c in range(i, d + q):
                equations[j][c] -= factor * equations[i][c]
    return tuple(tuple(row[d:]) for row in equations)


def stationarity(rows, targets, precision, prior, weights):
    d, q = len(weights), len(weights[0])
    for i in range(d):
        for a in range(q):
            gradient = sum((row[i] * (sum((row[j] * weights[j][a]
                                          for j in range(d)), F(0)) - target[a])
                            for row, target in zip(rows, targets)), F(0))
            gradient += sum((precision[i][j] * (weights[j][a] - prior[j][a])
                             for j in range(d)), F(0))
            if gradient:
                raise AssertionError("raw-row stationarity failed")


def affine_map(features, index):
    a = [[F(0)] * (features + 1) for _ in range(features + 1)]
    for i in range(features):
        for j in range(i, features):
            a[i][j] = F((i + 2) * (-1 if index % 2 else 1), i + 1) if i == j else F(index - j, 3)
        a[i][-1] = F(index - i, 3)
    a[-1][-1] = F(1)
    first = a[:features]
    shift = index % features
    return matrix(first[shift:] + first[:shift] + [a[-1]])


def require_refusal(operation):
    try:
        operation()
    except ValueError:
        return
    raise AssertionError("invalid contract was not refused")


def run():
    counts = {"unique_objectives": 0, "partition_configurations": 0,
              "moment_order_checks": 0, "endpoint_order_checks": 0,
              "local_prediction_checks": 0, "stationarity_systems": 0}
    largest_exact_error = F(0)
    for seed, features, mode in itertools.product(range(4), (1, 2, 3), (0, 1)):
        rng = random.Random(1000 * seed + 10 * features + mode)
        d, q = features + 1, 2
        rows = matrix([[F(rng.randrange(-8, 9), 4) for _ in range(features)] + [F(1)]
                       for _ in range(11)])
        targets = matrix([[3 * x[0] + x[0] ** 2 / 3 - x[-2] / 2,
                           -x[0] + x[-2] ** 2 / 5 + F(i % 3, 7)]
                          for i, x in enumerate(rows)])
        prior = matrix([[F(rng.randrange(-4, 5), 3) for _ in range(q)] for _ in range(d)])
        if mode == 0:
            precision = matrix([[F(i + 1) if i == j and i < features else F(0)
                                 for j in range(d)] for i in range(d)])
        else:
            factor = matrix([[F(1) if i == j else F(1, 2) if i == j + 1 else F(0)
                              for j in range(d)] for i in range(d)])
            precision = multiply(transpose(factor), factor)
        contract = Contract(f"parent-{seed}-{features}-{mode}", "canonical-v1",
                            "utility-units-v1", ("a", "b"), features)
        ids = tuple(f"{seed}-{features}-{mode}-{i}" for i in range(len(rows)))
        central = AffineShard.from_rows(contract, ids, rows, targets, identity(d)).canonical()
        reference = oracle(rows, targets, precision, prior)
        assert global_solve(central, precision, prior) == reference
        stationarity(rows, targets, precision, prior, reference)
        counts["stationarity_systems"] += 1
        counts["unique_objectives"] += 1
        for shard_count in (1, 2, 3, 4):
            counts["partition_configurations"] += 1
            shards = []
            for index in range(shard_count):
                selected = list(range(index, len(rows), shard_count))
                local_map = affine_map(features, index + seed + 1)
                local_rows = multiply(tuple(rows[i] for i in selected), transpose(local_map))
                shard = AffineShard.from_rows(contract, tuple(ids[i] for i in selected),
                                              local_rows, tuple(targets[i] for i in selected), local_map)
                shards.append(shard)
            for order in itertools.permutations(range(shard_count)):
                merged = shards[order[0]].canonical()
                for index in order[1:]:
                    merged = merged.merge(shards[index].canonical())
                assert merged == central
                assert global_solve(merged, precision, prior) == reference
                counts["moment_order_checks"] += 1
            for share_mode in ("equal", "rows"):
                endpoints = [local_solve(s, precision, prior,
                                        F(1, shard_count) if share_mode == "equal"
                                        else F(len(s.sample_ids), len(rows))) for s in shards]
                for endpoint in endpoints:
                    local_map = endpoint.shard.local_from_canonical
                    canonical_weights = multiply(transpose(local_map), endpoint.weights)
                    probes = matrix([[F(j - i, 5) for j in range(features)] + [1]
                                     for i in range(3)])
                    assert multiply(multiply(probes, transpose(local_map)), endpoint.weights) == multiply(probes, canonical_weights)
                    counts["local_prediction_checks"] += len(probes)
                for order in itertools.permutations(range(shard_count)):
                    combined = merge_endpoints([endpoints[i] for i in order])
                    error = infinity_norm(add(combined, scale(reference, -1)))
                    largest_exact_error = max(error, largest_exact_error)
                    assert error == 0
                    counts["endpoint_order_checks"] += 1

    # Explicit counterexamples retain the same loss, prior and observations.
    contract = Contract("fixed-parent", "z=x,1", "same-units", ("score",), 1)
    x, y = matrix([[0, 1], [1, 1]]), matrix([[1], [3]])
    p, w0 = matrix([[1, 0], [0, 0]]), matrix([[1], [2]])
    central = AffineShard.from_rows(contract, ("s0", "s1"), x, y, identity(2)).canonical()
    w = global_solve(central, p, w0)
    l = matrix([[2, 3], [0, 1]])
    local = AffineShard.from_rows(contract, ("s0", "s1"), multiply(x, transpose(l)), y, l)
    endpoint = local_solve(local, p, w0, 1)
    assert multiply(transpose(l), endpoint.weights) == w
    wrong_h = add(local.gram, p)
    wrong_b = add(local.rhs, multiply(p, multiply(transpose(inverse(l)), w0)))
    wrong_regularizer = multiply(transpose(l), solve_spd(wrong_h, wrong_b))
    a = AffineShard.from_rows(contract, ("s0",), x[:1], y[:1], identity(2))
    b = AffineShard.from_rows(contract, ("s1",), x[1:], y[1:], identity(2))
    endpoints = [local_solve(s, p, w0, F(1, 2)) for s in (a, b)]
    naive_average = scale(add(endpoints[0].weights, endpoints[1].weights), F(1, 2))
    repeated_prior = global_solve(central, scale(p, 2), w0)
    assert w == matrix([[F(4, 3)], [F(4, 3)]])
    assert wrong_regularizer != w and naive_average != w and repeated_prior != w

    refusals = [lambda: a.canonical().merge(a.canonical()),
                lambda: a.canonical().merge(replace(b.canonical(), contract=replace(contract, parent="stale"))),
                lambda: a.canonical().merge(replace(b.canonical(), contract=replace(contract, target_units="other"))),
                lambda: a.canonical().merge(replace(b.canonical(), contract=replace(contract, canonical_features="other"))),
                lambda: a.canonical().merge(replace(b.canonical(), contract=replace(contract, action_ids=("other",)))),
                lambda: merge_endpoints([local_solve(a, p, w0, 1), local_solve(b, p, w0, 1)]),
                lambda: merge_endpoints([endpoints[0], local_solve(b, scale(p, 2), w0, F(1, 2))]),
                lambda: merge_endpoints([endpoints[0], local_solve(b, p, scale(w0, 2), F(1, 2))]),
                lambda: matrix([[0.5]]), lambda: matrix([[True]]),
                lambda: AffineShard.from_rows(contract, ("s0",), x[:1], y[:1], [[0, 0], [0, 1]]),
                lambda: AffineShard.from_rows(contract, ("s0",), x[:1], y[:1], [[1, 0], [1, 1]]),
                lambda: global_solve(central, matrix([[-1, 0], [0, 0]]), w0)]
    for refusal in refusals:
        require_refusal(refusal)

    # Same nonlinear local feature moments cannot recover signed canonical moments.
    plus, minus = matrix([[1, 1]]), matrix([[-1, 1]])
    yt, p2, w02 = matrix([[1]]), identity(2), matrix([[0], [0]])
    nonlinear_plus, nonlinear_minus = matrix([[plus[0][0] ** 2, 1]]), matrix([[minus[0][0] ** 2, 1]])
    assert nonlinear_plus == nonlinear_minus
    canonical_plus = oracle(plus, yt, p2, w02)
    canonical_minus = oracle(minus, yt, p2, w02)
    assert canonical_plus != canonical_minus

    perturbations = []
    for epsilon in (F(1, 100), F(1, 10), F(1, 2), F(1)):
        local_rows = multiply(x, transpose(l))
        disturbed = matrix([[local_rows[0][0] + epsilon, 1], [local_rows[1][0] - epsilon, 1]])
        candidate = AffineShard.from_rows(contract, ("s0", "s1"), disturbed, y, l).canonical()
        estimate = global_solve(candidate, p, w0)
        dg = add(candidate.gram, scale(central.gram, -1))
        dt = add(candidate.rhs, scale(central.rhs, -1))
        dh = add(candidate.gram, p)
        actual = add(estimate, scale(w, -1))
        # Exact perturbation identity, followed by an induced-norm inequality.
        assert multiply(dh, actual) == add(dt, scale(multiply(dg, w), -1))
        bound = perturbation_budget(dh, dg, dt, w)
        assert infinity_norm(actual) <= bound
        perturbations.append({"epsilon": epsilon, "actual_weight_error_inf": infinity_norm(actual),
                              "guaranteed_upper_bound": bound})

    return encode({"schema": "hepta.affine-moment-transport.qualification.v1",
                   "kind": "synthetic_exact_algebra", "counts": counts,
                   "max_exact_endpoint_weight_error": largest_exact_error,
                   "contract_refusals": len(refusals),
                   "counterexamples": {"central_weights": w,
                                       "uncovariant_regularizer": wrong_regularizer,
                                       "naive_local_weight_average": naive_average,
                                       "prior_counted_twice": repeated_prior,
                                       "nonlinear_same_local_moments": nonlinear_plus,
                                       "nonlinear_canonical_plus": canonical_plus,
                                       "nonlinear_canonical_minus": canonical_minus},
                   "approximate_alignment": perturbations,
                   "real_model_experiments": 0, "network_experiments": 0,
                   "training_speedup_measured": False, "production_adoption": False})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    started_wall, started_cpu = time.perf_counter_ns(), time.process_time_ns()
    result = run()
    result["execution"] = {"python": sys.version, "platform": platform.platform(),
                           "cpu_ns": time.process_time_ns() - started_cpu,
                           "wall_ns": time.perf_counter_ns() - started_wall}
    result["source_sha256"] = {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
                                for path in (Path(__file__), Path(__file__).with_name("affine_transport.py"))}
    with open(args.output, "x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, sort_keys=True, ensure_ascii=False)
        stream.write("\n")
    print(json.dumps({"status": "passed", "counts": result["counts"],
                      "output": args.output, "cpu_ns": result["execution"]["cpu_ns"]}))


if __name__ == "__main__":
    main()
