#!/usr/bin/env python3
"""Exact synthetic linear-circuit checks; not a model-training experiment."""
import argparse
import datetime
from fractions import Fraction as F
import gzip
import hashlib
import json
from pathlib import Path
import platform
import random
import sys
import time


def solve(matrix, rhs):
    """Independent exact row elimination, without fixed-point iterations."""
    n = len(rhs)
    rows = [[F(v) for v in matrix[i]] + [F(rhs[i])] for i in range(n)]
    for col in range(n):
        pivot = next(i for i in range(col, n) if rows[i][col])
        rows[col], rows[pivot] = rows[pivot], rows[col]
        divisor = rows[col][col]
        rows[col] = [v / divisor for v in rows[col]]
        for i in range(n):
            if i != col:
                multiple = rows[i][col]
                rows[i] = [a - multiple * b for a, b in zip(rows[i], rows[col])]
    result = [row[-1] for row in rows]
    assert all(sum(matrix[i][j] * result[j] for j in range(n)) == rhs[i] for i in range(n))
    return result


def mv(matrix, vector):
    return [sum(a * b for a, b in zip(row, vector)) for row in matrix]


def matmul(left, right):
    return [[sum(left[i][k] * right[k][j] for k in range(len(right)))
             for j in range(len(right[0]))] for i in range(len(left))]


def norm(vector, weights):
    return max(abs(v) / w for v, w in zip(vector, weights))


def distance(left, right, weights):
    return norm([a - b for a, b in zip(left, right)], weights)


def apply(matrix, bias, vector):
    return [a + b for a, b in zip(mv(matrix, vector), bias)]


def fixed_point(matrix, bias):
    n = len(bias)
    return solve([[F(i == j) - matrix[i][j] for j in range(n)] for i in range(n)], bias)


def exact_json(value):
    if isinstance(value, F):
        return f"{value.numerator}/{value.denominator}"
    if isinstance(value, dict):
        return {str(key): exact_json(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [exact_json(item) for item in value]
    return value


def scenario(seed):
    rng = random.Random(seed)
    n = 1 + seed % 4
    delay = (seed // 4) % 4
    weights = [F(rng.randint(1, 4)) for _ in range(n)]
    proposed_q = F(0) if seed % 7 == 0 else F(3, 5)
    matrix = []
    for i in range(n):
        raw = [rng.randint(-3, 3) for _ in range(n)]
        if not any(raw):
            raw[i] = 1
        total = sum(abs(v) for v in raw)
        matrix.append([proposed_q * weights[i] * v / (total * weights[j]) for j, v in enumerate(raw)])
    q = max(sum(abs(matrix[i][j]) * weights[j] for j in range(n)) / weights[i] for i in range(n))
    assert q == proposed_q and 0 <= q < 1
    bias = [F(rng.randint(-5, 5), 7) for _ in range(n)]
    target = fixed_point(matrix, bias)
    assert apply(matrix, bias, target) == target
    eta = F(1, 200) if seed % 2 == 0 else F(0)
    floor = eta / (1 - q)
    history = {t: [F(rng.randint(-6, 6), 3) for _ in range(n)] for t in range(-delay, 1)}
    initial = {t: history[t][:] for t in history}
    e0 = max(distance(state, target, weights) for state in history.values())
    initial_excess = max(F(0), e0 - floor)
    fairness = n
    epoch = fairness + delay
    transitions = 5 * epoch
    order = list(range(n))
    rng.shuffle(order)
    trace = []
    epoch_checks = []
    for t in range(transitions):
        updated = {order[t % n]}
        updated.update(i for i in range(n) if rng.randrange(4) == 0)
        next_state = history[t][:]
        updates = []
        for i in sorted(updated):
            times = [t - rng.randrange(delay + 1) for _ in range(n)]
            assert all(t - delay <= stamp <= t for stamp in times)
            noise = eta * weights[i] * F(rng.randint(-2, 2), 2)
            assert abs(noise) <= eta * weights[i]
            next_state[i] = bias[i] + sum(matrix[i][j] * history[times[j]][j] for j in range(n)) + noise
            updates.append({"component": i, "input_times": times, "noise": noise})
        history[t + 1] = next_state
        error = distance(next_state, target, weights)
        bound = floor + q ** ((t + 1) // epoch) * initial_excess
        assert error <= bound, (seed, t, error, bound)
        trace.append({"time": t + 1, "updates": updates, "state": next_state, "error": error, "bound": bound})
        if (t + 1) % epoch == 0:
            window_error = max(distance(history[s], target, weights) for s in range(t + 1 - delay, t + 2))
            assert window_error <= bound
            epoch_checks.append({"time": t + 1, "window_error": window_error, "bound": bound})
    for begin in range(transitions - fairness + 1):
        covered = {entry["component"] for item in trace[begin:begin + fairness] for entry in item["updates"]}
        assert covered == set(range(n))

    final = history[transitions]
    residual = distance(apply(matrix, bias, final), final, weights)
    true_error = distance(final, target, weights)
    assert true_error <= residual / (1 - q)
    old_inputs = [[transitions - rng.randrange(delay + 1) for _ in range(n)] for _ in range(n)]
    old_value = [bias[i] + sum(matrix[i][j] * history[old_inputs[i][j]][j] for j in range(n)) for i in range(n)]
    old_residual = distance(old_value, final, weights)
    stale_delta = max(abs(history[old_inputs[i][j]][j] - final[j]) / weights[j] for i in range(n) for j in range(n))
    stale_bound = (old_residual + q * stale_delta) / (1 - q)
    assert true_error <= stale_bound

    dropped = [[rng.randrange(3) == 0 for _ in range(n)] for _ in range(n)]
    dropped[seed % n][(seed // n) % n] = True
    pruned = [[F(0) if dropped[i][j] else matrix[i][j] for j in range(n)] for i in range(n)]
    pruned_target = fixed_point(pruned, bias)
    q_pruned = max(sum(abs(pruned[i][j]) * weights[j] for j in range(n)) / weights[i] for i in range(n))
    assert q_pruned <= q
    pointwise_delta = distance(apply(pruned, bias, target), apply(matrix, bias, target), weights)
    triangle_delta = max(sum(abs(matrix[i][j]) * abs(target[j]) for j in range(n) if dropped[i][j]) / weights[i] for i in range(n))
    pruning_error = distance(target, pruned_target, weights)
    assert pointwise_delta <= triangle_delta
    assert pruning_error <= pointwise_delta / (1 - q)
    return {
        "seed": seed, "dimension": n, "matrix": matrix, "bias": bias,
        "weights": weights, "q": q, "eta": eta, "D": delay, "B": fairness,
        "H": epoch, "initial_history": initial, "initial_error": e0,
        "noise_floor": floor, "target": target, "cyclic_order": order,
        "trace": trace, "epoch_checks": epoch_checks,
        "residual_check": {"fresh": residual, "old": old_residual, "old_input_times": old_inputs,
                           "stale_delta": stale_delta, "true_error": true_error, "stale_bound": stale_bound},
        "pruning_check": {"dropped": dropped, "matrix": pruned, "target": pruned_target,
                          "q": q_pruned, "pointwise_delta": pointwise_delta,
                          "pointwise_triangle_delta": triangle_delta, "true_error": pruning_error,
                          "bound": pointwise_delta / (1 - q)},
    }


def counterexamples():
    a = [[F(0), F(2)], [F(0), F(0)]]
    b = [[F(0), F(0)], [F(2), F(0)]]
    zero = [[F(0), F(0)], [F(0), F(0)]]
    assert matmul(a, a) == matmul(b, b) == zero
    value = [F(0), F(1)]
    alternating = [value]
    for k in range(8):
        value = mv(a if k % 2 == 0 else b, value)
        alternating.append(value)
    assert value == [F(0), F(256)]
    current, old = F(1), F(2)
    old_residual = abs(old / 2 - current)
    fresh_residual = abs(current / 2 - current)
    fixed = solve([[F(1, 2)]], [F(0)])[0]
    assert old_residual == 0 and abs(current - fixed) == 1
    corrected_bound = (old_residual + F(1, 2) * abs(old - current)) / (1 - F(1, 2))
    assert corrected_bound == abs(current - fixed)
    high_cycle = solve([[F(1) - F(1, 4)]], [F(1)])[0]
    low_cycle = high_cycle / 2
    assert low_cycle / 2 + 1 == high_cycle and high_cycle != low_cycle
    unfair = [F(1), F(1)]
    for _ in range(8):
        unfair[0] /= 2
    assert max(unfair) == 1
    return {
        "stable_graph_switching": {"A": a, "B": b, "A_squared": matmul(a, a), "B_squared": matmul(b, b), "trace": alternating},
        "false_stale_stop": {"current": current, "old": old, "old_residual": old_residual,
                             "fresh_residual": fresh_residual, "fixed_point": fixed, "corrected_bound": corrected_bound},
        "moving_fixed_points": {"common_contraction": F(1, 2), "F0_bias": F(0), "F1_bias": F(1),
                                "two_cycle_high": high_cycle, "two_cycle_low": low_cycle},
        "missing_fairness": {"matrix": [[F(1, 2), F(0)], [F(0), F(1, 2)]],
                             "initial": [F(1), F(1)], "after_8_updates_of_only_component_0": unfair},
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    start = time.perf_counter()
    stamp = datetime.datetime.now(datetime.timezone.utc).isoformat()
    source = Path(__file__).read_bytes()
    cases = [scenario(seed) for seed in range(32)]
    examples = counterexamples()
    data = exact_json({"schema_version": 1, "cases": cases, "counterexamples": examples})
    canonical = json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    compressed = gzip.compress(canonical, mtime=0)
    (args.out / "source.py").write_bytes(source)
    (args.out / "exact_trials.json.gz").write_bytes(compressed)
    result = {
        "status": "passed", "started_at_utc": stamp,
        "elapsed_seconds": time.perf_counter() - start,
        "python": sys.version, "platform": platform.platform(),
        "scenarios": len(cases), "state_bound_checks": sum(len(case["trace"]) for case in cases),
        "history_epoch_bound_checks": sum(len(case["epoch_checks"]) for case in cases),
        "fresh_residual_checks": len(cases), "stale_residual_checks": len(cases),
        "pruning_checks": len(cases), "counterexample_families": len(examples),
        "source_sha256": hashlib.sha256(source).hexdigest(),
        "canonical_bytes": len(canonical), "canonical_sha256": hashlib.sha256(canonical).hexdigest(),
        "archive_bytes": len(compressed), "archive_sha256": hashlib.sha256(compressed).hexdigest(),
        "bp_steps": 0, "external_model_calls": 0, "production_adoptions": 0,
        "scope": "Exact rational synthetic linear-circuit verification; not model training or deployment.",
    }
    (args.out / "RESULT.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
