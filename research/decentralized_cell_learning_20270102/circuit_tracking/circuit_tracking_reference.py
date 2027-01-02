"""Exact finite reference checks for changing asynchronous Cell circuits."""

import argparse
import datetime
from fractions import Fraction as Q
import gzip
import hashlib
import json
from pathlib import Path
import platform
import random
import time


def norm(vector, weights):
    return max(abs(x) / w for x, w in zip(vector, weights, strict=True))


def subtract(a, b):
    return [x - y for x, y in zip(a, b, strict=True)]


def apply(matrix, bias, x):
    return [sum(a * z for a, z in zip(row, x, strict=True)) + b
            for row, b in zip(matrix, bias, strict=True)]


def encode(value):
    if isinstance(value, Q):
        return [value.numerator, value.denominator]
    if isinstance(value, list):
        return [encode(item) for item in value]
    if isinstance(value, dict):
        return {str(key): encode(item) for key, item in value.items()}
    return value


def finite_deadline(q, error_floor, initial_error, epsilon, fairness, horizon):
    """Return a sufficient first time, or None when this bound cannot give one."""
    surplus = max(Q(0), initial_error - error_floor)
    gap = epsilon - error_floor
    if gap < 0 or (gap == 0 and q > 0 and surplus > 0):
        return None
    block = 1
    while q ** block * surplus > gap:
        block += 1
    return fairness + (block - 1) * horizon


def trial(seed, steps=64):
    rng = random.Random(seed)
    width = 2 + seed % 4
    fairness = width
    delay = (seed // 4) % 4
    q = (Q(1, 4), Q(1, 2), Q(3, 4))[seed % 3]
    eta = Q(seed % 2, 512)
    delta = Q(0) if seed % 5 == 0 else Q(1, 32)
    radius = Q(8)
    weights = [Q(1 + (seed + i) % 3) for i in range(width)]
    initial_center = [Q(rng.randint(-8, 8), 16) for _ in weights]
    centers = {t: [v * w for v, w in zip(initial_center, weights, strict=True)]
               for t in range(-delay, 1)}
    moving = initial_center[:]
    for t in range(1, steps + 1):
        for i in range(width):
            step = rng.choice((-1, 1)) * delta
            if abs(moving[i] + step) > 1:
                step = -step
            moving[i] += step
        centers[t] = [v * w for v, w in zip(moving, weights, strict=True)]
        assert norm(subtract(centers[t], centers[t - 1]), weights) <= delta

    matrices, biases = [], []
    for t in range(steps + 1):
        matrix = []
        for i in range(width):
            counts = [rng.randrange(4) for _ in weights]
            if not any(counts):
                counts[i] = 1
            row = [q * Q(c, sum(counts)) * weights[i] / weights[j]
                   for j, c in enumerate(counts)]
            assert sum(abs(a) * w / weights[i]
                       for a, w in zip(row, weights, strict=True)) == q
            matrix.append(row)
        at_center = apply(matrix, [Q(0)] * width, centers[t])
        bias = subtract(centers[t], at_center)
        assert apply(matrix, bias, centers[t]) == centers[t]
        assert q * radius + norm(bias, weights) + eta <= radius
        matrices.append(matrix)
        biases.append(bias)

    states = {t: [Q(rng.randint(-32, 32), 8) * w for w in weights]
              for t in range(-delay, 1)}
    errors = {t: norm(subtract(x, centers[t]), weights) for t, x in states.items()}
    transitions = []
    for t in range(steps):
        index = t % width
        stamps = [t - rng.randint(0, delay) for _ in weights]
        stale = [states[s][j] for j, s in enumerate(stamps)]
        disturbance = Q(rng.choice((-2, -1, 0, 1, 2)), 2) * eta * weights[index]
        out = apply(matrices[t], biases[t], stale)[index] + disturbance
        new = states[t][:]
        new[index] = out
        states[t + 1] = new
        errors[t + 1] = norm(subtract(new, centers[t + 1]), weights)
        assert norm(new, weights) <= radius
        transitions.append({"time": t, "updated": index, "stamps": stamps,
                            "disturbance": disturbance})

    for first in range(steps - fairness + 1):
        assert {item["updated"] for item in transitions[first:first + fairness]} == set(range(width))
    horizon = fairness + delay
    floor = (eta + (q * delay + fairness) * delta) / (1 - q)
    initial_error = max(errors[t] for t in range(-delay, fairness))
    warmup_bound = max(errors[t] for t in range(-delay, 1))
    warmup_bound = max(warmup_bound, (eta + q * delay * delta) / (1 - q))
    for t in range(fairness):
        assert errors[t] <= warmup_bound + t * delta
    assert initial_error <= warmup_bound + (fairness - 1) * delta

    bounds = []
    for n in range(fairness, steps + 1):
        recent = max(errors[s] for s in range(n - horizon, n))
        recurrence = q * recent + eta + (q * delay + fairness) * delta
        block = 1 + (n - fairness) // horizon
        bound = floor + q ** block * max(Q(0), initial_error - floor)
        assert errors[n] <= recurrence
        assert errors[n] <= bound
        bounds.append({"time": n, "error": errors[n], "recurrence": recurrence,
                       "tracking_bound": bound, "block": block})

    edits = []
    for t in range(steps):
        residual = norm(subtract(apply(matrices[t + 1], biases[t + 1], centers[t]), centers[t]), weights)
        actual_drift = norm(subtract(centers[t + 1], centers[t]), weights)
        operator_bound = max(
            (radius * sum(abs(matrices[t + 1][i][j] - matrices[t][i][j]) * weights[j]
                          for j in range(width)) + abs(biases[t + 1][i] - biases[t][i])) / weights[i]
            for i in range(width)
        )
        assert actual_drift <= residual / (1 - q)
        assert residual <= operator_bound
        edits.append({"time": t, "drift": actual_drift, "fixed_point_residual": residual,
                      "domain_operator_bound": operator_bound})
    gamma = max(item["domain_operator_bound"] for item in edits)
    effective_delta = min(delta, gamma / (1 - q))
    effective_floor = (eta + (q * delay + fairness) * effective_delta) / (1 - q)
    gamma_floor = eta / (1 - q) + (q * delay + fairness) * gamma / (1 - q) ** 2
    assert effective_floor <= floor
    assert effective_floor <= gamma_floor
    epsilon = effective_floor + 1
    deadline = finite_deadline(q, effective_floor, initial_error, epsilon, fairness, horizon)
    assert deadline is not None and deadline <= steps
    checked_times = []
    for n in range(deadline, steps + 1):
        assert errors[n] <= epsilon
        checked_times.append(n)
    return {"seed": seed, "dimension": width, "B": fairness, "D": delay,
            "q": q, "eta": eta, "delta": delta, "weights": weights,
            "radius": radius, "floor": floor, "initial_error": initial_error,
            "initial_only_bound": warmup_bound + (fairness - 1) * delta,
            "matrices": matrices, "biases": biases, "fixed_points": centers,
            "states": states, "errors": errors, "transitions": transitions,
            "bounds": bounds, "edits": edits,
            "effective_delta": effective_delta, "effective_floor": effective_floor,
            "gamma_floor": gamma_floor,
            "finite_deadline": {"epsilon": epsilon, "first_time": deadline,
                                "checked_times": checked_times}}


def counterexamples():
    q = Q(1, 2)
    x0, p0, p1 = Q(0), Q(1), Q(-1)
    x1 = q * x0 + (1 - q) * p0
    error = abs(x1 - p1)
    false_bound = q * abs(x0 - p0)
    assert error > false_bound
    unchanged = [Q(1)]
    for _ in range(24):
        selected = set()
        unchanged.append(Q(0) if 0 in selected else unchanged[-1])
    assert all(value == 1 for value in unchanged)
    stale_outputs = [Q(1)]
    for _ in range(24):
        stale_outputs.append(q * stale_outputs[0])
    assert stale_outputs[2] > q ** 2
    scale = 2 ** 24
    output1, output2 = (scale // 2) // scale, (scale // 2 * 2) // scale
    assert output2 - output1 == 1
    assert Q(output2 - output1) > q * (2 - 1)
    loose_delta = Q(1)
    zero_gamma = Q(0)
    old_floor = loose_delta / (1 - q)
    corrected_delta = min(loose_delta, zero_gamma / (1 - q))
    corrected_floor = corrected_delta / (1 - q)
    assert old_floor > zero_gamma / (1 - q) ** 2
    assert corrected_floor == 0
    equality_states = [Q(2)]
    for _ in range(24):
        equality_states.append(q * equality_states[-1] + Q(1, 2))
    assert all(value == 1 + q ** n and value > 1
               for n, value in enumerate(equality_states))
    assert finite_deadline(q, Q(1), Q(2), Q(1), 1, 1) is None
    assert finite_deadline(Q(0), Q(1), Q(2), Q(1), 1, 1) == 1
    assert finite_deadline(q, Q(1), Q(1), Q(1), 1, 1) == 1
    return {"moving_fixed_point_without_drift_term": {"error": error, "false_bound": false_bound},
            "missing_fairness": {"map": "constant zero", "states": unchanged, "fixed_point": Q(0)},
            "unbounded_stale_input": {"outputs": stale_outputs, "false_second_bound": q ** 2},
            "floor_not_half_lipschitz": {"input_words": [1, 2], "output_words": [output1, output2]},
            "loose_declared_drift": {"declared_delta": loose_delta, "actual_gamma": zero_gamma,
                                     "old_floor": old_floor, "corrected_floor": corrected_floor},
            "limsup_is_not_finite_attainment": {"states": equality_states, "epsilon": Q(1),
                                               "finite_deadline": None}}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    source = Path(__file__).read_bytes()
    (args.output / "source.py").write_bytes(source)
    started = datetime.datetime.now(datetime.timezone.utc).isoformat()
    clock = time.perf_counter()
    trials = [trial(seed) for seed in range(32)]
    data = {"schema": "hepta.circuit_tracking.exact_reference.v1", "trials": trials,
            "counterexamples": counterexamples()}
    canonical = json.dumps(encode(data), sort_keys=True, separators=(",", ":")).encode()
    compressed = gzip.compress(canonical, mtime=0)
    (args.output / "exact_trials.json.gz").write_bytes(compressed)
    receipt = {"schema": "hepta.circuit_tracking.execution.v1", "exit_code": 0,
               "started_at_utc": started, "finished_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
               "elapsed_seconds": time.perf_counter() - clock, "python": platform.python_version(),
               "source_sha256": hashlib.sha256(source).hexdigest(), "scenarios": len(trials),
               "transitions": sum(len(t["transitions"]) for t in trials),
               "tracking_bounds": sum(len(t["bounds"]) for t in trials),
               "delayed_recurrences": sum(len(t["bounds"]) for t in trials),
               "edit_bounds": sum(len(t["edits"]) for t in trials),
               "finite_deadline_scenarios": len(trials),
               "finite_deadline_checks": sum(len(t["finite_deadline"]["checked_times"]) for t in trials),
               "counterexample_families": len(data["counterexamples"]),
               "canonical_bytes": len(canonical), "canonical_sha256": hashlib.sha256(canonical).hexdigest(),
               "archive_bytes": len(compressed), "archive_sha256": hashlib.sha256(compressed).hexdigest(),
               "BP_steps": 0, "model_calls": 0, "production_adoptions": 0}
    assert Path(__file__).read_bytes() == source
    (args.output / "RESULT.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt))


if __name__ == "__main__":
    main()
