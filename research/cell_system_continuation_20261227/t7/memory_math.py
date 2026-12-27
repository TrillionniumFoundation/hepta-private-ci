"""Exact dyadic host forward, gradients, selector and fast/slow rebase."""
from fractions import Fraction
import math

from t7_contract import MAX_I64, MIN_I64, S

FEATURE_DENOMINATOR = 32
TARGET_DENOMINATOR = FEATURE_DENOMINATOR * S


def checked_weights(weights, bound=4 * S):
    if len(weights) != 4 or any(type(x) is not int or not -bound <= x <= bound for x in weights):
        raise ValueError("Expected four bounded signed Q32 weights")
    if any(not MIN_I64 <= x <= MAX_I64 for x in weights):
        raise OverflowError("Weight outside i64")
    return list(weights)


def sum_banks(first, second):
    checked_weights(first)
    checked_weights(second)
    return checked_weights([a + b for a, b in zip(first, second)], 8 * S)


def feature_numerators(u8, v8, context_quarter):
    if (type(u8) is not int or type(v8) is not int or not -4 <= u8 <= 4 or not -4 <= v8 <= 4
            or (u8 == 0 and v8 == 0) or type(context_quarter) is not int
            or context_quarter not in (-3, -1, 1, 3)):
        raise ValueError("Feature outside the fixed finite population")
    return [4 * u8, 4 * v8, context_quarter * u8, context_quarter * v8]


def prediction_numerator(weights, row):
    if len(weights) != 4 or len(row["x32"]) != 4:
        raise ValueError("Expected four coordinates")
    return sum(w * x for w, x in zip(weights, row["x32"]))


def label_numerator(row):
    return row["y512"] * (S // 16)


def round_ratio_ties_even(numerator, denominator):
    if type(numerator) is not int or type(denominator) is not int or denominator <= 0:
        raise ValueError("Expected signed integer ratio")
    quotient, remainder = divmod(abs(numerator), denominator)
    if 2 * remainder > denominator or (2 * remainder == denominator and quotient % 2):
        quotient += 1
    return -quotient if numerator < 0 else quotient


def batch_gradient(weights, rows, targets=None, divisor=1):
    checked_weights(weights, 8 * S)
    if len(rows) not in (4, 8) or divisor not in (1, 2):
        raise ValueError("Expected a frozen batch and phase scale")
    target_values = [label_numerator(row) for row in rows] if targets is None else list(targets)
    if len(target_values) != len(rows) or any(type(x) is not int for x in target_values):
        raise ValueError("Expected exact dyadic targets")
    numerators = [0] * 4
    for row, target in zip(rows, target_values):
        residual = prediction_numerator(weights, row) - target
        for j, x in enumerate(row["x32"]):
            numerators[j] += residual * x
    denominator = len(rows) * FEATURE_DENOMINATOR * TARGET_DENOMINATOR * divisor
    # Integer accumulation plus a power-of-two division is exact here. This
    # check rejects a case that would need a wider binary64 significand.
    if any(abs(value) >= 1 << 53 for value in numerators) or denominator & (denominator - 1):
        raise OverflowError("Gradient cannot be certified exactly representable in binary64")
    values = [value / denominator for value in numerators]
    raw = [round_ratio_ties_even(value * S, denominator) for value in numerators]
    if any(not math.isfinite(g) or abs(g) > 12 for g in values):
        raise ValueError("Gradient outside finite arithmetic guard")
    if any(round(g * S) != q for g, q in zip(values, raw)):
        raise AssertionError("Host gradient quantization differs from exact ties-to-even")
    return {"numerators": numerators, "denominator": denominator, "values": values, "q32": raw}


def mse_record(weights, rows):
    if not rows:
        raise ValueError("Cannot score an empty selection or evaluation set")
    sse = sum((prediction_numerator(weights, row) - label_numerator(row)) ** 2 for row in rows)
    denominator = len(rows) * TARGET_DENOMINATOR ** 2
    return {"sse_numerator": sse, "mse_denominator": denominator,
            "examples": len(rows), "mse": sse / denominator}


def selection_gate(reference, candidate, select_by_task, current_task):
    if current_task not in select_by_task or not 1 <= len(select_by_task) <= 4:
        raise ValueError("Selector requires the current and only observed task selections")
    rows = {}
    before, after, count = 0, 0, 0
    retention_ok = True
    for task, examples in sorted(select_by_task.items()):
        if len(examples) != 8:
            raise ValueError("Each observed task supplies exactly eight Select examples")
        old, new = mse_record(reference, examples), mse_record(candidate, examples)
        difference = new["sse_numerator"] - old["sse_numerator"]
        okay = difference * 512 <= old["mse_denominator"]
        if task != current_task:
            retention_ok = retention_ok and okay
        rows[task] = {"reference": old, "candidate": new,
                      "retention_checked": task != current_task, "within_tolerance": okay}
        before += old["sse_numerator"]
        after += new["sse_numerator"]
        count += len(examples)
    improved = (before - after) * 4096 > count * TARGET_DENOMINATOR ** 2
    return {"accept": improved and retention_ok, "strict_pooled_improvement": improved,
            "all_prior_other_tasks_within_tolerance": retention_ok, "by_task": rows,
            "selector_example_predictions": 2 * count,
            "threshold_is_statistical_confidence_bound": False}


def rebase_fast(old_slow, old_fast, candidate):
    for value in (old_slow, old_fast, candidate):
        checked_weights(value)
    original_sum = sum_banks(old_slow, old_fast)
    rebased = checked_weights([f + w - c for w, f, c in zip(old_slow, old_fast, candidate)])
    if sum_banks(candidate, rebased) != original_sum:
        raise AssertionError("Consolidation changed the hot parameter sum")
    return rebased


def exact_gradient_reference(weights, rows, targets=None, divisor=1):
    """Finite qualification helper; no parameter updates or native invocation."""
    target_values = [label_numerator(row) for row in rows] if targets is None else targets
    return [sum((Fraction(prediction_numerator(weights, row) - target, TARGET_DENOMINATOR)
                 * Fraction(row["x32"][j], FEATURE_DENOMINATOR)
                 for row, target in zip(rows, target_values)), Fraction()) / (len(rows) * divisor)
            for j in range(4)]
