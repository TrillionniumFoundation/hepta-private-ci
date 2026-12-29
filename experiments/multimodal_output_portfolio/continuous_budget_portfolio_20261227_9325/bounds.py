"""Exact bounds for feasible approximate rates and declared marginal errors.

The problem's coefficients are exact reference values. No error calibration,
policy training, native execution, or complete NDU bound is performed here.
"""
from fractions import Fraction as F
from allocator import value


def _vector(p, xs, label, *, nonnegative=False):
    if type(xs) is not tuple or len(xs) != len(p.marginal):
        raise ValueError(label + " must be a complete exact tuple")
    if any(type(x) is not F for x in xs):
        raise TypeError(label + " cannot contain implicit floating-point values")
    if nonnegative and any(x < 0 for x in xs):
        raise ValueError(label + " must be nonnegative")


def assess(p, rates, price):
    """Bound the same exact local optimum using any feasible primal/dual pair."""
    p.validate()
    _vector(p, rates, "rates")
    if type(price) is not F or price < 0:
        raise ValueError("An exact nonnegative resource price is required")
    if any(not F(0) <= r <= u for r, u in zip(rates, p.upper)):
        raise ValueError("The supplied rates violate a box constraint")
    used = sum((k * r for k, r in zip(p.resource, rates)), F(0))
    if used > p.budget:
        raise ValueError("The supplied rates exceed the resource budget")
    q = tuple(min(u, max(F(0), (a - price * k) / d))
              for a, d, k, u in zip(p.marginal, p.curvature, p.resource, p.upper))
    primal = value(p, rates)
    dual = price * p.budget + sum(
        ((a - price * k) * x - d * x * x / 2
         for a, d, k, x in zip(p.marginal, p.curvature, p.resource, q)), F(0))
    if dual < max(F(0), primal):
        raise ArithmeticError("Exact weak duality failed")
    lower = max(F(0), primal - p.activation_fee)
    upper = max(F(0), dual - p.activation_fee)
    return {"rates": rates, "resource_used": used, "resource_price": price,
            "box_dual_rates": q, "primal_gross_value": primal,
            "continuous_value_lower": max(F(0), primal),
            "continuous_value_upper": dual,
            "continuous_value_gap": dual - max(F(0), primal),
            "best_of_supplied_plan_and_idle_net_value": lower,
            "optimal_net_value_upper": upper,
            "net_value_gap": upper - lower,
            "input_rate_feasibility_checked": True}


def error_bounds(p, absolute_marginal_errors):
    """Conditional bounds under componentwise |A_true - A| <= errors."""
    p.validate()
    _vector(p, absolute_marginal_errors, "marginal error bounds", nonnegative=True)
    box = sum((e * u for e, u in zip(absolute_marginal_errors, p.upper)), F(0))
    budget = p.budget * max(e / k for e, k in zip(absolute_marginal_errors, p.resource))
    squared = sum((e * e / d for e, d in zip(absolute_marginal_errors, p.curvature)), F(0))
    return {"absolute_marginal_errors": absolute_marginal_errors,
            "uniform_gross_value_error_upper": min(box, budget),
            "optimal_rates_D_distance_squared_upper": squared,
            "exact_estimated_optimizer_continuous_regret_upper": squared / 2,
            "exact_estimated_optimizer_wrong_activation_regret_upper": min(box, budget),
            "requires_fixed_feasible_domain_curvature_and_activation_fee": True,
            "marginal_error_calibration_performed": False}


def robust_assess(p, rates, price, absolute_marginal_errors):
    """A feasible approximate plan with explicit, conditional error intervals.

The selected plan is used only if its guaranteed net value is positive;
otherwise idle is selected. This conservative local rule is distinct from
executing the exact optimizer of the estimated marginal values.
"""
    exact = assess(p, rates, price)
    sensitivity = error_bounds(p, absolute_marginal_errors)
    radius = sum((e * r for e, r in zip(absolute_marginal_errors, rates)), F(0))
    true_gross_lower = max(F(0), exact["primal_gross_value"] - radius)
    true_gross_upper = exact["continuous_value_upper"] + sensitivity["uniform_gross_value_error_upper"]
    guaranteed_plan = exact["primal_gross_value"] - radius - p.activation_fee
    use_plan = guaranteed_plan > 0
    guaranteed_selected = guaranteed_plan if use_plan else F(0)
    upper_net = max(F(0), true_gross_upper - p.activation_fee)
    if true_gross_lower > p.activation_fee:
        activation = "active"
    elif true_gross_upper <= p.activation_fee:
        activation = "idle"
    else:
        activation = "undetermined"
    return {"estimated_reference": exact, "error_bounds": sensitivity,
            "true_continuous_value_lower": true_gross_lower,
            "true_continuous_value_upper": true_gross_upper,
            "true_optimal_activation": activation,
            "selected_rates": rates if use_plan else tuple(F(0) for _ in rates),
            "selected_activate": use_plan, "tie_rule": "idle",
            "selected_true_net_value_lower": guaranteed_selected,
            "true_optimal_net_value_upper": upper_net,
            "selected_true_regret_upper": upper_net - guaranteed_selected,
            "requires_declared_error_bounds_to_hold": True,
            "whole_generation_or_NDU_global_optimum_claim": False}
