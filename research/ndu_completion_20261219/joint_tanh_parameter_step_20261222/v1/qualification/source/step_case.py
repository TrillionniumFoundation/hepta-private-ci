"""Three fixed original cases: no FD, optimization loop, or alternative proposal."""
from fractions import Fraction as F
import math
import time

import finite_ndu as original
import interval_math as im
import joint_interval_primitives as jp
import joint_history_graph as hg
import step_math as sm

CASES = (
    ("case_1", (.35, .1, -.15, .4, .2, .5, -.1)),
    ("case_2", (-.25, -.4, .35, -.3, -.2, -.45, .2)),
    ("case_3", (.7, .5, .2, .65, .4, .8, -.3)),
)


def graph_counts(graph):
    return (len(graph["nodes"]), sum(len(n["edges"]) for n in graph["nodes"]),
            sum(len(n["stops"]) for n in graph["nodes"]))


def native_json(value):
    """Only the original NumPy scalar/array types receive an explicit conversion."""
    if isinstance(value, original.np.ndarray):
        return native_json(value.tolist())
    if isinstance(value, original.np.floating):
        return float(value)
    if isinstance(value, original.np.integer):
        return int(value)
    if isinstance(value, original.np.bool_):
        return bool(value)
    if isinstance(value, dict):
        return {str(k): native_json(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [native_json(v) for v in value]
    return value


def run_case(case_name, theta, ledger):
    phases = []
    im.COUNTS.clear()
    jp.COUNTS.clear()

    def phase(name, function):
        wall, cpu = time.monotonic(), time.process_time()
        try:
            return function()
        finally:
            phases.append(dict(name=name, wall_seconds=time.monotonic() - wall,
                               cpu_seconds=time.process_time() - cpu))

    check = lambda name, ok, evidence=None: ledger.check(case_name, name, ok, evidence)
    old = phase("original_float_solve_old", lambda: original.solve(theta, 3))
    gradient, leaves, visits = phase("original_reverse_once", lambda: original.reverse_adjoint(old))
    policy0 = hg.original_policy(old)
    ledger.artifact(case_name + ".old_float.json", native_json(dict(
        trace=original.trace(old), policy=policy0, gradient=gradient,
        reverse_leaves=leaves, reverse_visits=visits)))
    check("old_complete_float_tree", (len(old["nodes"]), sum(len(n["edges"]) for n in old["nodes"]),
                                      sum(len(n["stops"]) for n in old["nodes"])) == (25, 12, 95))
    check("finite_original_seven_gradient", gradient.shape == (7,) and
          all(math.isfinite(float(g)) for g in gradient))
    point_old = phase("old_point_graph", lambda: hg.build(theta, hg.PointAlgebra(), 3))
    check("old_interval_complete_tree", graph_counts(point_old) == (25, 12, 95))
    check("old_actual_physical_branch", hg.match_original_physics(point_old, old) == 25)
    old_fixed, old_visited = phase("old_fixed_policy_interval", lambda: hg.fixed_value(point_old, policy0))
    old_fixed_events = list(point_old["algebra"].events)
    old_opt, old_opt_events = phase("old_optimal_value_only", lambda: hg.optimal_value(point_old))
    exact_g, eps = sm.gradient_errors(gradient, old_fixed.gradient)
    ledger.artifact(case_name + ".old_point.json", dict(
        value=sm.interval_record(old_fixed.value), optimal=sm.interval_record(old_opt),
        gradients=[sm.interval_record(v) for v in old_fixed.gradient], epsilon=eps))
    for i, (g, e, enclosure) in enumerate(zip(exact_g, eps, old_fixed.gradient)):
        check("gradient_error_coordinate_" + str(i),
              e >= 0 and g - e <= enclosure.lower() <= enclosure.upper() <= g + e,
              dict(actual_binary64=sm.exact_record(g), enclosure=sm.interval_record(enclosure),
                   absolute_error_upper=sm.exact_record(e)))
    domain = phase("full_seven_coordinate_common_box",
                   lambda: hg.build(theta, hg.DomainAlgebra(F(sm.RADIUS_TEXT)), 3))
    check("domain_complete_tree", graph_counts(domain) == (25, 12, 95))
    check("domain_same_physical_branch", hg.match_original_physics(domain, old) == 25)
    bound, domain_visited = phase("fixed_policy_domain_bound", lambda: hg.fixed_value(domain, policy0))
    check("fixed_policy_same_domain_witness", domain_visited == old_visited)
    check("nonnegative_common_domain_derivative_bounds", bound.B >= 0 and bound.L >= 0)
    check("old_point_value_inside_domain_range",
          bound.lo <= old_fixed.value.lower() <= old_fixed.value.upper() <= bound.hi)
    proposal = phase("one_masked_dyadic_proposal",
                     lambda: sm.propose(theta, exact_g, eps, bound.L, F(sm.RADIUS_TEXT)))
    ledger.artifact(case_name + ".proposal.json", dict(
        proposal=proposal, domain=sm.bound_record(bound), witness=domain_visited))
    for i, displacement in enumerate(proposal["actual_displacement"]):
        check("actual_displacement_in_box_" + str(i), abs(displacement) <= F(sm.RADIUS_TEXT))
    check("driver_three_coordinates_bitwise_frozen",
          all(proposal["old"][i].hex() == proposal["new"][i].hex() for i in (4, 5, 6)))
    check("single_dyadic_cap_or_declared_no_proposal",
          proposal["lambda"] == 0 or
          proposal["lambda"] <= proposal["lambda_cap"] < 2 * proposal["lambda"])
    # Even a zero/rounded-zero proposal gets this one predeclared unchanged-point evaluation.
    # It is not a new proposal, a rescue driver update, or a backtracking attempt.
    new = phase("original_float_solve_new", lambda: original.solve(proposal["new"], 3))
    policy1 = hg.original_policy(new)
    ledger.artifact(case_name + ".new_float.json", native_json(dict(
        trace=original.trace(new), policy=policy1)))
    check("new_complete_float_tree", (len(new["nodes"]), sum(len(n["edges"]) for n in new["nodes"]),
                                      sum(len(n["stops"]) for n in new["nodes"])) == (25, 12, 95))
    point_new = phase("new_point_graph", lambda: hg.build(proposal["new"], hg.PointAlgebra(), 3))
    check("new_interval_complete_tree", graph_counts(point_new) == (25, 12, 95))
    check("new_actual_physical_branch", hg.match_original_physics(point_new, new) == 25)
    new_fixed, new_fixed_visited = phase("new_same_fixed_policy_interval",
                                       lambda: hg.fixed_value(point_new, policy0))
    new_fixed_events = list(point_new["algebra"].events)
    point_new["algebra"].events.clear()
    new_selected, new_selected_visited = phase("new_selected_policy_interval",
                                             lambda: hg.fixed_value(point_new, policy1))
    new_selected_events = list(point_new["algebra"].events)
    new_opt, new_opt_events = phase("new_optimal_value_only", lambda: hg.optimal_value(point_new))
    check("same_policy_history_witness", new_fixed_visited == old_visited)
    check("all_optimal_event_folds", len(old_opt_events) == len(new_opt_events) == 12)
    check("selected_fold_work_bound", all(len(v) <= 15 for v in
          (old_visited, domain_visited, new_fixed_visited, new_selected_visited)) and
          all(len(v) <= 7 for v in
          (old_fixed_events, domain["algebra"].events, new_fixed_events, new_selected_events)))
    transfers = phase("exact_transfer_and_contradiction_checks",
                      lambda: sm.transfer(proposal, old_fixed.value, old_opt,
                                          new_fixed.value, new_selected.value, new_opt))
    check("nonpositive_or_positive_outcome_retained", type(transfers["certified_selected_improvement"]) is bool
          and type(transfers["nonpositive_transfer_preserved"]) is bool)
    return sm.json_ready({
        "case": case_name, "mask": sm.MASK, "budget": 3, "theta_before_hex": [v.hex() for v in theta],
        "theta_after_hex": [v.hex() for v in proposal["new"]], "original_parameter_names": original.PARAMETER_NAMES,
        "original_float_before": native_json(original.trace(old)),
        "original_float_after": native_json(original.trace(new)),
        "original_reverse_gradient": [float(v) for v in gradient],
        "original_reverse_leaves": native_json(leaves), "original_reverse_visits": native_json(visits),
        "policy0": policy0, "policy1": policy1, "same_complete_policy": policy0 == policy1,
        "old_fixed_value": sm.interval_record(old_fixed.value),
        "old_fixed_gradient": [sm.interval_record(v) for v in old_fixed.gradient],
        "old_optimal_value": sm.interval_record(old_opt), "common_box_bound": sm.bound_record(bound),
        "gradient_error_upper": eps, "proposal": proposal, "transfer": transfers,
        "new_same_fixed_value": sm.interval_record(new_fixed.value),
        "new_selected_value": sm.interval_record(new_selected.value),
        "new_optimal_value": sm.interval_record(new_opt),
        "old_fixed_events": old_fixed_events, "new_fixed_events": new_fixed_events,
        "new_selected_events": new_selected_events, "domain_events": domain["algebra"].events,
        "old_optimal_events": old_opt_events, "new_optimal_events": new_opt_events,
        "visited": dict(old=old_visited, domain=domain_visited, new_fixed=new_fixed_visited,
                        new_selected=new_selected_visited),
        "phase_costs": phases, "primitive_work": dict(jp.COUNTS), "interval_work": dict(im.COUNTS),
        "declared_calls": dict(original_float_solves=2, original_reverse=1, point_graphs=2,
                               domain_graphs=1, point_fixed_folds=3, point_optimal_folds=2, domain_folds=1),
        "actual_history_work": dict(float_nodes=50, float_event_operators=24, float_stops=190,
                                    graph_nodes=75, graph_action_edges=36, graph_stops=285,
                                    reverse_visits=len(visits)),
        "model_calls": 0, "RNG_calls": 0, "FD_calls": 0, "backtracking_attempts": 0,
    })

