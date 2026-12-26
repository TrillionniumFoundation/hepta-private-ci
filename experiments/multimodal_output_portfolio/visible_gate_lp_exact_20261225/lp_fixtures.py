"""Fixed synthetic exact inputs; no model, retained data, RNG or fitted coefficient."""
from fractions import Fraction as F
from lp_contracts import SCHEMA


def pair(value):
    value = F(value)
    return [value.numerator, value.denominator]


def action(ndu, external, work):
    return {"ndu": pair(ndu), "external": pair(external), "max_work": work}


def row(index, weight, stop=None, query=None, visible=None):
    actions = {}
    if stop is not None:
        actions["stop"] = action(*stop)
    if query is not None:
        actions["query"] = action(*query)
    return {"id": "row"+str(index), "weight": pair(weight),
            "visible": [pair(x) for x in ([index] if visible is None else visible)],
            "actions": actions}


def problem(rows, budget, cap=40):
    return {"schema": SCHEMA, "cap": cap, "budget": pair(budget), "contexts": rows,
            "identities": {"generator": "synthetic_fixed_parameters_no_model",
                "law": "declared_exact_complete_action_moments",
                "fees": "all_action_costs_already_in_supplied_moments",
                "preference_clock": "single_root_gate_of_two_complete_continuations",
                "visible_features": "exact_public_tuple_equality",
                "budget_contract": "explicit_positive_exact_external_moment_cap"}}


def small_cases():
    half, third, quarter = F(1, 2), F(1, 3), F(1, 4)
    forced = [row(0, half, (2, 1, 19)), row(1, half, query=(3, 2, 37))]
    cases = [
        ("forced_only_feasible", problem(forced, 2)),
        ("forced_only_infeasible", problem(forced, 1)),
        ("positive_b_fraction", problem([row(0, 1, (2, 1, 20), (1, 2, 37))], F(3, 2))),
        ("negative_b_fraction", problem([row(0, 1, (1, 2, 20), (2, 1, 37))], F(3, 2))),
        ("all_b_zero", problem([row(0, third, (2, 1, 20), (1, 1, 37)),
            row(1, third, (2, 1, 20), (2, 1, 37)),
            row(2, third, (1, 1, 20), (2, 1, 37))], 1)),
        ("equal_ratio_tie", problem([row(0, half, (3, 1, 20), (1, 2, 37)),
            row(1, half, (3, 1, 20), (1, 2, 37))], F(5, 4))),
        ("mixed_signs_zero_and_forced", problem([
            row(0, quarter, (3, 2, 20), (2, 3, 37)),
            row(1, quarter, (2, 3, 20), (3, 2, 37)),
            row(2, quarter, (3, 2, 20), (1, 2, 37)),
            row(3, quarter, query=(2, 4, 37))], F(21, 8))),
        ("at_external_minimum", problem([row(0, half, (3, 2, 20), (2, 3, 37)),
            row(1, half, (2, 3, 20), (3, 2, 37))], 2)),
        ("inactive_budget", problem([row(0, half, (2, 1, 20), (1, 2, 37)),
            row(1, half, (2, 1, 20), (1, 2, 37))], 3)),
        ("same_visible_tuple_pooled", problem([
            row(0, third, (4, 1, 20), (1, 3, 37), visible=[7]),
            row(2, third, stop=(2, 1, 19), visible=[9]),
            row(1, third, (1, 2, 20), (2, 1, 37), visible=[7])], F(3, 2))),
        ("exact_cumulative_boundary", problem([
            row(0, half, (4, 1, 20), (1, 2, 37)),
            row(1, half, (3, 1, 20), (1, 2, 37))], F(3, 2))),
        ("rare_positive_gate_keeps_work_support", problem([
            row(0, 1, (2, 1, 0), (1, 2, 40), visible=[])], 1+F(1, 2**128))),
        ("same_feature_incompatible_forced_actions", problem([
            row(0, half, stop=(2, 1, 19), visible=[0]),
            row(1, half, query=(2, 1, 37), visible=[0])], 2)),
        ("hard_cap_removes_all_actions", problem([
            row(0, 1, (2, 1, 41), (1, 2, 42))], 2))]
    # Same exact zero feature despite a different literal denominator.
    cases[12][1]["contexts"][1]["visible"] = [[0, 7]]
    return cases


def large_case():
    rows, expected_q, budget = [], [], F(0)
    for i in range(128):
        b = 1 if i % 2 == 0 else -1
        q = F(0) if i < 43 else (F(1, 3) if i == 43 else F(1))
        reduced = 1 if i < 43 else (0 if i == 43 else -1)
        a = reduced-2*b
        rows.append(row(i, F(1, 128), (4, 3, 20), (4+a, 3+b, 37)))
        budget += F(1, 128)*(3+b*q)
        expected_q.append(q)
    return problem(rows, budget), {"query_probabilities": expected_q,
        "multiplier": F(2), "fractional_group": 43,
        "budget": F(1151, 384), "minimum_A": F(643, 192),
        "construction": "a_i+2*b_i equals +1,0,-1 before prior weighting"}
