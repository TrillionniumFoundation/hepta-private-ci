#!/usr/bin/env python3
"""Exact finite controls for a frozen quadratic Cell-edit objective.

This is a mathematical reference, not a production Cell owner or neural model
training run. All comparisons use Fraction; no original experiment is refit.
"""
from __future__ import annotations

import hashlib
import json
import random
import sys
import time
from fractions import Fraction as F
from pathlib import Path

Q = 1 << 24


def transpose(a):
    return [list(row) for row in zip(*a)]


def multiply(a, b):
    bt = transpose(b)
    return [[sum((u * v for u, v in zip(row, col)), F(0)) for col in bt] for row in a]


def add(a, b, scale=F(1)):
    return [[u + scale * v for u, v in zip(ar, br)] for ar, br in zip(a, b)]


def inner(a, b):
    return sum((u * v for ar, br in zip(a, b) for u, v in zip(ar, br)), F(0))


def solve(a, b):
    """Exact elimination, independent of the direct objective implementation."""
    n, outputs = len(a), len(b[0])
    aug = [list(ar) + list(br) for ar, br in zip(a, b)]
    for col in range(n):
        pivot = next(i for i in range(col, n) if aug[i][col])
        aug[col], aug[pivot] = aug[pivot], aug[col]
        denom = aug[col][col]
        aug[col] = [v / denom for v in aug[col]]
        for row in range(n):
            if row != col:
                factor = aug[row][col]
                aug[row] = [v - factor * u for v, u in zip(aug[row], aug[col])]
    return [row[n:n + outputs] for row in aug]


def normal_system(x, y, anchor, lam):
    xt = transpose(x)
    a = multiply(xt, x)
    for i in range(len(a)):
        a[i][i] += lam
    b = add(multiply(xt, y), anchor, lam)
    return a, b


def objective_from_rows(x, y, w, anchor, lam):
    residual = add(multiply(x, w), y, F(-1))
    prior_delta = add(w, anchor, F(-1))
    return (inner(residual, residual) + lam * inner(prior_delta, prior_delta)) / 2


def block_delta(a, b, w, blocks):
    grad = add(multiply(a, w), b, F(-1))
    delta = [[F(0) for _ in row] for row in w]
    t = F(0)
    for ids in blocks:
        diagonal = [[a[i][j] for j in ids] for i in ids]
        step = solve(diagonal, [[-v for v in grad[i]] for i in ids])
        t += inner(step, multiply(diagonal, step))
        for i, values in zip(ids, step):
            delta[i] = values
    return delta, grad, t, inner(delta, multiply(a, delta))


def trunc_zero(value):
    return (1 if value >= 0 else -1) * (abs(value.numerator) // value.denominator)


def nearest_grid(value):
    scaled = value * Q
    magnitude = abs(scaled)
    rounded = (2 * magnitude.numerator + magnitude.denominator) // (2 * magnitude.denominator)
    return F(rounded if scaled >= 0 else -rounded, Q)


def exact_change(a, grad, delta):
    return inner(grad, delta) + inner(delta, multiply(a, delta)) / 2


def main():
    started = time.perf_counter()
    rng = random.Random(2026123007)
    summaries = []
    checks = 0
    strict_steps = 0
    # Data, targets, anchors and initial points are finite rational controls only.
    for case in range(24):
        width = 2 + case % 5
        outputs = 1 + case % 3
        rows = 5 + case % 4
        blocks_count = min(width, 2 + case % 2)
        blocks = [list(range(i, width, blocks_count)) for i in range(blocks_count)]
        x = [[F(rng.randint(-3, 3)) for _ in range(width)] for _ in range(rows)]
        y = [[F(rng.randint(-2, 2)) for _ in range(outputs)] for _ in range(rows)]
        anchor = [[F(rng.randint(-2, 2), 3) for _ in range(outputs)] for _ in range(width)]
        w = [[F(rng.randint(-2, 2), 2) for _ in range(outputs)] for _ in range(width)]
        lam = F(1 + case % 3, 2)
        a, b = normal_system(x, y, anchor, lam)
        optimum = solve(a, b)
        optimum_value = objective_from_rows(x, y, optimum, anchor, lam)
        initial = objective_from_rows(x, y, w, anchor, lam)
        eta = F(1, blocks_count)
        for _ in range(10):
            delta, grad, t, s = block_delta(a, b, w, blocks)
            before = objective_from_rows(x, y, w, anchor, lam)
            after_w = add(w, delta, eta)
            after = objective_from_rows(x, y, after_w, anchor, lam)
            identity = -eta * t + eta * eta * s / 2
            assert after - before == identity
            assert s <= blocks_count * t
            assert after - before <= -eta * t / 2
            assert before - optimum_value <= inner(grad, grad) / (2 * lam)
            checks += 4
            strict_steps += int(t > 0 and after < before)
            w = after_w
        summaries.append({
            "case": case, "features": width, "outputs": outputs, "blocks": blocks_count,
            "initial_gap": str(initial - optimum_value),
            "final_gap_float_for_display_only": float(after - optimum_value),
            "initial_gap_float_for_display_only": float(initial - optimum_value),
        })

    # Three blocks each solve its own exact old-snapshot subproblem. Their
    # simultaneous unscaled updates nevertheless raise the SAME global loss.
    x, y = [[F(3), F(3), F(3)]], [[F(0)]]
    anchor = [[F(0)] for _ in range(3)]
    w = [[F(1)] for _ in range(3)]
    a, b = normal_system(x, y, anchor, F(1))
    delta, grad, t, s = block_delta(a, b, w, [[0], [1], [2]])
    before = objective_from_rows(x, y, w, anchor, F(1))
    undamped = objective_from_rows(x, y, add(w, delta), anchor, F(1))
    damped = objective_from_rows(x, y, add(w, delta, F(1, 3)), anchor, F(1))
    individual = []
    for i in range(3):
        local = [[F(0)] for _ in range(3)]
        local[i] = delta[i]
        value = objective_from_rows(x, y, add(w, local), anchor, F(1))
        assert value < before
        individual.append(str(value))
    assert before == 42 and undamped == F(3402, 25) and damped == F(14, 75)
    assert objective_from_rows(x, y, add(w, delta, t / s), anchor, F(1)) == 0
    parallel_witness = {
        "before": str(before), "each_individual_after": individual,
        "simultaneous_unscaled_after": str(undamped), "safe_eta": "1/3",
        "safe_after": str(damped), "line_minimizer_eta": str(t / s),
        "loss_ratio_unscaled": str(undamped / before),
    }

    # A nearest-grid representation of the exact minimizer can be uphill for
    # a coupled quadratic. This uses actual Q24 spacing, not a toy Q value.
    x, y = [[F(3), F(-3)]], [[F(0)]]
    anchor, zero = [[F(1, Q)], [F(0)]], [[F(0)], [F(0)]]
    a, b = normal_system(x, y, anchor, F(1))
    optimum = solve(a, b)
    represented = [[nearest_grid(row[0])] for row in optimum]
    grad = add(multiply(a, zero), b, F(-1))
    represented_change = exact_change(a, grad, represented)
    continuous_change = exact_change(a, grad, optimum)
    assert continuous_change == F(-5, 19 * Q * Q)
    assert represented_change == F(4, Q * Q) > 0
    assert represented_change == objective_from_rows(x, y, represented, anchor, F(1)) - objective_from_rows(x, y, zero, anchor, F(1))
    quantized_witness = {
        "q24_scale": Q, "continuous_minimizer_raw_units": [str(row[0] * Q) for row in optimum],
        "represented_raw_words": [str(row[0] * Q) for row in represented],
        "continuous_objective_change": str(continuous_change),
        "represented_objective_change": str(represented_change),
        "strict_descent_gate_accepts": represented_change < 0,
    }

    # The actual CellHead truncates each final affine row. Its training loss
    # is a separate object from the normal-equation objective.
    truncation_checks = 0
    for _ in range(64):
        rows, width, outputs = 7, 4, 3
        x = [[F(rng.randint(-2 * Q, 2 * Q), Q) for _ in range(width)] for _ in range(rows)]
        w = [[F(rng.randint(-Q, Q), Q) for _ in range(outputs)] for _ in range(width)]
        y = [[F(rng.randint(-Q, Q), Q) for _ in range(outputs)] for _ in range(rows)]
        pred = multiply(x, w)
        executed = [[F(trunc_zero(value * Q), Q) for value in row] for row in pred]
        residual = add(pred, y, F(-1))
        execution_residual = add(executed, y, F(-1))
        loss_difference = (inner(execution_residual, execution_residual) - inner(residual, residual)) / 2
        bound = sum((abs(v) for row in residual for v in row), F(0)) / Q + F(rows * outputs, 2 * Q * Q)
        assert abs(loss_difference) <= bound
        assert all(abs(a - b) < F(1, Q) for ar, br in zip(pred, executed) for a, b in zip(ar, br))
        truncation_checks += 2

    # An old-head exact edit is not a fresh-head edit, even in one dimension.
    stale_before, stale_delta, live_before = F(1), F(-1), F(0)
    stale_witness = {
        "old_head": str(stale_before), "computed_delta": str(stale_delta),
        "live_head_after_another_edit": str(live_before),
        "live_before_objective": "0", "wrongly_applied_objective": "1/2",
        "requires_expected_head_match": True,
    }
    assert (live_before + stale_delta) ** 2 / 2 > live_before ** 2 / 2

    result = {
        "schema": "hepta.parallel-block-edit-controls.v1",
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "source_commit": "assigned_by_publication_record",
        "arithmetic": "fractions.Fraction; display floats are never acceptance evidence",
        "frozen_finite_quadratic_cases": 24, "damped_steps": 240,
        "strict_descent_steps": strict_steps, "exact_quadratic_comparisons": checks,
        "actual_q24_truncation_cases": 64, "exact_truncation_comparisons": truncation_checks,
        "parallel_counterexample": parallel_witness,
        "quantized_minimizer_counterexample": quantized_witness,
        "stale_head_counterexample": stale_witness,
        "case_summaries": summaries,
        "elapsed_seconds": time.perf_counter() - started,
        "scope": {
            "actual_neural_training": False, "original_data_fits": 0,
            "model_forwards": 0, "heldout_predictions": 0,
            "native_owner_adoption": False, "rewards_or_settlements": 0,
            "reference_quadratic_systems_solved": True,
            "universal_statement_evidence": "analytic proof in PARALLEL_BLOCK_EDITING_ZH.md; finite controls alone are not a proof",
        },
    }
    output = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("PARALLEL_BLOCK_EDIT_RESULTS.json")
    output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ["source_sha256", "frozen_finite_quadratic_cases", "damped_steps", "strict_descent_steps", "exact_quadratic_comparisons", "actual_q24_truncation_cases", "exact_truncation_comparisons", "elapsed_seconds"]}))


if __name__ == "__main__":
    main()
