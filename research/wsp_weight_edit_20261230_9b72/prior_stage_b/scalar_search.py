"""Fixed concave search using exact derivative intervals and a global gap."""
from fractions import Fraction

from scalar_arithmetic import interval, interval_sub, rational, require


GAP_TARGET = Fraction(1, 10 ** 12)
MAX_BISECTIONS = 48


def global_gap(k, derivative):
    x = rational(k)
    require(0 <= x <= 1, "concave scalar domain")
    lo, hi = interval(derivative)
    return max(Fraction(0), hi * (1 - x), -lo * x)


def solve_concave(evaluator, guard=None, on_evaluation=None):
    """Caller supplies a proved concave F with valid F/F' intervals.

    This controller does not infer concavity or validate an arbitrary oracle.
    It never uses midpoint signs of an interval that contains zero.
    """
    records, seen = [], set()

    def evaluate(x, phase):
        require(x not in seen and len(records) < MAX_BISECTIONS + 2,
                "fixed unique-point evaluation budget")
        if guard is not None:
            guard()
        value = evaluator(x)
        require(rational(value["k"]) == x, "evaluation point identity")
        value_bounds = interval(value["value_interval"])
        derivative_bounds = interval(value["derivative_interval"])
        record = {"index": len(records), "phase": phase, "k": x,
                  "value_interval": value_bounds, "derivative_interval": derivative_bounds,
                  "global_gap_upper_bound": global_gap(x, derivative_bounds)}
        records.append(record)
        seen.add(x)
        if on_evaluation is not None:
            on_evaluation(record)
        if guard is not None:
            guard()
        return record

    def finish(status, selected, bisections, bracket=None, exact_endpoint=False):
        result = {"status": status, "resolved": selected is not None,
                  "gap_target": GAP_TARGET, "maximum_bisections": MAX_BISECTIONS,
                  "bisections_completed": bisections, "evaluations": len(records),
                  "records": records, "bracket": bracket,
                  "baseline_value_interval": records[0]["value_interval"],
                  "baseline_global_gap_upper_bound": records[0]["global_gap_upper_bound"],
                  "selected_k": None, "selected_value_interval": None,
                  "selected_global_gap_upper_bound": None,
                  "selected_minus_baseline_interval": None,
                  "selected_improvement_lower_nonnegative": False}
        if selected is not None:
            k = selected["k"]
            require(k.denominator & (k.denominator - 1) == 0
                    and k.denominator <= 1 << 48, "selected dyadic fits exact binary64")
            gap = Fraction(0) if exact_endpoint else selected["global_gap_upper_bound"]
            require(gap <= GAP_TARGET, "resolved result meets original global gap gate")
            difference = ((Fraction(0), Fraction(0)) if k == 1 else
                          interval_sub(selected["value_interval"], records[0]["value_interval"]))
            result.update(selected_k=k, selected_value_interval=selected["value_interval"],
                          selected_global_gap_upper_bound=gap,
                          selected_minus_baseline_interval=difference,
                          selected_improvement_lower_nonnegative=difference[0] >= 0)
        return result

    one = evaluate(Fraction(1), "original_endpoint_one")
    if one["derivative_interval"][0] >= 0:
        return finish("PROVED_ENDPOINT_ONE", one, 0, exact_endpoint=True)
    if one["global_gap_upper_bound"] <= GAP_TARGET:
        return finish("GAP_MET_KEEP_ORIGINAL_ONE", one, 0)
    zero = evaluate(Fraction(0), "endpoint_zero")
    if zero["derivative_interval"][1] <= 0:
        return finish("PROVED_ENDPOINT_ZERO", zero, 0, exact_endpoint=True)
    if zero["global_gap_upper_bound"] <= GAP_TARGET:
        return finish("GAP_MET_AT_ZERO", zero, 0)
    if zero["derivative_interval"][0] <= 0 or one["derivative_interval"][1] >= 0:
        return finish("UNRESOLVED_ENDPOINT_DERIVATIVE", None, 0)
    lower, upper = Fraction(0), Fraction(1)
    for step in range(1, MAX_BISECTIONS + 1):
        midpoint = (lower + upper) / 2
        record = evaluate(midpoint, "bisection")
        if record["global_gap_upper_bound"] <= GAP_TARGET:
            return finish("GLOBAL_GAP_MET", record, step, (lower, upper))
        dlo, dhi = record["derivative_interval"]
        if dlo > 0:
            lower = midpoint
        elif dhi < 0:
            upper = midpoint
        else:
            return finish("UNRESOLVED_INTERVAL_CONTAINS_ZERO", None, step, (lower, upper))
    return finish("UNRESOLVED_BISECTION_LIMIT", None, MAX_BISECTIONS, (lower, upper))
