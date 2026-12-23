"""Predeclared hand cases, full witnesses, and rejected mutations; no real inputs."""
from dataclasses import replace
from fractions import Fraction as F
import traceback
from a16_model_types import ACTIONS, Constraints, CountPolicy, need
from a16_solver import scalar_dp
from a16_occupation_lp import (verify_primal, verify_dual_lower, verify_farkas,
                              count_policy_from_primal)
from exact_simplex import Limits
from verify_standard import verify
from lp_policy import ContinuousPublicPolicy, original_policy
from lp_flow import expand_paths
from lp_witness import bind_model_lp, dense_problem, flow_primal, reconstruct_policy
from lp_runtime import solve_model, moment_from_flow
from lp_fixtures import coupled, shared_child, coupled_expected

CASES = ("shared_public_child_path_mass", "globally_coupled_noncount16_optimum",
         "conflicting_globals_farkas", "positive_stop_hard_completion_infeasible",
         "unconstrained_floor_vertex_count16", "resource_limit_is_not_proof",
         "seal_actor_and_type_rejections", "complete_matrix_binding_rejections",
         "witness_and_flow_mutation_rejections", "positive_lower_and_epsilon_width")
FREE = Constraints(None, (None,) * 4)
COUPLED = Constraints(F(1, 3), (F(1, 3), None, None, None))
IMPOSSIBLE = Constraints(F(1, 4), (F(1, 3), None, None, None))

def rejection(capture, tag, call, input_record):
    capture(tag + "_input", input_record)
    try:
        call()
    except (ValueError, TypeError) as error:
        result = {"rejected": True, "type": type(error).__name__,
                  "message": str(error),
                  "trace": "".join(traceback.TracebackException.from_exception(
                      error, capture_locals=False).format())}
        capture(tag + "_rejection", result)
        return result
    raise AssertionError("Predeclared invalid input accepted: " + tag)

def execute(name, modules, cache, capture):
    if name == CASES[0]:
        model = shared_child()
        policy = original_policy(model)
        flow = expand_paths(model, policy)
        need(flow["path_count"] == 41 and len(flow["terminal_mass"]) == 21
             and flow["terminal_mass"] == model.original_projection
             and flow["metrics"]["failure_mass"] == F(3, 4),
             "Hand 1/3+2/3 collisions, 41 paths, 21 leaves and root STOP 3/4")
        expected_visit = {n.state_id: F(1) if n.remaining == 2 else F(1, 16) for n in model.nodes}
        need(dict(flow["state_visits"]) == expected_visit, "Hand physical state visits")
        capture("model", model); capture("full_path_projection", flow)
        cache["shared"] = model
        return {"full_paths": 41, "terminal_leaves": 21, "unit_terminal_mass": F(1),
                "root_STOP_failure": F(3, 4)}
    if name == CASES[1]:
        model = coupled()
        result = solve_model(model, COUPLED, modules, expected_model_identity=model.identity, capture=capture)
        expected_rows, expected_metrics = coupled_expected(model)
        for endpoint in ("lower", "upper"):
            reconstruction = result["endpoints"][endpoint]["reconstruction"]
            need(reconstruction["policy"].rows == expected_rows
                 and reconstruction["flow"]["metrics"] == expected_metrics
                 and reconstruction["all_rows_on_count16_grid"] is False,
                 "Hand unique global optimum, every physical metric and non-grid law")
        # Global text=failure, and 16-grid policies with two uniform roots yield multiples of 1/32.
        need((32 * F(1, 3)).denominator != 1, "No count16 policy satisfies the equality")
        capture("hand_expectation", {"rows": expected_rows, "metrics": expected_metrics,
            "global_constraint_is_not_per_state": True,
            "count16_infeasible_reason": "text=failure=1/3 is not a multiple of 1/32"})
        rejection(capture, "automatic_count16", lambda: count_policy_from_primal(
            model, result["typed_lp"], result["endpoints"]["upper"]["lift"]["original_result"]["primal"]),
            result["endpoints"]["upper"]["reconstruction"]["policy"])
        cache.update(coupled_model=model, coupled_result=result)
        return {"global_continuous_optimum_checked": True, "count16_feasible": False}
    if name == CASES[2]:
        model = cache["coupled_model"]
        result = solve_model(model, IMPOSSIBLE, modules, expected_model_identity=model.identity, capture=capture)
        need(result["summary"]["status"] == "infeasible"
             and all(result["endpoints"][e]["status"] == "infeasible" for e in ("lower", "upper")),
             "Equal text and failure cannot be both >=1/3 and <=1/4")
        cache["infeasible_result"] = result
        return {"two_original_matrix_Farkas_witnesses": True, "coefficient_independent": True}
    if name == CASES[3]:
        model = cache["shared"]
        result = solve_model(model, Constraints(F(0), (None,) * 4), modules,
                             expected_model_identity=model.identity, capture=capture)
        need(result["summary"]["status"] == "infeasible", "Incomplete root STOP with positive 1/16 floor")
        capture("support_obstruction", {"mandatory_root_STOP_failure_lower": F(1, 16),
                                      "requested_failure_upper": F(0)})
        return {"hard_completion_infeasible": True, "strictly_positive_failure_lower": F(1, 16)}
    if name == CASES[4]:
        model = cache["coupled_model"]
        result = solve_model(model, FREE, modules, expected_model_identity=model.identity, capture=capture)
        expected = tuple((s, (1, 1, 1, 1, 12)) for s in sorted(n.state_id for n in model.nodes))
        for endpoint in ("lower", "upper"):
            reconstruction = result["endpoints"][endpoint]["reconstruction"]
            need(reconstruction["count16_rows"] == expected, "All strict STOP best vertices are on grid")
            costs = {k: lo if endpoint == "lower" else hi for k, lo, hi in result["typed_lp"].coefficient_intervals}
            dp = scalar_dp(model, costs, True)
            capture(endpoint + "_existing_floor_DP_crosscheck", dp)
            need(dp["optimum"] == result["endpoints"][endpoint]["original"]["objective"],
                 "Unconstrained endpoint LP agrees with existing count-floor DP")
        cache["free_result"] = result
        return {"count16_vertex_agreement": True, "no_general_constrained_grid_equivalence_claimed": True}
    if name == CASES[5]:
        model = cache["coupled_model"]
        result = solve_model(model, COUPLED, modules, expected_model_identity=model.identity,
                             limits=Limits(max_pivots=0), capture=capture)
        need(result["summary"]["status"] == "resource_limit"
             and result["summary"]["proof_available"] is False
             and result["summary"]["certified_bounds_available"] is False
             and result["summary"]["endpoint_statuses"] == ("resource_limit", "resource_limit"),
             "No-pivot phase-I exhaustion is not feasibility or optimality")
        return {"resource_limit_preserved": True}
    if name == CASES[6]:
        model = cache["coupled_model"]
        policy = original_policy(model)
        actor = policy.actor_view(model)
        tests = (
            ("wrong_seal", lambda: solve_model(model, FREE, modules,
                                               expected_model_identity="0"*64), "0"*64),
            ("unknown_public_history", lambda: actor.choose(b"not-a-history", model.identity), b"not-a-history"),
            ("wrong_actor_model", lambda: actor.choose(model.nodes[0].public_inputs, "0"*64), "0"*64),
            ("mutable_rows", lambda: ContinuousPublicPolicy(model.identity, list(policy.rows)), policy.rows),
            ("bool_probability", lambda: ContinuousPublicPolicy(model.identity,
                ((policy.rows[0][0], (True,) + policy.rows[0][1][1:]),) + policy.rows[1:]), "bool"),
            ("missing_public_state", lambda: ContinuousPublicPolicy(model.identity, policy.rows[:1]).validate_for(model),
             policy.rows[:1]),
        )
        for tag, call, value in tests:
            rejection(capture, tag, call, value)
        need(set(actor.__dataclass_fields__) == {"compatible_model_identity", "rows"},
             "Actor table has no private terminal or target field")
        return {"rejections": len(tests), "public_only_actor_interface": True}
    if name == CASES[7]:
        model, lp = cache["coupled_model"], cache["coupled_result"]["typed_lp"]
        changed_rhs = replace(lp, rhs=(lp.rhs[0] + F(1, 64),) + lp.rhs[1:])
        changed_matrix = replace(lp, matrix=(tuple((j, c + F(1, 64) if i == 0 else c)
                                                  for i, (j, c) in enumerate(lp.matrix[0])),) + lp.matrix[1:])
        changed_upper = replace(lp, objective_upper=(lp.objective_upper[0] + F(1, 64),)
                                + lp.objective_upper[1:])
        coefficients = list(lp.coefficient_intervals)
        key, low, high = coefficients[0]
        coefficients[0] = (key, low - F(1, 2**200), high)
        changed_coeff = replace(lp, coefficient_intervals=tuple(coefficients))
        for tag, value in (("rhs", changed_rhs), ("matrix", changed_matrix),
                           ("objective", changed_upper), ("coefficient", changed_coeff)):
            rejection(capture, "changed_" + tag, lambda v=value: bind_model_lp(model, v, modules), value)
        rejection(capture, "missing_action", lambda: replace(model, kernels=model.kernels[:-1]),
                  {"original_kernel_count": len(model.kernels), "mutation": "drop final action"})
        return {"complete_binding_rejections": 5}
    if name == CASES[8]:
        model = cache["coupled_model"]
        result, bad = cache["coupled_result"], cache["infeasible_result"]
        lp = result["typed_lp"]
        primal = result["endpoints"]["upper"]["lift"]["original_result"]["primal"]
        wrong_primal = (-F(1),) + primal[1:]
        wrong_dual = (F(2),) + (F(0),) * (len(lp.rhs) - 1)
        tests = (
            ("primal", lambda: verify_primal(lp, wrong_primal), wrong_primal),
            ("dual", lambda: verify_dual_lower(lp, wrong_dual), wrong_dual),
            ("farkas", lambda: verify_farkas(bad["typed_lp"], (F(0),) * len(bad["typed_lp"].rhs)), "zero"),
        )
        for tag, call, value in tests:
            rejection(capture, tag, call, value)
        flow = result["endpoints"]["upper"]["reconstruction"]["flow"]
        wrong_mass = dict(flow)
        key, mass = flow["terminal_mass"][0]
        wrong_mass["terminal_mass"] = ((key, mass + F(1, 64)),) + flow["terminal_mass"][1:]
        rejection(capture, "terminal_mass", lambda: moment_from_flow(wrong_mass, lp.coefficient_intervals), wrong_mass)
        wrong_occupation = dict(flow)
        sid, p = flow["action_occupancy"][0]
        wrong_occupation["action_occupancy"] = ((sid, (p[0] + F(1, 64),) + p[1:]),) + flow["action_occupancy"][1:]
        rejection(capture, "occupation", lambda: flow_primal(model, lp, wrong_occupation), wrong_occupation)
        raw = dict(result["endpoints"]["upper"]["lift"]["original_result"])
        raw["objective"] += F(1, 64)
        rejection(capture, "saved_objective", lambda: verify(dense_problem(lp, "upper"), raw), raw)
        return {"witness_and_flow_rejections": 6}
    if name == CASES[9]:
        model, result = cache["coupled_model"], cache["coupled_result"]
        lp = result["typed_lp"]
        zero_dual = (F(0),) * len(lp.rhs)
        low = verify_dual_lower(lp, zero_dual)["shifted_moment_lower"]
        minimum_leaf = min(lo for _, lo, _ in lp.coefficient_intervals)
        need(low == 0 and minimum_leaf >= F(1, 8), "Minimum terminal coefficient supplies a positive lower bound")
        reconstruction = result["endpoints"]["upper"]["reconstruction"]
        moment = moment_from_flow(reconstruction["flow"], lp.coefficient_intervals)
        gap = result["summary"]["endpoint_optimum_gap"]
        need(F(0) <= gap <= moment["coefficient_width"]
             and F(0) <= moment["upper"] - moment["lower"] <= moment["coefficient_width"],
             "Two-optimum and fixed-policy widths use unit terminal mass")
        coarse_ce = modules["a16_solver"].ce_bounds(minimum_leaf, moment["upper"], modules["interval"])
        capture("positive_bridge", {"zero_dual_lower": low, "minimum_terminal_lower": minimum_leaf,
                                   "coarse_optimum_ce": coarse_ce, "policy_moment": moment,
                                   "endpoint_optimum_gap": gap})
        return {"positive_minimum_terminal_bridge": True, "epsilon_not_horizon_epsilon": True}
    raise ValueError("Unknown prospective qualification case")
