#!/usr/bin/env python3
"""Exact finite checks of conditional switched-cell bounds; no Hepta execution."""

import argparse
from collections import Counter
from fractions import Fraction as F
import hashlib
from itertools import product
import json
from pathlib import Path
import platform
import time


COUNTS = Counter()


def check(condition, name):
    COUNTS[name] += 1
    if not condition:
        raise ArithmeticError(name)


def norm(values, weights):
    return max(abs(x) / w for x, w in zip(values, weights))


def gain(matrix, weights, q):
    return all(a >= 0 for row in matrix for a in row) and all(
        sum(a * w for a, w in zip(row, weights)) <= q * weights[i]
        for i, row in enumerate(matrix)
    )


def fair(period, window):
    return all(
        set().union(*(set(period[(start + k) % len(period)]) for k in range(window)))
        == {0, 1}
        for start in range(len(period))
    )


def expanded(initial, epsilons, q):
    """Closed form, evaluated directly rather than using the bound recurrence."""
    n = len(epsilons)
    if n == 0:
        return initial
    values = [q**n * initial + sum(q ** (n - 1 - s) * e for s, e in enumerate(epsilons))]
    for r, epsilon in enumerate(epsilons):
        tail = sum(q ** (n - 1 - s) * epsilons[s] for s in range(r + 1, n))
        values.append(q ** (n - 1 - r) * epsilon / (1 - q) + tail)
    return max(values)


def trajectory(q, delay, period, window, epsilons, initial, oldest):
    weights = (F(2), F(1))
    matrices = (
        ((q, F(0)), (F(0), q)),
        ((F(0), 2 * q), (q / 2, F(0))),
        ((q / 2, q), (q / 4, q / 2)),
    )
    check(fair(period, window), "premise_fairness")
    for matrix in matrices:
        check(gain(matrix, weights, q), "premise_common_gain")
    length = delay + window
    h, g = {}, {}
    for stamp in range(-delay, 1):
        g[stamp] = (F(stamp + 1, 11), F(2 - stamp, 13))
        differences = (
            (F(0), F(0))
            if initial == "zero"
            else tuple(w * F((-1 if (stamp + i) % 2 else 1) * (i + 1), 2)
                       for i, w in enumerate(weights))
        )
        h[stamp] = tuple(x + d for x, d in zip(g[stamp], differences))
    per_state = {k: norm(tuple(a - b for a, b in zip(h[k], g[k])), weights) for k in h}
    updates = 0
    switched = Counter()
    for k in range(length * len(epsilons)):
        # History-dependent selection is shared by both comparison trajectories.
        selected = (k + int(h[k][0] > 0)) % len(matrices)
        switched[selected] += 1
        matrix = matrices[selected]
        next_h, next_g = list(h[k]), list(g[k])
        for i in period[k % len(period)]:
            stamps = [k - (delay if oldest else (k + i + j) % (delay + 1)) for j in range(2)]
            check(all(k - delay <= s <= k for s in stamps), "read_age")
            signs = [F(-1 if (k + i + j) % 3 == 0 else 1) for j in range(2)]
            drive = F((k + i) % 5 - 2, 11)
            raw_h = drive + sum(matrix[i][j] * signs[j] * h[stamps[j]][j] for j in range(2))
            raw_g = drive + sum(matrix[i][j] * signs[j] * g[stamps[j]][j] for j in range(2))
            residual = epsilons[k // length] * weights[i] * F((k + i) % 3, 2)
            if (k + i) % 2:
                residual = -residual
            next_h[i], next_g[i] = raw_h + residual / 2, raw_g - residual / 2
            actual_residual = (next_h[i] - raw_h) - (next_g[i] - raw_g)
            check(abs(actual_residual) <= epsilons[k // length] * weights[i], "residual")
            check(
                abs(next_h[i] - next_g[i])
                <= sum(matrix[i][j] * abs(h[stamps[j]][j] - g[stamps[j]][j]) for j in range(2))
                + abs(actual_residual),
                "update_inequality",
            )
            updates += 1
        h[k + 1], g[k + 1] = tuple(next_h), tuple(next_g)
        per_state[k + 1] = norm(tuple(a - b for a, b in zip(next_h, next_g)), weights)
    windows = [
        max(per_state[s] for s in range(m * length - delay, m * length + 1))
        for m in range(len(epsilons) + 1)
    ]
    bound = windows[0]
    for m, epsilon in enumerate(epsilons):
        radius = epsilon / (1 - q)
        check(windows[m + 1] <= max(q * windows[m] + epsilon, radius), "actual_block_bound")
        bound = max(q * bound + epsilon, radius)
        check(windows[m + 1] <= bound, "recursive_bound")
        check(bound == expanded(windows[0], epsilons[:m + 1], q), "closed_form")
        k = m * length
        invariant = max(windows[m], radius)
        for stamp in range(k, k + length + 1):
            check(per_state[stamp] <= invariant, "within_block_invariance")
    return {
        "q": q, "D": delay, "M": window, "L": length, "period": period,
        "initial": initial, "reads": "oldest" if oldest else "mixed",
        "epsilon_by_block": epsilons, "window_errors": windows, "final_bound": bound,
        "selected_kernel_counts": dict(switched), "updates": updates,
    }


def matvec(matrix, value):
    return tuple(sum(a * b for a, b in zip(row, value)) for row in matrix)


def clip(value):
    return tuple(min(F(1), max(F(0), x)) for x in value)


def switching_example():
    first = ((F(1, 2), F(2)), (F(0), F(1, 2)))
    second = ((F(1, 2), F(0)), (F(2), F(1, 2)))
    weights = ((F(8), F(1)), (F(1), F(8)))
    q = F(3, 4)
    for matrix, weight in zip((first, second), weights):
        check(gain(matrix, weight, q), "separate_gain")
    a, b = (F(1, 2), F(1)), (F(1), F(1, 2))
    check(clip(matvec(first, a)) == b, "exact_two_cycle")
    check(clip(matvec(second, b)) == a, "exact_two_cycle")
    check(clip(matvec(first, (F(0), F(0)))) == (F(0), F(0)), "zero_fixed")
    check(clip(matvec(second, (F(0), F(0)))) == (F(0), F(0)), "zero_fixed")
    kappas = tuple(max(old / new for old, new in zip(weights[i], weights[1 - i])) for i in range(2))
    check(kappas == (F(8), F(8)), "metric_transfer")
    check(F(8) * q**8 == F(6561, 8192) < 1, "dwell_factor")
    x, y = a, (F(0), F(0))
    dwell_samples = []
    for segment in range(8):
        index = segment % 2
        matrix, weight = (first, second)[index], weights[index]
        start = norm(tuple(a - b for a, b in zip(x, y)), weight)
        for step in range(8):
            x, y = clip(matvec(matrix, x)), clip(matvec(matrix, y))
            check(norm(tuple(a - b for a, b in zip(x, y)), weight) <= q ** (step + 1) * start,
                  "dwell_inside")
        switched_error = norm(tuple(a - b for a, b in zip(x, y)), weights[1 - index])
        check(switched_error <= kappas[index] * q**8 * start, "dwell_transfer_bound")
        dwell_samples.append({"segment": segment, "old_metric_start": start,
                              "new_metric_end": switched_error, "state": x})
    naive = (F(0), F(0))
    for index in (0, 0, 1):
        values = list(naive)
        values[index] = values[index] / 2 + 1
        naive = tuple(values)
    check(naive == (F(3, 2), F(1)), "naive_additive_counterexample")
    check(max(naive) > 1 and max(naive) <= 2, "naive_rejection_and_valid_floor")
    old_scalar = {0: F(1), 1: F(0)}
    check(old_scalar[1] == 0 and max(old_scalar.values()) == 1,
          "window_enlargement_counterexample")
    # Both versions now keep the same D_bar=2 history window. Eight blocks
    # require 24 steps; changing metric must not expose unbounded old history.
    history = {k: a for k in range(-2, 1)}
    delayed_samples = []
    k = 0
    for segment in range(4):
        index = segment % 2
        matrix, weight = (first, second)[index], weights[index]
        start = max(norm(history[s], weight) for s in range(k - 2, k + 1))
        for step in range(24):
            history[k + 1] = clip(matvec(matrix, history[k - 2]))
            k += 1
            window_error = max(norm(history[s], weight) for s in range(k - 2, k + 1))
            check(window_error <= q ** ((step + 1) // 3) * start,
                  "shared_window_dwell_inside")
        converted = max(norm(history[s], weights[1 - index]) for s in range(k - 2, k + 1))
        check(converted <= kappas[index] * q**8 * start, "shared_window_metric_transfer")
        delayed_samples.append({"segment": segment, "old_metric_start": start,
                                "new_metric_end": converted, "global_step": k})
    return {"matrices": (first, second), "weights": weights, "q_each": q,
            "exact_two_cycle": (a, b, a), "zero_fixed": (F(0), F(0)),
            "kappas": kappas, "dwell_steps": 8, "dwell_factor": F(6561, 8192),
            "dwell_samples": dwell_samples, "naive_epoch_actual": naive,
            "naive_incorrect_bound": F(1), "valid_variable_bound": F(2),
            "window_enlargement": {"old_D": 0, "new_D": 1, "history": old_scalar,
                                   "old_end_window": F(0), "new_end_window": F(1)},
            "shared_window_dwell": {"D_bar": 2, "M": 1, "blocks_per_version": 8,
                                    "steps_per_version": 24, "samples": delayed_samples}}


def encode(value):
    if isinstance(value, F):
        return str(value)
    if isinstance(value, dict):
        return {str(key): encode(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [encode(item) for item in value]
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started, cpu = time.perf_counter(), time.process_time()
    profiles = (
        (F(0),) * 8,
        (F(1, 8),) * 8,
        (F(0), F(1, 8), F(1, 16), F(1, 4), F(0), F(1, 32), F(0), F(0)),
        (F(1, 4), F(0), F(0), F(0), F(1, 16), F(0), F(0), F(0)),
    )
    schedules = ((((0,), (1,)), 2), (((0,), (0,), (1,)), 3), (((0, 1),), 1))
    cases = updates = 0
    samples = []
    for q, delay, schedule, epsilons, initial, oldest in product(
        (F(0), F(1, 2), F(9, 10)), (0, 1, 3), schedules, profiles,
        ("zero", "alternating"), (False, True),
    ):
        period, window = schedule
        result = trajectory(q, delay, period, window, epsilons, initial, oldest)
        cases += 1
        updates += result["updates"]
        if q == F(1, 2) and delay == 3 and window == 3 and initial == "zero" and oldest:
            samples.append(result)
    example = switching_example()
    result = {
        "schema": "hepta.cell.switched-conditional-qualification.v1",
        "status": "PASS_FINITE_EXACT_RATIONAL_QUALIFICATION",
        "trajectory_cases": cases, "updated_components": updates,
        "checks": sum(COUNTS.values()), "checks_by_kind": dict(sorted(COUNTS.items())),
        "representative_trajectories": samples, "switching_counterexample_and_dwell": example,
        "arithmetic": "fractions.Fraction; every dynamical comparison exact",
        "grid": {"q": (F(0), F(1, 2), F(9, 10)), "D": (0, 1, 3),
                 "schedules": schedules, "residual_profiles": profiles,
                 "initial_profiles": ("zero", "alternating"), "read_profiles": ("mixed", "oldest"),
                 "blocks_per_case": 8, "weights": (F(2), F(1)), "kernel_choices": 3},
        "native_calls": 0, "training_steps": 0, "scientific_task_runs": 0,
        "scope": "Finite consistency checks plus explicit counterexample; not a general proof or production qualification",
        "not_established": ["Hepta production common gains, fairness or delays", "HIA numeric/owner execution",
                            "task benefit", "online learning or RSI"],
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "python": platform.python_version(), "wall_seconds": time.perf_counter() - started,
        "cpu_seconds": time.process_time() - cpu,
    }
    args.output.write_text(json.dumps(encode(result), ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({key: result[key] for key in ("status", "trajectory_cases", "updated_components", "checks",
                                                  "source_sha256", "wall_seconds", "cpu_seconds")}))


if __name__ == "__main__":
    main()
