"""Constructed geometry/control experiment for splitting a readout feature within one cell type."""
import json
import math
import time
from fractions import Fraction


def split(row, multiplier):
    if multiplier is None:
        return row
    return (row[0] * multiplier,) * 4 + row[1:]


def product(left, right):
    value = 0.0
    for a, b in zip(left, right, strict=True):
        value += a * b
    return value


def exact_gram(rows):
    return [[sum((Fraction(a) * Fraction(b) for a, b in zip(lhs, rhs, strict=True)), Fraction(0))
             for rhs in rows] for lhs in rows]


def stable_sigmoid(logit):
    if logit >= 0:
        return 1 / (1 + math.exp(-logit))
    exponent = math.exp(logit)
    return exponent / (1 + exponent)


def train_and_observe(all_rows, multiplier, steps):
    z1, z2, left, right = (split(row, multiplier) for row in all_rows)
    training = ((z1, 1), (z2, 0))
    l2 = 1 / 64
    beta = l2 + (product(z1, z1) + product(z2, z2)) / 8
    rate = min(1.0, 1 / beta)
    theta = [0.0] * len(z1)
    margins = []
    for step in range(steps + 1):
        margins.append(product(theta, left) - product(theta, right))
        if step == steps:
            break
        grad = [0.0] * len(theta)
        for z, label in training:
            residual = (stable_sigmoid(product(theta, z)) - label) / len(training)
            for j, feature in enumerate(z):
                grad[j] += residual * feature
        theta = [w - rate * (g + l2 * w) for w, g in zip(theta, grad, strict=True)]
    return {"dimensions_with_bias": len(z1), "effective_rate": rate, "query_margin_trace": margins}


def run():
    start, cpu = time.perf_counter_ns(), time.process_time_ns()
    def row(a, b, c):
        return (a, b, c) + (0.0,) * 1021 + (1.0,)
    original = [row(1.5, -0.5, 0.25), row(-0.75, 1.25, 0.5), row(0.25, 1, 1), row(-0.75, 2, 0.5)]
    cases = [("original", None), ("four_halves", 0.5), ("four_unscaled", 1.0)]
    original_gram = exact_gram(original)
    outcomes = {}
    for label, scale in cases:
        active = [split(z, scale) for z in original]
        gram = exact_gram(active)
        control = train_and_observe(original, scale, steps=12)
        control["exact_all_training_and_query_gram_equal"] = gram == original_gram
        control["exact_training_gram"] = [[str(a) for a in r[:2]] for r in gram[:2]]
        outcomes[label] = control
    baseline = outcomes["original"]
    for control in outcomes.values():
        control["maximum_margin_trace_difference"] = max(abs(x-y) for x,y in zip(
            control["query_margin_trace"], baseline["query_margin_trace"], strict=True))
    assert outcomes["four_halves"]["exact_all_training_and_query_gram_equal"]
    assert outcomes["four_halves"]["effective_rate"] == baseline["effective_rate"]
    assert outcomes["four_halves"]["maximum_margin_trace_difference"] < 1e-12
    assert not outcomes["four_unscaled"]["exact_all_training_and_query_gram_equal"]
    assert outcomes["four_unscaled"]["maximum_margin_trace_difference"] > 1e-3
    return {"schema": "hepta.constructed-readout-neutral-split.v1", "steps": 12,
            "all_arms_initial_parameters": "zero", "training_labels": [1, 0], "l2": 1/64,
            "arms": outcomes, "actual_models_used": 0, "scientific_n": 0,
            "wall_ns": time.perf_counter_ns()-start, "cpu_ns": time.process_time_ns()-cpu}


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, indent=2))
