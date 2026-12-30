"""Exact-rational conservative improvement for a fixed finite operator table.

The caller supplies valid action intervals and true-model contraction/error
bounds. This module does not establish those assumptions or execute a model.
"""
from dataclasses import asdict, dataclass
from fractions import Fraction
import math


def rational(value):
    if type(value) is float:
        if not math.isfinite(value):
            raise ValueError("nonfinite number")
        value = Fraction.from_float(value)
    elif type(value) is int:
        value = Fraction(value)
    elif type(value) is not Fraction:
        raise ValueError("expected int, finite float or exact Fraction")
    if max(value.numerator.bit_length(), value.denominator.bit_length()) > 4096:
        raise ValueError("input rational exceeds declared bit limit")
    return value


@dataclass(frozen=True)
class GuardDecision:
    baseline: tuple
    policy: tuple
    baseline_residual_upper: Fraction
    baseline_value_error_upper: Fraction
    lower_advantages: tuple
    selected_gain_lowers: tuple
    threshold: Fraction

    def to_mapping(self):
        def encode(value):
            if isinstance(value, Fraction):
                return str(value)
            if isinstance(value, (tuple, list)):
                return [encode(item) for item in value]
            if isinstance(value, dict):
                return {key: encode(item) for key, item in value.items()}
            return value
        result = encode(asdict(self))
        result["replacements"] = sum(a != b for a, b in zip(self.baseline, self.policy))
        result["arithmetic"] = "exact rational on supplied encoded values"
        result["true_operator_assumptions_checked_by_this_function"] = False
        return result


def conservative_improvement(anchor, intervals, baseline, contraction_upper,
                             domain_bound, model_errors, threshold=0):
    """Select an action only if its real-model baseline advantage has lower > tau.

    Inputs: at most 64 states and 32 actions/state; intervals and model_errors
    cover exactly the same legal actions. Model errors refer to this anchor.
    The returned gains are conditional real-model value-improvement bounds;
    independent interval/model provenance must accompany deployment.
    """
    values = tuple(rational(value) for value in anchor)
    c, bound, tau = map(rational, (contraction_upper, domain_bound, threshold))
    if not 1 <= len(values) <= 64 or not 0 <= c < 1 or bound <= 0 or tau < 0:
        raise ValueError("invalid state count, contraction, domain or threshold")
    if any(not -bound <= value <= 0 for value in values):
        raise ValueError("anchor outside invariant domain")
    baseline = tuple(baseline)
    intervals, model_errors = tuple(intervals), tuple(model_errors)
    if not len(intervals) == len(model_errors) == len(baseline) == len(values):
        raise ValueError("state shape mismatch")
    table, errors = [], []
    for actions, row_errors, selected in zip(intervals, model_errors, baseline):
        actions, row_errors = tuple(actions), tuple(row_errors)
        if not 1 <= len(actions) <= 32 or len(actions) != len(row_errors):
            raise ValueError("action shape mismatch")
        if type(selected) is not int or not 0 <= selected < len(actions):
            raise ValueError("baseline action is unavailable")
        row = []
        for pair in actions:
            pair = tuple(pair)
            if len(pair) != 2:
                raise ValueError("interval requires two endpoints")
            lo, hi = map(rational, pair)
            if not -bound <= lo <= hi <= 0:
                raise ValueError("invalid action interval")
            row.append((lo, hi))
        row_errors = tuple(rational(error) for error in row_errors)
        if any(error < 0 for error in row_errors):
            raise ValueError("negative model error")
        table.append(tuple(row))
        errors.append(row_errors)
    residual = max(max(abs(lo-values[s]), abs(hi-values[s])) + errors[s][b]
                   for s, b in enumerate(baseline) for lo, hi in [table[s][b]])
    evaluation_error = min(bound, residual / (1-c))
    lower_rows, policy, gains = [], [], []
    for s, (actions, b) in enumerate(zip(table, baseline)):
        row = []
        for a, (lo, _) in enumerate(actions):
            lower_from_anchor = lo-values[s]-errors[s][a]-(1+c)*evaluation_error
            lower_from_pair = lo-table[s][b][1]-errors[s][a]-errors[s][b]-2*c*evaluation_error
            row.append(Fraction(0) if a == b else max(lower_from_anchor, lower_from_pair))
        selected, best = b, tau
        for a, lower in enumerate(row):
            if a != b and lower > best:
                selected, best = a, lower
        policy.append(selected)
        gains.append(Fraction(0) if selected == b else row[selected])
        lower_rows.append(tuple(row))
    return GuardDecision(baseline, tuple(policy), residual, evaluation_error,
                         tuple(lower_rows), tuple(gains), tau)
