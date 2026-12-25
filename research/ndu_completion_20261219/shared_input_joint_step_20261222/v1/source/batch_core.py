"""Forward/reverse of each public input before one shared parameter proposal."""
import math
import time
from fractions import Fraction as F
import finite_ndu as original
import joint_history_graph as hg
import step_math as sm

TREE_COUNTS = {0: (1, 0, 1), 1: (3, 1, 5), 2: (9, 4, 23), 3: (25, 12, 95)}


def native_json(value):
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


def graph_counts(graph):
    return (len(graph["nodes"]), sum(len(n["edges"]) for n in graph["nodes"]),
            sum(len(n["stops"]) for n in graph["nodes"]))


class Work:
    def __init__(self, ledger, deadline):
        sm.require(math.isfinite(deadline) and time.monotonic() < deadline,
                   "live_absolute_science_deadline")
        self.ledger, self.deadline = ledger, deadline
        self.calls, self.phases = {}, []

    def phase(self, name, function, counter=None, increments=1):
        sm.require(time.monotonic() < self.deadline, "absolute_deadline_before:" + name)
        if counter is not None:
            self.calls[counter] = self.calls.get(counter, 0) + increments
        wall, cpu, completed = time.monotonic(), time.process_time(), False
        try:
            value = function()
            sm.require(time.monotonic() < self.deadline, "absolute_deadline_after:" + name)
            completed = True
            return value
        finally:
            self.phases.append(dict(name=name, completed=completed,
                                    wall_seconds=time.monotonic()-wall,
                                    cpu_seconds=time.process_time()-cpu))

    def save(self, name, value):
        return self.phase("persist:" + name,
                          lambda: self.ledger.artifact(name, sm.json_ready(native_json(value))),
                          "artifact_writes")


def before_input(context, theta, radius, iteration, work):
    tag = "iteration_" + str(iteration) + "." + context.name
    local = work.phase(tag + ".input_mapping", lambda: context.map_theta(theta),
                       "input_mapping_calls")
    old = work.phase(tag + ".old_float", lambda: original.solve(local, context.budget),
                     "original_float_solves")
    gradient, leaves, visits = work.phase(tag + ".reverse",
        lambda: original.reverse_adjoint(old), "original_reverse")
    sm.require(gradient.shape == (7,) and all(math.isfinite(float(g)) for g in gradient),
               "finite_original_local_gradient")
    policy = hg.original_policy(old)
    expected = TREE_COUNTS[context.budget]
    sm.require(graph_counts(old) == expected, "complete_original_tree")
    legacy = native_json(dict(policy=policy, gradient=gradient, trace=original.trace(old),
                              reverse_leaves=leaves, reverse_visits=visits))
    work.save(tag + ".old_float.json", dict(input=context.record(), shared_theta=theta,
        local_theta=local, **legacy))
    if iteration == 0 and context.feature == 1:
        import default_face
        regression = work.phase(tag + ".default_saved_comparison",
            lambda: default_face.verify(legacy, theta, local), "default_face_comparisons")
        work.save(tag + ".default_face.json", regression)
    point = work.phase(tag + ".old_point", lambda: hg.build(local, hg.PointAlgebra(), context.budget),
                       "point_graphs")
    sm.require(graph_counts(point) == expected and hg.match_original_physics(point, old) == expected[0],
               "point_matches_original_physics")
    fixed, visited = work.phase(tag + ".old_fixed", lambda: hg.fixed_value(point, policy),
                               "point_fixed_folds")
    fixed_events = list(point["algebra"].events)
    optimal, optimal_events = work.phase(tag + ".old_optimal", lambda: hg.optimal_value(point),
                                        "point_optimal_folds")
    local_radius = context.local_radius(radius)
    domain = work.phase(tag + ".domain_graph",
        lambda: hg.build(local, hg.DomainAlgebra(local_radius), context.budget), "domain_graphs")
    sm.require(graph_counts(domain) == expected and hg.match_original_physics(domain, old) == expected[0],
               "common_domain_matches_physical_history")
    bound, domain_visited = work.phase(tag + ".domain_fold", lambda: hg.fixed_value(domain, policy),
                                      "domain_folds")
    sm.require(visited == domain_visited and bound.B >= 0 and bound.L >= 0,
               "same_fixed_policy_on_common_domain")
    sm.require(bound.lo <= fixed.value.lower() <= fixed.value.upper() <= bound.hi,
               "point_value_inside_domain_range")
    pulled = work.phase(tag + ".shared_gradient_pullback",
        lambda: context.pullback(gradient, fixed.gradient, bound), "gradient_pullbacks")
    sm.require(len(optimal_events) == expected[1], "complete_old_optimal_fold")
    work.save(tag + ".old_bounds.json", dict(input=context.record(),
        fixed=sm.interval_record(fixed.value), optimal=sm.interval_record(optimal),
        local_gradients=[sm.interval_record(v) for v in fixed.gradient],
        pullback=pulled, local_domain=sm.bound_record(bound), local_radius=local_radius,
        fixed_events=fixed_events, optimal_events=optimal_events,
        domain_events=domain["algebra"].events, visited=visited,
        domain_visited=domain_visited))
    return dict(input_id=context.name, local_theta=local, policy=policy,
                fixed=fixed.value, optimal=optimal, pullback=pulled, point_graph=point,
                visited=visited, actual_history=dict(float_nodes=expected[0],
                    float_edges=expected[1], float_stops=expected[2],
                    graph_nodes=2*expected[0], graph_edges=2*expected[1],
                    graph_stops=2*expected[2], reverse_visits=len(visits)))


def after_input(context, old, shared_before, shared_after, radius, iteration, work):
    tag = "iteration_" + str(iteration) + "." + context.name
    image_before, local = work.phase(tag + ".verify_domain_image",
        lambda: context.verify_image(shared_before, shared_after, radius),
        "input_mapping_calls", increments=2)
    sm.require(tuple(v.hex() for v in image_before) == tuple(v.hex() for v in old["local_theta"]),
               "same_old_affine_image")
    new = work.phase(tag + ".new_float", lambda: original.solve(local, context.budget),
                     "original_float_solves")
    policy = hg.original_policy(new); expected = TREE_COUNTS[context.budget]
    sm.require(graph_counts(new) == expected, "complete_new_original_tree")
    work.save(tag + ".new_float.json", dict(input=context.record(), shared_theta=shared_after,
        local_theta=local, policy=policy, trace=original.trace(new)))
    point = work.phase(tag + ".new_point", lambda: hg.build(local, hg.PointAlgebra(), context.budget),
                       "point_graphs")
    sm.require(graph_counts(point) == expected and hg.match_original_physics(point, new) == expected[0],
               "new_point_matches_original_physics")
    fixed, visited = work.phase(tag + ".new_same_fixed", lambda: hg.fixed_value(point, old["policy"]),
                               "point_fixed_folds")
    fixed_events = list(point["algebra"].events); point["algebra"].events.clear()
    selected, selected_visited = work.phase(tag + ".new_selected",
        lambda: hg.fixed_value(point, policy), "point_fixed_folds")
    selected_events = list(point["algebra"].events)
    optimal, optimal_events = work.phase(tag + ".new_optimal", lambda: hg.optimal_value(point),
                                        "point_optimal_folds")
    sm.require(visited == old["visited"], "same_complete_history_policy_witness")
    sm.require(len(optimal_events) == expected[1], "complete_new_optimal_fold")
    work.save(tag + ".new_bounds.json", dict(input=context.record(),
        fixed=sm.interval_record(fixed.value), selected=sm.interval_record(selected.value),
        optimal=sm.interval_record(optimal), fixed_events=fixed_events,
        selected_events=selected_events, optimal_events=optimal_events,
        visited=visited, selected_visited=selected_visited))
    return dict(input_id=context.name, policy=policy, fixed=fixed.value,
                selected=selected.value, optimal=optimal,
                actual_history=dict(float_nodes=expected[0], float_edges=expected[1],
                    float_stops=expected[2], graph_nodes=expected[0],
                    graph_edges=expected[1], graph_stops=expected[2]))
