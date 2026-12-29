"""Source-only Fraction formulas for an explicitly NEW absorbing-jump model.

No solver, risk, exponential, ODE, model, media, or target function is imported.
Oracle enclosures and feasible-control witnesses remain external obligations.
The module has not been imported or executed in this source-only delivery.
"""
from fractions import Fraction as F

SCHEMA = "ndu.absorbing-poisson.bounds.v1"
MAX_BITS = 4096
MAX_STEPS = 4096


def _q(value, name):
    if type(value) is not F:
        raise TypeError(name + ": exact Fraction required")
    if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > MAX_BITS:
        raise ValueError(name + ": formula input word bound")
    return value


def _nn(value, name):
    value = _q(value, name)
    if value < 0:
        raise ValueError(name + ": nonnegative required")
    return value


def _pair(value, name):
    if type(value) is not tuple or len(value) != 2:
        raise TypeError(name + ": exact ordered pair required")
    lo, hi = (_q(value[0], name + ".lo"), _q(value[1], name + ".hi"))
    if lo > hi:
        raise ValueError(name + ": reversed interval")
    return lo, hi


def _constants(box, rate_sum_cap, quadratic_cost_cap, rho, kappa, scale):
    lo, hi = box
    diameter = hi - lo
    magnitude = max(abs(lo), abs(hi))
    lipschitz = rate_sum_cap * (1 + 2 * scale * diameter) + rho + 3 * kappa * magnitude**2
    velocity = (rate_sum_cap * diameter + quadratic_cost_cap + scale
                + rho * magnitude + kappa * magnitude**3)
    return {
        "box": box, "diameter": diameter, "magnitude": magnitude,
        "K": lipschitz, "M_H": velocity, "rho": rho,
        "child_monotonicity_margin": 1 - 2 * scale * diameter,
        "child_monotonicity_sufficient_gate": 2 * scale * diameter <= 1,
        "risk_energy_cap": rate_sum_cap * diameter**2,
        "old_strict_risk_energy_scale_gate": scale <= 1 and rate_sum_cap * diameter**2 <= 1024,
        "old_QP_marginal_256_bit_admission_is_separate": True,
    }


def build_contract(*, payoffs, weights, stop, rate_caps, resource_k, budget,
                   rate_quadratic, rho, kappa, scale, horizon, common_fee):
    """Derive prior bounds, not actual values or actual control decisions.

    Numerical scope is <=4 modes and exactly two saved outcomes per mode.
    These restrictions match the proposed adapter; the theorem is more general.
    Compact C is exactly nonnegative box + the one explicit budget constraint.
    """
    names = (payoffs, weights, rate_caps, resource_k, rate_quadratic)
    if any(type(x) is not tuple for x in names):
        raise TypeError("immutable tuple parameter blocks required")
    n = len(payoffs)
    if not 1 <= n <= 4 or any(len(x) != n for x in names):
        raise ValueError("one to four same-layout modes")
    stop = _q(stop, "stop")
    common_fee = _nn(common_fee, "outside_common_fee")
    rho, kappa, scale, horizon, budget = (
        _nn(rho, "rho"), _nn(kappa, "kappa"), _nn(scale, "risk_scale"),
        _nn(horizon, "horizon"), _nn(budget, "budget"))
    flat = []
    for m, (g, w) in enumerate(zip(payoffs, weights, strict=True)):
        if type(g) is not tuple or len(g) != 2 or type(w) is not tuple or len(w) != 2:
            raise ValueError("exact two-atom payoff/law layout")
        for j in range(2):
            flat.append(_q(g[j], "payoff"))
            _nn(w[j], "normalized_weight")
        if sum(w, F()) != 1:
            raise ValueError("same exact normalized conditional law")
        _nn(rate_caps[m], "rate_cap")
        _nn(rate_quadratic[m], "new_quadratic_rate_cost")
        if _q(resource_k[m], "resource_k") <= 0:
            raise ValueError("positive one-budget coefficients")
    effective_caps = tuple(min(cap, budget / k) for cap, k in zip(rate_caps, resource_k, strict=True))
    rate_sum_cap = sum(effective_caps, F())
    if any(effective_caps):
        rate_sum_cap = min(rate_sum_cap, budget * max(
            1 / k for k, cap in zip(resource_k, effective_caps, strict=True) if cap > 0))
    quadratic_cost_cap = sum(
        (d * cap**2 / 2 for d, cap in zip(rate_quadratic, effective_caps, strict=True)), F())
    lo = min((F(), stop, *flat))
    hi = max((F(), stop, *flat))
    all_lo = lo - horizon * (scale + quadratic_cost_cap)
    optimal = _constants((lo, hi), rate_sum_cap, quadratic_cost_cap, rho, kappa, scale)
    all_policy = _constants((all_lo, hi), rate_sum_cap, quadratic_cost_cap, rho, kappa, scale)
    return {
        "schema": SCHEMA, "payoffs": payoffs, "weights": weights, "stop": stop,
        "horizon": horizon, "rho": rho, "kappa": kappa, "risk_scale": scale,
        "common_fee_outside_driver": common_fee,
        "rate_caps": rate_caps, "effective_caps": effective_caps,
        "resource_k": resource_k, "budget": budget, "rate_quadratic": rate_quadratic,
        "rate_sum_cap": rate_sum_cap, "quadratic_cost_cap": quadratic_cost_cap,
        "optimal": optimal, "all_policy": all_policy,
        "all_policy_lower_curve": {"intercept": lo, "slope": -(scale + quadratic_cost_cap)},
        "old_QP_positive_d_gate": all(d > 0 for d in rate_quadratic),
        "payoff_coordinate": "caller-declared internal terminal utility; common outside",
        "instantaneous_budget_only": True,
        "extra_information_or_remaining_budget_state_covered": False,
        "actual_solver_or_model_calls": 0,
    }


def fixed_schedule(contract, steps):
    """Only a predeclared uniform schedule; no automatic step refinement."""
    if contract.get("schema") != SCHEMA or type(steps) is not int or not 1 <= steps <= MAX_STEPS:
        raise ValueError("fixed registered step count and exact contract")
    stats = contract["optimal"]
    if stats["child_monotonicity_sufficient_gate"] is not True:
        raise ValueError("optimal-domain monotonicity gate not established")
    step = contract["horizon"] / steps
    if step * stats["K"] > 1:
        raise ValueError("fixed Euler step fails h*K<=1; no automatic refinement")
    return {
        "steps": steps, "step": step,
        "times": tuple(j * step for j in range(steps + 1)),
        "remaining_time_not_calendar_time": True,
        "interval_solver_endpoint_calls_max": 2 * steps,
        "policy_centre_solves_if_requested_max": steps,
        "calls_are_future_design_limits_not_actual": True,
        "retained_return_required_before_next_step": True,
    }


def moments_at(contract, value):
    """Exact NEW a/v at one value. It is not a native C0 or hard-score call."""
    if contract.get("schema") != SCHEMA:
        raise ValueError("source-versioned contract")
    value = _q(value, "internal_utility")
    lo, hi = contract["all_policy"]["box"]
    if not lo <= value <= hi:
        raise ValueError("value outside predeclared common finite-horizon domain")
    a, v = [], []
    for g, w in zip(contract["payoffs"], contract["weights"], strict=True):
        a.append(sum((weight * (outcome - value) for outcome, weight in zip(g, w, strict=True)), F()))
        v.append(sum((weight * (outcome - value)**2 for outcome, weight in zip(g, w, strict=True)), F()))
    return {
        "u": value, "a": tuple(a), "v": tuple(v),
        "v_is_uncentered_second_moment_not_variance": True,
        "external_common_fee": contract["common_fee_outside_driver"],
        "dissipation": contract["rho"] * value + contract["kappa"] * value**3,
        "old_solver_256_bit_marginal_and_risk_domains_not_bypassed": True,
    }


def h_from_solver(contract, value, objective_bounds, feasible_objective_lower):
    """Combine true upstream J bounds and the selected feasible witness.

    The truth of the supplied bounds/feasibility cannot be inferred from
    their hash or shape. The caller must retain and admit the complete solver.
    """
    if contract.get("schema") != SCHEMA:
        raise ValueError("source-versioned contract")
    value = _q(value, "u")
    domain_lo, domain_hi = contract["all_policy"]["box"]
    if not domain_lo <= value <= domain_hi:
        raise ValueError("solver point outside declared common finite-horizon domain")
    jlo, jhi = _pair(objective_bounds, "global_J_bounds")
    chosen_lower = _q(feasible_objective_lower, "chosen_feasible_objective_lower")
    if chosen_lower > jhi:
        raise ValueError("chosen lower exceeds global upper")
    term = contract["rho"] * value + contract["kappa"] * value**3
    return {
        "at": value, "J_bounds": objective_bounds,
        "feasible_J_lower": chosen_lower, "H_bounds": (jlo - term, jhi - term),
        "chosen_h_lower": chosen_lower - term,
        "chosen_policy_gap_upper": jhi - chosen_lower,
        "conditional_on_supplied_enclosures_and_feasibility": True,
        "common_fee_deducted_here": False,
    }


def interval_euler_step(contract, current, step, left_H, right_H):
    """One exact-rational envelope operation, not an ODE execution loop."""
    if contract.get("schema") != SCHEMA:
        raise ValueError("source-versioned contract")
    lo, hi = _pair(current, "current")
    h = _nn(step, "fixed_step")
    stats = contract["optimal"]
    domain_lo, domain_hi = stats["box"]
    K, speed, rho = stats["K"], stats["M_H"], stats["rho"]
    if not domain_lo <= lo <= hi <= domain_hi:
        raise ValueError("current enclosure must lie inside proved optimal box")
    if stats["child_monotonicity_sufficient_gate"] is not True or h * K > 1:
        raise ValueError("proved monotone Euler gate required")
    if type(left_H) is not dict or type(right_H) is not dict:
        raise TypeError("complete endpoint returns")
    if left_H["at"] != lo or right_H["at"] != hi:
        raise ValueError("oracle endpoint mismatch; no cross-node reuse")
    ll, lu = _pair(left_H["H_bounds"], "left_H")
    rl, ru = _pair(right_H["H_bounds"], "right_H")
    if ll < -speed or lu > speed or rl < -speed or ru > speed:
        # Valid loose enclosures should first be explicitly intersected with
        # the proven analytic domain, with both originals retained.
        raise ValueError("explicit analytic H range intersection required")
    width = hi - lo
    if rl > lu - rho * width or ru < ll - K * width:
        raise ValueError("endpoint bounds incompatible with proven secant bounds")
    truncation = K * speed * h**2 / 2
    raw = (lo + h * ll - truncation, hi + h * ru + truncation)
    bounded = (max(domain_lo, raw[0]), min(domain_hi, raw[1]))
    if raw[0] > raw[1] or bounded[0] > bounded[1]:
        raise ValueError("empty actual enclosure; no silent clipping")
    width_upper = ((1 - rho * h) * width
                   + h * ((lu - ll) + (ru - rl)) + 2 * truncation)
    if bounded[1] - bounded[0] > width_upper:
        raise ArithmeticError("exact width propagation identity")
    return {
        "current": current, "step": h, "left_H_original": left_H,
        "right_H_original": right_H, "local_flow_remainder": truncation,
        "raw_next": raw, "next": bounded, "proved_invariant_box": stats["box"],
        "width_upper": width_upper, "euler_sensitivity": 1 - rho * h,
        "conditional_on_supplied_enclosures": True,
        "intersection_is_with_proved_box_not_empirical_clipping": True,
        "actual_risk_QP_ODE_calls": 0,
    }


def point_error_step(contract, error, step, oracle_error):
    stats = contract["optimal"]
    E, h, eps = _nn(error, "value_error"), _nn(step, "step"), _nn(oracle_error, "oracle_error")
    K, speed, rho = stats["K"], stats["M_H"], stats["rho"]
    if stats["child_monotonicity_sufficient_gate"] is not True or h * K > 1:
        raise ValueError("fixed optimal-domain Euler gate")
    remainder = K * speed * h**2 / 2
    return {
        "input_error": E, "oracle_error": eps, "step": h,
        "local_flow_remainder": remainder,
        "next_error_upper": (1 - rho * h) * E + h * eps + remainder,
        "conditional_on_point_update_and_common_domain": True,
        "post_fee_error_multiplier": F(1),
    }


def held_policy_loss_step(contract, loss, anchor_error, step, local_gap, *, mode):
    """A real-policy loss bound, conditional on the declared constant-rate hold.

    It uses the all-policy box, not the smaller optimal box. Do not switch mode
    after observing a gate failure; the caller's protocol fixes it in advance.
    """
    D = _nn(loss, "prior_policy_loss_upper")
    E = _nn(anchor_error, "optimal_value_to_anchor_error")
    h = _nn(step, "step")
    gap = _nn(local_gap, "chosen_feasible_control_gap_upper")
    stats = contract["all_policy"]
    K, rho = stats["K"], stats["rho"]
    speed = contract["optimal"]["M_H"]
    if mode == "dissipative":
        if stats["child_monotonicity_sufficient_gate"] is not True:
            raise ValueError("all-policy common-domain child gate required")
        transfer = K - rho
        if transfer < 0:
            raise ArithmeticError("invalid derivative range")
        next_loss = D / (1 + rho * h) + h * (gap + transfer * E) + transfer * speed * h**2 / 2
        sensitivity = 1 / (1 + rho * h)
    elif mode == "lipschitz":
        if h * K >= 1:
            raise ValueError("growth-mode fixed step requires h*K<1")
        transfer = 2 * K
        next_loss = (D + h * (gap + transfer * E) + K * speed * h**2) / (1 - K * h)
        sensitivity = 1 / (1 - K * h)
    else:
        raise ValueError("predeclared dissipative or lipschitz mode only")
    return {
        "mode": mode, "prior_loss_upper": D, "anchor_error": E,
        "step": h, "local_gap_upper": gap, "gap_transfer_lipschitz": transfer,
        "optimal_path_speed_bound": speed,
        "policy_common_box": stats["box"], "next_loss_upper": next_loss,
        "prior_loss_multiplier": sensitivity,
        "bound_is_for_real_piecewise_constant_policy": True,
        "feasible_witness_held_on_the_whole_time_cell_required": True,
        "conditional_on_enclosures_feasibility_and_schedule": True,
        "common_exact_outside_fee_cancels_only_for_same_fee_comparison": True,
    }


def subtract_outside_fee(value_interval, fee_interval):
    lo, hi = _pair(value_interval, "value_interval")
    flo, fhi = _pair(fee_interval, "fee_interval")
    return {
        "internal_value": value_interval, "outside_fee": fee_interval,
        "external_value": (lo - fhi, hi - flo),
        "fee_error_coefficient": F(1),
        "dissipative_driver_not_recentered": True,
    }

