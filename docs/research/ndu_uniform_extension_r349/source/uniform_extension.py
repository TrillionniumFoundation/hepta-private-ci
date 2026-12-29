"""SOURCE_ONLY rational consequences of externally verified cover assumptions.

This helper does not validate a physical kernel, sample independence, a Lipschitz
bound, or state coverage. It consumes already outward finite-grid backup rows.
No sampling, root solve, model call, or import of the R349 numerical core occurs.
"""
from fractions import Fraction as F


def read_fraction(value):
    if isinstance(value, F):
        return value
    if type(value) is int:
        return F(value)
    if type(value) is not dict or set(value) != {"numerator", "denominator"}:
        raise ValueError("exact rational input required")
    numerator, denominator = value["numerator"], value["denominator"]
    if type(numerator) is not str or type(denominator) is not str:
        raise TypeError("decimal integer strings required")
    n, d = int(numerator), int(denominator)
    if str(n) != numerator or str(d) != denominator or d <= 0:
        raise ValueError("canonical rational integers")
    return F(n, d)


def wire(value):
    value = F(value)
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}


def grid_bounds(rows, action_names, *, radius, critic_lipschitz, backup_lipschitz,
                contraction, value_width, fixed_actions=None, action_gap=0,
                function_cover_radius=0):
    """Piecewise-nearest-anchor policy; ties follow sorted action identifiers.

rows[state] = {"critic": rational,
               "actions": {name: {"lower": rational, "upper": rational}}}.
STOP must be included with its valid bounds. All actions must be legal throughout
their assigned cells. Radius/Lipschitz/action-gap assumptions require independent
evidence; merely passing a number to this function does not establish them.
"""
    names = tuple(action_names)
    if not names or names != tuple(sorted(set(names))) or "STOP" not in names:
        raise ValueError("sorted complete action menu including STOP")
    if not rows or any(type(key) is not str for key in rows):
        raise ValueError("named nonempty finite state cover")
    r, lg, lb, q, width, ea, rf = map(read_fraction, (
        radius, critic_lipschitz, backup_lipschitz, contraction, value_width,
        action_gap, function_cover_radius))
    if min(r, lg, lb, ea, rf) < 0 or not 0 <= q < 1 or width <= 0:
        raise ValueError("nonnegative bounds, positive width and contraction below one")
    if fixed_actions is not None and set(fixed_actions) != set(rows):
        raise ValueError("complete already frozen baseline policy required")
    epsilon, greedy, selected_residual = F(), F(), F()
    actions, audit = {}, {}
    for state in sorted(rows):
        row = rows[state]
        if set(row) != {"critic", "actions"} or set(row["actions"]) != set(names):
            raise ValueError("complete critic/action row schema")
        value = read_fraction(row["critic"])
        if not -width <= value <= 0:
            raise ValueError("critic outside proved common box")
        bounds = {}
        for name in names:
            item = row["actions"][name]
            if set(item) != {"lower", "upper"}:
                raise ValueError("outward backup row schema")
            lo, hi = read_fraction(item["lower"]), read_fraction(item["upper"])
            if lo > hi:
                raise ValueError("unordered backup interval")
            bounds[name] = lo, hi
        selected = (max(names, key=lambda name: bounds[name][0])
                    if fixed_actions is None else fixed_actions[state])
        if selected not in bounds:
            raise ValueError("illegal or absent fixed action")
        lower, upper = max(x[0] for x in bounds.values()), max(x[1] for x in bounds.values())
        local_e = max(abs(value - lower), abs(value - upper))
        local_g = max(F(), upper - bounds[selected][0])
        local_r = max(abs(value - bounds[selected][0]), abs(value - bounds[selected][1]))
        epsilon, greedy = max(epsilon, local_e), max(greedy, local_g)
        selected_residual = max(selected_residual, local_r)
        actions[state] = selected
        audit[state] = {"selected": selected, "residual": wire(local_e),
                        "greedy": wire(local_g), "policy_residual": wire(local_r)}
    spatial_residual = (lg + lb) * r
    full_e = epsilon + spatial_residual + ea + (1 + q) * rf
    full_g = greedy + 2 * lb * r + ea + 2 * q * rf
    full_r = selected_residual + spatial_residual + (1 + q) * rf
    original_c8 = 2 * q * full_e / (1 - q) ** 2 + full_g / (1 - q)
    c9 = full_r / (1 - q)
    direct = (full_e + full_r) / (1 - q)
    return {"scope": "bound arithmetic conditional on externally proved uniform premises",
            "actions_on_cells": actions, "grid_rows": audit,
            "grid_residual": wire(epsilon), "grid_greedy": wire(greedy),
            "grid_policy_residual": wire(selected_residual),
            "uniform_residual": wire(full_e), "uniform_greedy": wire(full_g),
            "uniform_policy_residual": wire(full_r), "original_C8": wire(original_c8),
            "original_C9": wire(c9), "direct_residual_diagnostic": wire(direct),
            "minimum_of_two_proved_bounds": wire(min(original_c8, direct)),
            "physical_or_statistical_premises_validated_by_this_helper": False}


def c10_lower(candidate_root, candidate_residual, candidate_q,
              baseline_root, baseline_residual, baseline_q):
    """Same task/root/unit/clock and both selected-policy bounds are prerequisites."""
    vc, rc, qc, vb, rb, qb = map(read_fraction, (candidate_root, candidate_residual,
        candidate_q, baseline_root, baseline_residual, baseline_q))
    if min(rc, rb) < 0 or not 0 <= qc < 1 or not 0 <= qb < 1:
        raise ValueError("C9 errors or contraction domain")
    return wire(vc - rc / (1 - qc) - vb - rb / (1 - qb))
