"""Fixed-generator, terminal-entropic continuous constrained LP runtime.

Endpoint rational LP optima enclose, but do not equal, the transcendental optimum.
All neural realizability and count16 feasibility claims remain explicitly separate.
"""
from fractions import Fraction as F
from a16_model_types import Constraints, ProposalFiniteModel, digest, need
from a16_solver import coefficient_intervals, ce_bounds
from a16_occupation_lp import occupation_lp, verify_dual_lower
from exact_simplex import Limits, solve
from floor_elimination import reduce_floor_problem
from lp_policy import original_policy
from lp_flow import expand_paths
from lp_witness import (dense_problem, reconstruct_policy, check_original_witness)

def moment_from_flow(flow, coefficients):
    values = {key: (lo, hi) for key, lo, hi in coefficients}
    mass = dict(flow["terminal_mass"])
    need(set(values) == set(mass) and sum(mass.values(), F(0)) == 1, "Full unit terminal law")
    low = sum((mass[k] * values[k][0] for k in mass), F(0))
    high = sum((mass[k] * values[k][1] for k in mass), F(0))
    epsilon = max(hi - lo for lo, hi in values.values())
    need(F(1, 8) <= low <= high <= 1 and high - low <= epsilon,
         "Terminal unit flow gives epsilon, not horizon times epsilon")
    return {"lower": low, "upper": high, "coefficient_width": epsilon,
            "unit_terminal_width_verified": True}

def solve_model(model, constraints, modules, *, expected_model_identity,
                limits=None, max_paths=65536, capture=None):
    need(type(model) is ProposalFiniteModel and type(constraints) is Constraints
         and digest(expected_model_identity) and model.identity == expected_model_identity,
         "Externally fixed exact model and explicit global constraints")
    need(type(modules) is dict, "One admitted module universe")
    modules["lp_sources"].postcheck(modules)
    limits = Limits() if limits is None else limits
    need(type(limits) is Limits, "Exact immutable predeclared solver limits")
    retention_callback_supplied = capture is not None
    if capture is None:
        capture = lambda _name, _value: None
    need(callable(capture), "Explicit retention callback")
    capture("model", model)
    baseline = expand_paths(model, original_policy(model), max_paths)
    need(baseline["terminal_mass"] == tuple(sorted(model.original_projection)),
         "Saved original law equals independent full-path baseline")
    capture("baseline", baseline)
    coefficients = coefficient_intervals(model, modules)
    lp = occupation_lp(model, constraints, coefficients)
    capture("typed_lp", lp)
    baseline_moment = moment_from_flow(baseline, coefficients)
    baseline_ce = ce_bounds(baseline_moment["lower"], baseline_moment["upper"], modules["interval"])
    endpoints = {}
    for endpoint in ("lower", "upper"):
        problem = dense_problem(lp, endpoint)
        reduction = reduce_floor_problem(problem, lp.variables, lp.row_names)
        capture(endpoint + "_reduction", reduction)
        raw = solve(reduction.reduced, limits)
        capture(endpoint + "_solver_original", raw)
        lifted = reduction.lift_result(raw)
        capture(endpoint + "_lift", lifted)
        check = check_original_witness(lp, endpoint, lifted)
        record = {"status": raw["status"], "original": raw, "lift": lifted, "check": check}
        if raw["status"] == "optimal":
            reconstruction = reconstruct_policy(model, lp, lifted["original_result"]["primal"],
                                                modules, max_paths)
            moment = moment_from_flow(reconstruction["flow"], coefficients)
            objective = moment[endpoint]
            need(objective == raw["objective"], "Full terminal law equals original LP objective")
            reconstruction["moment"] = moment
            reconstruction["ce_interval"] = ce_bounds(moment["lower"], moment["upper"], modules["interval"])
            capture(endpoint + "_continuous_policy", reconstruction)
            record["reconstruction"] = reconstruction
        endpoints[endpoint] = record
    statuses = tuple(endpoints[k]["status"] for k in ("lower", "upper"))
    need(not ("infeasible" in statuses and "optimal" in statuses),
         "Same feasible set cannot have contradictory independently verified witnesses")
    summary = {"schema": "a16-continuous-constrained-LP-result-v1",
               "model_identity": model.identity, "constraints": constraints, "limits": limits,
               "baseline_metrics": baseline["metrics"], "baseline_ce_interval": baseline_ce,
               "endpoint_statuses": statuses, "retention_callback_supplied": retention_callback_supplied,
               "eta": F(1), "reward_shift": F(1),
               "reward_includes_full_terminal_fee_once": True,
               "phase_compute_in_fee": False, "count16_or_shared_neural_optimum_claimed": False,
               "full_recursive_NDU_solved": False, "coefficient_width": baseline_moment["coefficient_width"]}
    if "infeasible" in statuses:
        summary.update(status="infeasible", proof_available=True,
                       feasibility_class="continuous public histories with 1/16 floors",
                       count16_and_shared_neural_subclasses_also_infeasible=True)
    else:
        feasible = next((endpoints[k] for k in ("upper", "lower")
                         if endpoints[k]["status"] == "optimal"), None)
        summary.update(status="continuous_optimum_enclosed" if statuses == ("optimal", "optimal")
                       else "resource_limit", proof_available=False,
                       solver_resource_limit_is_not_optimality=True)
        if feasible is not None:
            chosen = feasible["reconstruction"]
            upper = chosen["moment"]["upper"]
            minimum_leaf = min(lo for _, lo, _ in coefficients)
            dual_bound = None
            if endpoints["lower"]["status"] == "optimal":
                dual = endpoints["lower"]["lift"]["original_result"]["dual"]
                dual_bound = verify_dual_lower(lp, dual)["shifted_moment_lower"]
            lower = max(minimum_leaf, dual_bound) if dual_bound is not None else minimum_leaf
            need(F(1, 8) <= lower <= upper <= 1, "Positive proven lower and feasible upper moment")
            interval = modules["interval"]
            optimum_ce = ce_bounds(lower, upper, interval)
            regret_upper = interval.negative_log(lower)[1] - interval.negative_log(upper)[0]
            need(regret_upper >= 0, "Outward nonnegative candidate regret upper bound")
            summary.update(certified_bounds_available=True,
                           moment_lower=lower, moment_upper=upper, lower_dual=dual_bound,
                           positive_minimum_leaf=minimum_leaf, optimum_ce_interval=optimum_ce,
                           feasible_policy_ce_interval=chosen["ce_interval"],
                           regret_upper=regret_upper, feasible_policy=chosen["policy"],
                           feasible_policy_metrics=chosen["flow"]["metrics"],
                           all_rows_on_count16_grid=chosen["all_rows_on_count16_grid"])
            if statuses == ("optimal", "optimal"):
                gap = endpoints["upper"]["original"]["objective"] - endpoints["lower"]["original"]["objective"]
                need(F(0) <= gap <= summary["coefficient_width"],
                     "Exact two-optimum interval gap at most maximum terminal coefficient width")
                summary.update(proof_available=True, endpoint_optimum_gap=gap)
        else:
            summary["certified_bounds_available"] = False
    capture("result", summary)
    modules["lp_sources"].postcheck(modules)
    return {"summary": summary, "typed_lp": lp, "endpoints": endpoints, "baseline": baseline}
