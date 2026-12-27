"""Strict local endpoint or centre oracle, with full original backend returns.

The unchanged 33-energy-cover solver receives new exact a(u),v(u) for every
distinct point.  Only equal values within one predeclared time cell share a
complete oracle return; no old anchor solve is substituted for a new point.
"""
from fractions import Fraction as F
import jump_model
import rate_solve
from vendor import poisson_bounds as bounds
from fh_profile import PROFILE, OPTIMAL_BOX, bit_size
import fh_enclosures as enclosures


def representative_model(contract, anchor, moments, point_id, contract_return, moments_return):
    value = moments["u"]
    if contract.get("expanded_domain_profile") != PROFILE or not OPTIMAL_BOX[0] <= value <= OPTIMAL_BOX[1]:
        raise ValueError("New admitted finite-horizon optimal-domain point")
    a, v = moments["a"], moments["v"]
    if type(a) is not tuple or type(v) is not tuple or len(a) != len(v) or len(a) != 4:
        raise ValueError("Four complete exact moments")
    if any(type(x) is not F or bit_size(x) > 8192 for x in (*a, *v)):
        raise ValueError("Fixed exact moment storage word cap")
    if any(x < 0 for x in v):
        raise ValueError("Noncentral moment is nonnegative")
    na = tuple(jump_model.nearest_dyadic(x) for x in a)
    nv = tuple(jump_model.nearest_dyadic(x) for x in v)
    A = contract["risk_scale"]
    resource = anchor["resource_embedding"]
    E = sum((cap * (abs(x - y) + A * abs(z - t))
             for cap, x, y, z, t in zip(resource["u"], a, na, v, nv)), F())
    rounding_bound = F(1, 1 << 25)
    gates = {
        "all_new_representatives_are_original_24_bit_rule": jump_model.BITS == 24,
        "per_coordinate_representation_error": all(abs(x-y) <= rounding_bound for x,y in zip(a,na))
            and all(abs(x-y) <= rounding_bound for x,y in zip(v,nv)),
        "uniform_model_error_includes_a_and_risk_v": 0 <= E <= 4 * (1 + A) * rounding_bound,
        "nominal_second_moments_nonnegative": all(x >= 0 for x in nv),
        "exact_energy_domain": max(v) <= (OPTIMAL_BOX[1] - OPTIMAL_BOX[0])**2,
        "nominal_energy_unchanged_backend_domain": max(nv) <= 1024,
        "resource_and_rate_cost_not_changed": resource["k"] == resource["u"] == (F(1),)*4
            and resource["B"] == 1 and contract["rate_quadratic"] == (F(1),)*4,
        "outside_common_not_charged_inside_oracle": moments["external_common_fee"] == anchor["old_cash_common"],
        "new_point_not_old_anchor_substitution": moments["dissipation"]
            == contract["rho"]*value + contract["kappa"]*value**3,
    }
    if bit_size(E) > 32768:
        raise ValueError("Exact representation-error retained-word cap; no precision fallback")
    if not all(gates.values()):
        raise ValueError("Finite-horizon representative input gate failed")
    return {"schema": PROFILE + ".local-model", "admitted": True, "gates": gates,
        "point_id": point_id, "contract_return": contract_return, "moments_return": moments_return,
        "exact_a": a, "exact_v_noncentral": v, "u_anchor": value,
        "nominal": {"a": na, "v": nv, "d": contract["rate_quadratic"],
            "k": resource["k"], "u": resource["u"], "B": resource["B"], "A": A},
        "uniform_Hamiltonian_error": E, "constant_dissipation_at_anchor": -moments["dissipation"],
        "resource_embedding": resource, "representative_bits": 24,
        "coefficient_law_payoff_common_and_rate_cost_frozen": True,
        "is_new_exact_point_at_remaining_time_cell": True}


def solve_at(contract, anchor, value, point_id, contract_return, trace):
    moment = trace.call("finite_moments", lambda: bounds.moments_at(contract, value),
        {"contract_return": contract_return, "u": value, "point_id": point_id})
    moment_pin = dict(trace.last_return)
    model = trace.call("representative_model", lambda: representative_model(
        contract, anchor, moment, point_id, contract_return, moment_pin),
        {"contract_return": contract_return, "moments_return": moment_pin, "point_id": point_id,
         "fixed_representation_bits": 24, "fixed_source": "jump_model.nearest_dyadic"})
    model_pin = dict(trace.last_return)
    solved = trace.call("local_global_solve", lambda: rate_solve.solve(model, trace),
        {"model_return": model_pin, "point_id": point_id, "complete_nominal_problem": model["nominal"],
         "fixed_positive_energy_grid_nodes": 33, "fixed_zero_energy_grid_nodes": 1})
    solve_pin = dict(trace.last_return)
    rounded = trace.call("round_local_bounds", lambda: enclosures.round_local(solved, solve_pin),
        {"solve_return": solve_pin, "bits": 192, "same_recommended_witness_required": True})
    rounded_pin = dict(trace.last_return)
    hvalue = trace.call("compose_h_from_solver", lambda: bounds.h_from_solver(contract, value,
        rounded["objective_bounds"], rounded["feasible_objective_lower"]),
        {"contract_return": contract_return, "u": value, "rounded_solver_return": rounded_pin,
         "current_fee_inside_driver": False})
    h_pin = dict(trace.last_return)
    bounded_h = trace.call("intersect_h_range", lambda: enclosures.meet_h(contract, hvalue, h_pin),
        {"contract_return": contract_return, "raw_h_return": h_pin, "proved_optimal_box": OPTIMAL_BOX})
    bounded_h_pin = dict(trace.last_return)
    result = {"schema": PROFILE + ".point-oracle", "point_id": point_id, "at": value,
        "moments_return": moment_pin, "representative_model_return": model_pin,
        "complete_local_solver_return": solve_pin, "rounded_objective_return": rounded_pin,
        "original_h_return": h_pin, "intersected_h_return": bounded_h_pin,
        "H": bounded_h, "rates": solved["recommended_rates"],
        "raw_model_representation_error": model["uniform_Hamiltonian_error"],
        "raw_selected_policy_gap_upper": solved["recommended_exact_control_gap_upper"],
        "selected_policy_gap_upper": hvalue["chosen_policy_gap_upper"],
        "resource_usage": solved["resource_usage"], "grid_nodes": len(solved["grid"]),
        "same_witness_at_all_layers": solved["recommended_rates"] == rounded["recommended_rates"],
        "no_model_native_target_codec_or_original_C0_execution": True}
    pin = trace.save("intermediate_return", "complete_point_oracle", result)
    if (not result["same_witness_at_all_layers"] or result["selected_policy_gap_upper"] < 0
            or result["selected_policy_gap_upper"] < result["raw_selected_policy_gap_upper"]
            or bounded_h["at"] != value or len(result["rates"]) != 4
            or any(x < 0 for x in result["rates"]) or sum(result["rates"], F()) > 1):
        raise ArithmeticError("Complete retained local oracle/witness composition differs")
    return result, pin
