"""Local, finite-loop, selected-root, and conditional IFT directional qualification."""
import numpy as np
import solver_kernel as kernel
from solver_problem import TerminalProblem, WorkPlan
from finite_solver import solve, cotangent, settle_emit
from solver_adjoint import finite_pullback, stationary_output_linearization
from finite_qualification_support import fixture, source_id, direction, replace, check


def run_checks():
    rng = np.random.default_rng(202612282)
    problem, initial, plan = fixture()
    rows = []
    value_bar = rng.normal(size=(2, 3))
    mean_bar = rng.normal(size=(2, 3, 4))
    cache = kernel.evaluate(problem, initial)
    local = kernel.pullback(cache, value_bar, mean_bar)
    for group in ("point", "law_logits", "support", "coefficients"):
        bar = getattr(local, group)
        for index in range(3):
            d = direction(rng, bar.shape)
            def score(h, group=group, d=d):
                p = problem if group == "point" else replace(problem, group, d, h)
                j = initial+h*d if group == "point" else initial
                e = kernel.evaluate(p, j)
                return float(np.sum(e.value*value_bar)+np.sum(e.target_mean*mean_bar))
            check(rows, f"local_{group}_{index}", float(np.sum(bar*d)), score)
    result = solve(problem, plan, initial)
    output_bar = rng.normal(size=initial.shape)
    finite = finite_pullback(result, cotangent(result, value_bar, output_bar))
    for group in ("initial", "law_logits", "support", "coefficients"):
        bar = getattr(finite, group)
        for index in range(3):
            d = direction(rng, bar.shape)
            def score(h, group=group, d=d):
                p = problem if group == "initial" else replace(problem, group, d, h)
                j = initial+h*d if group == "initial" else initial
                e = solve(p, plan, j).final
                return float(np.sum(e.value*value_bar)+np.sum(e.point*output_bar))
            check(rows, f"finite_{group}_{index}", float(np.sum(bar*d)), score)
    settled = settle_emit(result, np.array([.003, .005]))
    selected = finite_pullback(result, settled.cotangent)
    if np.any(result.selection_gap <= .01):
        raise AssertionError("The fixed directional fixture has insufficient token-choice margin")
    for group in ("initial", "law_logits", "support", "coefficients"):
        bar = getattr(selected, group)
        for index in range(2):
            d = direction(rng, bar.shape)
            def score(h, group=group, d=d):
                p = problem if group == "initial" else replace(problem, group, d, h)
                j = initial+h*d if group == "initial" else initial
                e = solve(p, plan, j)
                if not np.array_equal(e.selected, result.selected):
                    raise AssertionError("A central direction crossed a selected candidate boundary")
                return settle_emit(e, np.array([.003, .005])).root_loss
            check(rows, f"selected_root_{group}_{index}", float(np.sum(bar*d)), score)
    p = TerminalProblem(np.array([[.5, .5]]), np.array([[[.2, .8], [.8, .2]]]),
                        np.full((1, 1, 2), .5), np.full(2, 1/128), ("single",),
                        source_id("symmetric-input"), source_id("symmetric-law"))
    stationary = np.full((1, 1, 2), .5)
    terminal_bar = np.array([[[.3, -.2]]])
    implicit = stationary_output_linearization(p, stationary, terminal_bar)
    stationary_plan = WorkPlan(40, 100000, (0,), price_per_unit=0)
    for group in ("law_logits", "support", "coefficients"):
        bar = getattr(implicit, group)
        for index in range(2):
            d = direction(rng, bar.shape)
            def score(h, group=group, d=d):
                e = solve(replace(p, group, d, h), stationary_plan, stationary)
                if np.max(e.residual_squared) > 1e-25:
                    raise AssertionError("Numerical stationary comparator did not converge")
                return float(np.sum(e.final.point*terminal_bar))
            check(rows, f"conditional_IFT_{group}_{index}", float(np.sum(bar*d)), score)
    wrong_initial = kernel.pullback(result.final, value_bar, np.zeros_like(initial)).point+output_bar
    omitted_iterations = float(np.linalg.norm(finite.initial-wrong_initial))
    if omitted_iterations <= 1e-5:
        raise AssertionError("Fixture failed to expose omitted finite-loop derivatives")
    nonstationary = np.full((1, 1, 2), .3)
    zero = solve(p, WorkPlan(0, 1000, (0,), price_per_unit=0), nonstationary)
    actual = finite_pullback(zero, cotangent(zero, np.zeros((1, 1)), terminal_bar))
    wrong = stationary_output_linearization(p, nonstationary, terminal_bar)
    wrong_implicit = float(np.linalg.norm(wrong.law_logits-actual.law_logits))
    if np.any(actual.law_logits != 0) or wrong_implicit <= 1e-4 or wrong.exact_stationary_point_certified:
        raise AssertionError("Nonstationary implicit substitution negative control failed")
    if len(rows) != 76:
        raise AssertionError("Directional comparison accounting mismatch")
    return {"comparisons": rows, "local_comparisons": 24, "finite_loop_comparisons": 24,
            "selected_root_comparisons": 16, "conditional_IFT_comparisons": 12,
            "negative_omitted_finite_loop_initial_norm": omitted_iterations,
            "negative_IFT_at_nonstationary_point_law_norm": wrong_implicit,
            "stationary_linearization_is_not_an_IEEE_certificate": True}, result, selected
