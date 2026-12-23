#!/usr/bin/env python3
"""Finite exact-rational checks of the accompanying conditional bounds.

Standard library only. This does not execute Hepta, train a model, establish
Hepta's gain/fairness assumptions, or replace the mathematical proof. Fractions
are used for every dynamical value and inequality; timings are metadata only.
"""

import argparse
from collections import Counter
from fractions import Fraction as F
import hashlib
from itertools import product
import json
from pathlib import Path
import platform
import sys
import time


CHECKS = Counter()


def check(condition, kind, detail):
    CHECKS[kind] += 1
    if not condition:
        raise ArithmeticError(f"{kind}: {detail}")


def weighted_max(values, weights):
    return max(abs(value) / weight for value, weight in zip(values, weights))


def fair(period, count, window):
    wanted = set(range(count))
    return all(
        set().union(*(set(period[(start + offset) % len(period)])
                      for offset in range(window))) == wanted
        for start in range(len(period))
    )


def gain_ok(matrix, weights, q):
    return (
        0 <= q < 1 and all(weight > 0 for weight in weights)
        and all(value >= 0 for row in matrix for value in row)
        and all(sum(a * w for a, w in zip(row, weights)) <= q * weights[i]
                for i, row in enumerate(matrix))
    )


def error_floor(matrix, residual):
    """Solve (I-A)p=epsilon with exact elimination, then verify the result."""
    count = len(matrix)
    augmented = [
        [F(int(i == j)) - matrix[i][j] for j in range(count)] + [residual[i]]
        for i in range(count)
    ]
    for column in range(count):
        pivot = next(row for row in range(column, count) if augmented[row][column])
        augmented[column], augmented[pivot] = augmented[pivot], augmented[column]
        scale = augmented[column][column]
        augmented[column] = [value / scale for value in augmented[column]]
        for row in range(count):
            if row != column:
                factor = augmented[row][column]
                augmented[row] = [a - factor * b
                                  for a, b in zip(augmented[row], augmented[column])]
    floor = tuple(row[-1] for row in augmented)
    check(all(value >= 0 for value in floor), "vector_floor", "nonnegative inverse action")
    for i, row in enumerate(matrix):
        check(sum(a * p for a, p in zip(row, floor)) + residual[i] == floor[i],
              "vector_floor", f"exact equation at cell {i}")
    return floor


def qualify_case(name, matrix, coefficients, weights, q, delay, window, period,
                 mode, initial, steps, *, oldest=False, forcing=True,
                 residual_override=None):
    count = len(weights)
    check(gain_ok(matrix, weights, q), "premise", name + " weighted gain")
    check(all(abs(coefficients[i][j]) <= matrix[i][j]
              for i in range(count) for j in range(count)), "premise", name + " signed gains")
    check(delay >= 0 and window >= 1 and fair(period, count, window),
          "premise", name + " bounded delay and sliding fairness")
    if residual_override is not None:
        residual = residual_override
    elif mode == "none":
        residual = (F(0),) * count
    elif mode == "bounded_pair":
        residual = tuple(weight / 64 for weight in weights)
    elif mode == "quantized_one_side":
        residual = (F(1, 32),) * count  # quantum 1/16, exact round-to-even
    else:
        raise ValueError(f"unknown residual mode: {mode}")
    epsilon = weighted_max(residual, weights)
    radius = epsilon / (1 - q)
    floor = error_floor(matrix, residual)
    h, g = {}, {}
    for stamp in range(-delay, 1):
        g[stamp] = tuple(F((i + 1) * (stamp + 2), 11) if forcing else F(0)
                         for i in range(count))
        errors = []
        for i, weight in enumerate(weights):
            if initial == "zero":
                error = F(0)
            elif initial == "constant":
                error = weight
            elif initial == "below_floor":
                error = weight * radius / 4
            elif initial == "alternating":
                sign = 1 if (stamp + i) % 2 == 0 else -1
                error = sign * weight * F(1 + (stamp + i) % 3, 2)
            else:
                raise ValueError(f"unknown initial history: {initial}")
            errors.append(error)
        h[stamp] = tuple(value + error for value, error in zip(g[stamp], errors))
    updates = 0
    for k in range(steps):
        next_h, next_g = list(h[k]), list(g[k])
        for i in period[k % len(period)]:
            read_times = [k - (delay if oldest else (k + 2 * i + j) % (delay + 1))
                          for j in range(count)]
            check(all(k - delay <= stamp <= k for stamp in read_times),
                  "read_age", f"{name} at {k}/{i}")
            drive = F((k + i) % 5 - 2, 7) if forcing else F(0)
            raw_h = drive + sum(coefficients[i][j] * h[read_times[j]][j]
                                for j in range(count))
            raw_g = drive + sum(coefficients[i][j] * g[read_times[j]][j]
                                for j in range(count))
            if mode == "none":
                next_h[i], next_g[i] = raw_h, raw_g
            elif mode == "bounded_pair":
                sign = 1 if (k + i) % 2 == 0 else -1
                next_h[i] = raw_h + sign * residual[i] / 2
                next_g[i] = raw_g - sign * residual[i] / 2
            elif mode == "bounded_positive":
                next_h[i], next_g[i] = raw_h + residual[i], raw_g
            elif mode == "quantized_one_side":
                next_h[i], next_g[i] = F(round(raw_h * 16), 16), raw_g
            else:
                raise ValueError(mode)
            difference = (next_h[i] - raw_h) - (next_g[i] - raw_g)
            check(abs(difference) <= residual[i], "residual", f"{name} at {k}/{i}")
            updates += 1
        h[k + 1], g[k + 1] = tuple(next_h), tuple(next_g)
    errors = {k: tuple(abs(a - b) for a, b in zip(h[k], g[k])) for k in h}
    state = {k: weighted_max(value, weights) for k, value in errors.items()}
    recent = {k: max(state[s] for s in range(k - delay, k + 1))
              for k in range(steps + 1)}
    initial_bound = recent[0]
    initial_excess = max(initial_bound - radius, F(0))
    component_excess = max(max(value - floor[i], F(0)) / weights[i]
                           for k in range(-delay, 1)
                           for i, value in enumerate(errors[k]))
    epoch = delay + window
    samples = []
    for k in range(steps + 1):
        exponent = (k + delay) // epoch
        state_bound = radius + q ** exponent * initial_excess
        window_bound = radius + q ** (k // epoch) * initial_excess
        component_bound = tuple(floor[i] + weights[i] * q ** exponent * component_excess
                                for i in range(count))
        check(state[k] <= state_bound, "state_bound", f"{name} at {k}")
        check(recent[k] <= window_bound, "window_bound", f"{name} at {k}")
        for i, value in enumerate(errors[k]):
            check(value <= component_bound[i], "component_bound", f"{name} at {k}/{i}")
        if k + epoch <= steps:
            check(max(recent[k + epoch] - radius, F(0)) <= q * max(recent[k] - radius, F(0)),
                  "excess_epoch", f"{name} starting {k}")
            if mode == "none":
                check(recent[k + epoch] <= q * recent[k], "exact_epoch", f"{name} at {k}")
        if k in {0, window, epoch, steps}:
            samples.append({"k": k, "E": state[k], "E_bound": state_bound,
                            "V": recent[k], "V_bound": window_bound,
                            "component_error": errors[k], "component_bound": component_bound})
    report = {
        "name": name, "A": matrix, "coefficients": coefficients, "w": weights,
        "q": q, "D": delay, "M": window, "L": epoch, "period": period,
        "residual_mode": mode, "initial_profile": initial, "steps": steps,
        "delay_policy": "oldest" if oldest else "(k+2*i+j) mod (D+1)",
        "common_forcing": forcing, "updated_components": updates,
        "epsilon_components": residual, "epsilon_weighted": epsilon,
        "scalar_floor": radius, "vector_floor": floor, "V0": initial_bound,
        "samples": samples,
    }
    return {"report": report, "state": state, "recent": recent, "h": h, "g": g}


def qualify():
    CHECKS.clear()
    examples = []
    total_cases = total_updates = 0
    choices = ((0,), (1,), (0, 1))
    periods = [period for period in product(choices, repeat=2) if fair(period, 2, 2)]
    for q, delay, period, mode, initial in product(
        (F(0), F(1, 2), F(9, 10)), range(3), periods,
        ("none", "bounded_pair", "quantized_one_side"), ("zero", "alternating")
    ):
        weights = (F(2), F(1))
        matrix = ((q / 2, q), (q / 4, q / 2))
        coefficients = tuple(tuple(-a if delay % 2 and i != j else a
                                   for j, a in enumerate(row))
                             for i, row in enumerate(matrix))
        name = f"grid-{q}-D{delay}-{period}-{mode}-{initial}"
        result = qualify_case(name, matrix, coefficients, weights, q, delay, 2,
                              period, mode, initial, 4 * (delay + 2) + 2)
        total_cases += 1
        total_updates += result["report"]["updated_components"]
        if (q == F(9, 10) and delay == 2 and period == ((0,), (1,))
                and initial == "alternating"):
            examples.append(result["report"])
    grid_cases = total_cases
    sharp = qualify_case("sharp_oldest_read_bound", ((F(1, 2),),), ((F(1, 2),),),
                         (F(1),), F(1, 2), 2, 1, ((0,),), "none", "constant", 12,
                         oldest=True, forcing=False)
    for k, value in sharp["state"].items():
        if k >= 0:
            check(value == F(1, 2) ** ((k + 2) // 3), "sharp_equality", f"k={k}")
    weights = (F(1), F(2), F(1))
    matrix = tuple(tuple(F(2, 3) * wi / (3 * wj) for wj in weights) for wi in weights)
    batched = qualify_case("three_cells_batched_delayed_below_floor", matrix, matrix,
                           weights, F(2, 3), 3, 2, ((0, 2), (1,)), "bounded_pair",
                           "below_floor", 22)
    naive = qualify_case("naive_epoch_counterexample", ((F(1, 2), F(0)), (F(0), F(1, 2))),
                         ((F(1, 2), F(0)), (F(0), F(1, 2))), (F(1), F(1)), F(1, 2),
                         0, 3, ((0,), (0,), (1,)), "bounded_positive", "zero", 3,
                         forcing=False, residual_override=(F(1), F(1)))
    for result in (sharp, batched, naive):
        examples.append(result["report"])
        total_cases += 1
        total_updates += result["report"]["updated_components"]
    naive_rhs = F(1, 2) * naive["recent"][0] + 1
    check(naive["recent"][3] > naive_rhs, "counterexample", "naive epoch bound must fail")
    check(naive["h"][3] == (F(3, 2), F(1)), "counterexample", "exact counterexample states")
    rejections = []
    for q, weight in product((F(0), F(1, 2), F(9, 10), F(999, 1000)),
                             (F(1, 2), F(1), F(3))):
        check(not gain_ok(((F(1),),), (weight,), q), "mem_gain_rejection", f"q={q}, w={weight}")
        rejections.append({"q": q, "w": weight, "gain_minus_qw": (1 - q) * weight})
    memory_h, memory_g = F(1), F(0)
    for k in range(12):
        memory_h, memory_g = memory_h, memory_g  # Identity HOLD, no rounding.
        check(abs(memory_h - memory_g) == 1, "mem_hold", f"unchanged distinct states at {k+1}")
    check(not fair(((0,),), 2, 2), "premise_negative_control", "unfair schedule is rejected")
    return {
        "status": "PASS_FINITE_EXACT_RATIONAL_QUALIFICATION",
        "scope": "Finite checks of conditional inequalities, not a replacement for the proof.",
        "not_established": ["Hepta satisfies gain/domain/fairness/delay premises",
                            "native HIA numerical or owner correctness",
                            "task benefit, cell differentiation gain, or RSI"],
        "native_hia_calls": 0, "training_steps": 0, "scientific_task_runs": 0,
        "arithmetic": "fractions.Fraction; no floating-point dynamical comparisons",
        "finite_grid": {"q": (F(0), F(1, 2), F(9, 10)), "D": (0, 1, 2), "M": 2,
                        "weights": (F(2), F(1)), "periods": periods,
                        "residual_modes": ("none", "bounded_pair", "quantized_one_side"),
                        "initial_profiles": ("zero", "alternating"),
                        "horizon": "4*(D+M)+M", "cases": grid_cases},
        "total_trajectory_cases": total_cases, "total_updated_components": total_updates,
        "checks_by_kind": dict(sorted(CHECKS.items())), "representative_cases": examples,
        "naive_epoch_counterexample": {"E_after_three_steps": naive["recent"][3],
                                       "incorrect_qV0_plus_epsilon": naive_rhs,
                                       "actual_states": naive["h"][3],
                                       "valid_uniform_radius": F(2)},
        "persistent_memory": {"domain": "[0,1], containing two states differing only in MEM",
                              "initial_states": (F(1), F(0)), "hold_steps": 12,
                              "final_error": abs(memory_h - memory_g),
                              "gain_condition_rejections": rejections,
                              "general_argument": "e_m>0 and e_m<=A_mm*e_m imply A_mm>=1; "
                                                  "then (Aw)_m>=w_m>q*w_m for any w_m>0,q<1."},
    }


def encode(value):
    if isinstance(value, F):
        return str(value)
    if isinstance(value, dict):
        return {key: encode(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [encode(item) for item in value]
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="-", help="new JSON file, or '-' for stdout")
    args = parser.parse_args()
    started_wall, started_cpu = time.perf_counter(), time.process_time()
    source = Path(__file__).resolve()
    try:
        qualification = qualify()
        code = 0
    except (ArithmeticError, ValueError, StopIteration) as error:
        qualification = {"status": "FAIL", "error": str(error), "checks_by_kind": dict(CHECKS)}
        code = 1
    report = {
        "schema": "hepta.asynchronous-stability.fraction-qualification.v1",
        "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "protocol_sha256": hashlib.sha256(source.with_name("cell_math_protocol.md").read_bytes()).hexdigest(),
        "run": {"python": sys.version.split()[0], "platform": platform.system(),
                "wall_seconds": time.perf_counter() - started_wall,
                "process_cpu_seconds": time.process_time() - started_cpu},
        "qualification": qualification,
    }
    payload = json.dumps(encode(report), ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
    if args.output == "-":
        sys.stdout.write(payload)
    else:
        with Path(args.output).open("x", encoding="utf-8") as handle:
            handle.write(payload)
        print(json.dumps({"status": qualification["status"], "output": args.output,
                          "cases": qualification.get("total_trajectory_cases"),
                          "checks": sum(CHECKS.values())}, sort_keys=True))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
