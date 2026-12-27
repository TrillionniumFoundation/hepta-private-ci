"""Finite rational qualifications; never call a fit, sampler or native loader."""
from fractions import Fraction
import itertools
from pathlib import Path
import sys

from memory_data import POPULATION
from memory_math import (TARGET_DENOMINATOR, batch_gradient, checked_weights, feature_numerators,
                         label_numerator, prediction_numerator, rebase_fast,
                         round_ratio_ties_even, selection_gate, sum_banks)
from t7_contract import CONTEXT_QUARTERS, S

sys.path.insert(0, str(Path(__file__).resolve().parent / "native_reference"))
from prepare import plasticity_delta


def require_reject(action):
    try:
        action()
    except (ValueError, OverflowError, TypeError):
        return
    raise AssertionError("Expected bounded malformed input rejection")


def finite_population_checks():
    grid = [feature_numerators(u, v, context) for context in CONTEXT_QUARTERS for u, v in POPULATION]
    moments = [[sum(Fraction(row[i] * row[j], 32 * 32) for row in grid) / len(grid)
                for j in range(4)] for i in range(4)]
    diagonal = [Fraction(27, 256)] * 2 + [Fraction(27, 256) * Fraction(5, 16)] * 2
    assert moments == [[diagonal[i] if i == j else 0 for j in range(4)] for i in range(4)]
    factors = [1 + Fraction(a * b, 16) for a in CONTEXT_QUARTERS for b in CONTEXT_QUARTERS]
    assert min(factors) == Fraction(7, 16)
    return grid, {"feature_points": len(grid), "minimum_cross_context_same_query_factor": [7, 16],
                  "exact_gram_diagonal": [[x.numerator, x.denominator] for x in diagonal]}


def arithmetic_checks(grid):
    base = [{"id": "finite:" + str(index), "x32": row, "y512": [-240, -16, 0, 16, 240][index % 5]}
            for index, row in enumerate(grid[::37][:8])]
    assert len(base) == 8
    vectors = [[0] * 4, [S, -S, 2 * S, -2 * S], [4 * S, -4 * S, 4 * S, -4 * S],
               [-4 * S, 4 * S, -4 * S, 4 * S], [8 * S, 8 * S, -8 * S, -8 * S],
               [S + 1, -S - 1, S // 7, -S // 13]]
    gradients, scalars = 0, 0
    for weights, count, divisor, teacher in itertools.product(vectors, (4, 8), (1, 2), (False, True)):
        rows = base[:count]
        targets = ([prediction_numerator([S // 3, -S // 7, 2 * S, -2 * S], row) for row in rows]
                   if teacher else [label_numerator(row) for row in rows])
        got = batch_gradient(weights, rows, targets, divisor)
        point = [Fraction(value, S) for value in weights]
        def loss(theta):
            return sum((sum(w * Fraction(x, 32) for w, x in zip(theta, row["x32"]))
                        - Fraction(target, TARGET_DENOMINATOR)) ** 2
                       for row, target in zip(rows, targets)) / (2 * count * divisor)
        step = Fraction(1, 1024)
        for coordinate in range(4):
            left, right = list(point), list(point)
            left[coordinate] -= step
            right[coordinate] += step
            # Exact central differences equal the exact derivative of a quadratic.
            exact = (loss(right) - loss(left)) / (2 * step)
            assert exact == Fraction(got["numerators"][coordinate], got["denominator"])
            assert Fraction.from_float(got["values"][coordinate]) == exact
            raw = round(exact * S)
            assert got["q32"][coordinate] == raw
            delta = (-1 if raw > 0 else 1) * (abs(raw) // 4)
            assert plasticity_delta(raw, -S, S // 4, S, -4 * S, 4 * S) == delta
            scalars += 1
        gradients += 1
    rounding = 0
    for numerator in range(-65, 66):
        for power in range(1, 8):
            assert round_ratio_ties_even(numerator, 1 << power) == round(Fraction(numerator, 1 << power))
            rounding += 1
    valid, rejected, hot_dots = 0, 0, 0
    for w, f, c in itertools.product((-4 * S, -S, 0, S, 4 * S), repeat=3):
        if abs(f + w - c) > 4 * S:
            require_reject(lambda: rebase_fast([w] * 4, [f] * 4, [c] * 4))
            rejected += 1
        else:
            new_fast = rebase_fast([w] * 4, [f] * 4, [c] * 4)
            before, after = sum_banks([w] * 4, [f] * 4), sum_banks([c] * 4, new_fast)
            assert before == after
            for row in grid:
                assert sum(a * x for a, x in zip(before, row)) == sum(b * x for b, x in zip(after, row))
                hot_dots += 1
            valid += 1
    for weights in ([True, 0, 0, 0], [4 * S + 1, 0, 0, 0], [0, 0, 0], [-(1 << 63), 0, 0, 0]):
        require_reject(lambda: checked_weights(weights))
    return {"exact_quadratic_gradient_batches": gradients, "scalar_integer_oracle_checks": scalars,
            "rounding_cases": rounding, "valid_rebases": valid, "bounded_rebase_rejections": rejected,
            "identical_hot_dot_products": hot_dots, "malformed_weight_rejections": 4}


def selector_checks():
    zero = [{"id": f"selector:{j}", "x32": [16, 0, -12, 0], "y512": 0} for j in range(8)]
    def weights(first):
        return [first, 0, 0, 0]
    assert not selection_gate(weights(S // 32), weights(0), {"A": zero}, "A")["accept"]
    assert selection_gate(weights(S // 32 + 1), weights(0), {"A": zero}, "A")["accept"]
    assert not selection_gate(weights(S // 32 - 1), weights(0), {"A": zero}, "A")["accept"]
    assert not selection_gate(weights(0), weights(S // 32), {"A": zero}, "A")["accept"]
    current = [{**row, "y512": 64} for row in zero]
    selection = {"A": zero, "B": current}
    assert selection_gate(weights(S // 32), weights(3 * S // 32), selection, "B")["accept"]
    assert not selection_gate(weights(S // 32), weights(3 * S // 32 + 1), selection, "B")["accept"]
    assert selection_gate(weights(S // 32), weights(3 * S // 32 - 1), selection, "B")["accept"]
    require_reject(lambda: selection_gate(weights(0), weights(0), {"A": zero[:7]}, "A"))
    return {"exact_threshold_and_retention_cases": 7, "malformed_selector_rejections": 1}
