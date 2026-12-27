"""Paired root-entropic candidate screen for a frozen finite policy menu.

This computes an F64 point screen, not execution permission. The simultaneous
Hoeffding interpretation requires independent validation units, an incumbent and
all candidates frozen before validation, and a valid common NET-payoff range.
Historical reanalysis does not satisfy a new independent-validation claim.
"""

import math


def compare_frozen_moment_candidates(
    incumbent,
    candidates,
    *,
    eta,
    payoff_lower,
    payoff_upper,
    alpha=0.05,
    comparison_count=None,
):
    """Compare per-input conditional moments E[exp(-eta * (NET - lower))].

    Rows are independent validation units, not generation branches from the
    same input. Candidate vectors use the identical row order as the incumbent.
    ``comparison_count`` must cover every frozen candidate/checkpoint/check time
    considered in the same family; it may exceed the candidates in this call.

    The analytic bound is valid in exact arithmetic. Returned F64 values have
    no directed rounding enclosure. Estimated/modelled moments also require
    their own error analysis before making claims about real task outcomes.
    """
    eta, lower, upper, alpha = map(float, (eta, payoff_lower, payoff_upper, alpha))
    if not all(math.isfinite(x) for x in (eta, lower, upper, alpha)):
        raise ValueError("Nonfinite parameter")
    if eta <= 0 or upper < lower or not 0 < alpha < 1:
        raise ValueError("Invalid risk, payoff range or error level")
    span = eta * (upper - lower)
    if not math.isfinite(span) or math.exp(-span) == 0:
        raise ValueError("Exponential range is not representable")
    low_moment = math.exp(-span)
    diameter = -math.expm1(-span)
    baseline = tuple(float(x) for x in incumbent)
    menu = [tuple(float(x) for x in row) for row in candidates]
    if not baseline or not menu:
        raise ValueError("Empty validation set or candidate menu")
    n, count = len(baseline), len(menu)
    total = count if comparison_count is None else comparison_count
    if type(total) is not int or total < count:
        raise ValueError("Comparison count does not cover this candidate menu")
    for row in [baseline, *menu]:
        if len(row) != n:
            raise ValueError("Unpaired validation rows")
        if any(not math.isfinite(x) or not low_moment <= x <= 1.0 for x in row):
            raise ValueError("Moment outside the declared NET-payoff range")
    radius = diameter * math.sqrt(2 * (math.log(total) - math.log(alpha)) / n)
    baseline_mean = math.fsum(baseline) / n
    baseline_ce = lower - math.log(baseline_mean) / eta
    rows = []
    for index, moments in enumerate(menu):
        difference = math.fsum(x - y for x, y in zip(moments, baseline, strict=True)) / n
        upper_difference = difference + radius
        mean = math.fsum(moments) / n
        ce = lower - math.log(mean) / eta
        rows.append({
            "index": index,
            "mean_normalized_moment": mean,
            "mean_paired_moment_difference": difference,
            "one_sided_upper_moment_difference": upper_difference,
            "empirical_root_ce": ce,
            "empirical_root_ce_improvement": ce - baseline_ce,
            "passes_f64_screen": upper_difference < 0,
        })
    eligible = [row for row in rows if row["passes_f64_screen"]]
    selected = min(eligible, key=lambda row: row["mean_normalized_moment"]) if eligible else None
    return {
        "schema": "hepta.ndu.paired-entropic-screen.v1",
        "sample_count": n,
        "candidate_count": count,
        "simultaneous_comparison_count": total,
        "eta": eta,
        "payoff_lower": lower,
        "payoff_upper": upper,
        "alpha": alpha,
        "moment_interval_width": diameter,
        "one_sided_radius": radius,
        "incumbent_empirical_root_ce": baseline_ce,
        "candidates": rows,
        "selected_index": None if selected is None else selected["index"],
        "selection": "incumbent" if selected is None else "candidate",
        "selection_rule": "lowest empirical exponential moment among passing candidates; first tie",
        "arithmetic": "F64 point; no directed numerical error enclosure",
        "grants_execution_authority": False,
    }
