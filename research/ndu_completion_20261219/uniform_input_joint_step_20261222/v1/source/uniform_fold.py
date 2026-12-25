"""Monotone Bellman enclosure with all possibly active directional branches."""
from fractions import Fraction as F
import interval_math as im
import joint_interval_primitives as jp
import joint_history_graph as graph
from uniform_algebra import UniformAlgebra, exact, need


def maximum(rows):
    """Hull active-branch derivatives; do not differentiate a chosen argmax."""
    need(bool(rows), "nonempty_complete_action_menu")
    lower = max(value.value.lo for _, value in rows)
    upper = max(value.value.hi for _, value in rows)
    possible = [(label, value) for label, value in rows if value.value.hi >= lower]
    gradients = tuple(im.Interval(min(v.gradient[i].lo for _, v in possible),
                                  max(v.gradient[i].hi for _, v in possible))
                      for i in range(7))
    value = jp.Jet(im.Interval(lower, upper), gradients)
    record = dict(value=value.value.record(), direction=gradients[0].record(),
        possible_max_labels=[name for name, _ in possible],
        local_candidates_not_complete_policies=True,
        alternatives=[dict(label=name,value=v.value.record(),direction=v.gradient[0].record())
                      for name, v in rows])
    return value, record


def bellman(tree, check=lambda: None):
    records = []
    model, algebra = tree["model"], tree["algebra"]

    def visit(node):
        check()
        alternatives = [("stop:" + "|".join(ids), value) for ids, value in node["stops"].items()]
        for action, edge in node["edges"].items():
            positive, negative = (visit(child) for child in edge["children"])
            value = algebra.event(positive,negative,edge["p"],edge["h"],model,
                                  node["budget"],node["id"])
            alternatives.append(("event:" + action,value))
        value, record = maximum(alternatives)
        records.append(dict(history=node["id"],remaining_budget=node["budget"],**record))
        return value

    value = visit(tree["root"])
    return value, records


def evaluate_cell(old, new, feature, time_span, check=lambda: None):
    old, new = tuple(map(exact,old)), tuple(map(exact,new))
    step = tuple(after-before for before,after in zip(old,new))
    algebra = UniformAlgebra(old,step,feature,time_span,check)
    tree = graph.build(old,algebra,3)
    counts = dict(nodes=len(tree["nodes"]),edges=sum(len(n["edges"]) for n in tree["nodes"]),
                  stops=sum(len(n["stops"]) for n in tree["nodes"]))
    need(counts == dict(nodes=25,edges=12,stops=95), "unchanged_complete_physical_tree")
    value, nodes = bellman(tree,check)
    need(len(nodes)==25 and len(algebra.events)==12, "complete_cell_fold")
    need(sum(len(n["alternatives"]) for n in nodes)==107, "complete_cell_alternatives")
    return dict(value=value.value.record(),direction=value.gradient[0].record(),
                node_records=nodes,event_records=algebra.events,work=counts)


def physical_order_bounds():
    """Exact affine minima on x in [-1,1], using original binary64 constants."""
    C = exact
    plus_seed = min(C(.62)-C(.01)*d-C(.22)-abs(C(.10)-C(.05)) for d in (0,1,2))
    seed_minus = min(C(.22)-C(.12)-C(.02)*d-abs(C(.05)-C(.10)) for d in (0,1,2))
    earliest_plus = C(.01)
    return dict(positive_over_seed=plus_seed,seed_over_negative=seed_minus,
                earlier_positive_gap=earliest_plus,maximum_images=3//2)
