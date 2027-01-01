"""Independent checks: simplex vertices, path sums and complete policies.

Synthetic algebra only. No neural model, held-out data, cloud job or deployment.
"""
import hashlib
import itertools
import json
from pathlib import Path
import random
import sys
import time
from dataclasses import replace
from fractions import Fraction as Q

from affine_portfolio_improvement import (
    Action, Band, History, Outcome, Problem, admit, extremum, improve)


def vertices(boxes):
    """Enumerate simplex vertices by fixing all but one coordinate to a bound."""
    found = set()
    for free in range(len(boxes)):
        fixed = [i for i in range(len(boxes)) if i != free]
        for ends in itertools.product(*(tuple(set((boxes[i].lo, boxes[i].hi))) for i in fixed)):
            p = [Q(0)] * len(boxes)
            for i, value in zip(fixed, ends):
                p[i] = value
            p[free] = 1 - sum(p)
            if boxes[free].lo <= p[free] <= boxes[free].hi:
                found.add(tuple(p))
    return tuple(sorted(found))


def simplex_checks():
    rng = random.Random(386271)
    records = []
    for dimension in range(1, 6):
        for trial in range(12):
            integers = [rng.randrange(1, 10) for _ in range(dimension)]
            mass = sum(integers)
            center = [Q(k, mass) for k in integers]
            boxes = tuple(Band(max(Q(0), p-Q(rng.randrange(4), 12)),
                               min(Q(1), p+Q(rng.randrange(4), 12))) for p in center)
            values = tuple(Q(rng.randrange(-17, 18), 8) for _ in boxes)
            vs = vertices(boxes)
            oracle = tuple(sum(p*x for p, x in zip(v, values)) for v in vs)
            low, p_low = extremum(boxes, values, "minimum")
            high, p_high = extremum(boxes, values, "maximum")
            assert (low, high) == (min(oracle), max(oracle))
            assert p_low in vs and p_high in vs
            records.append({"dimension": dimension, "trial": trial, "vertices": len(vs),
                            "minimum": low, "maximum": high})
    return records


def fixture(name, candidate_left, candidate_cost, child_gain, *,
            root_left=Band(Q(1, 2), Q(1, 2)), discount=Band(1, 1),
            terminal_width=Q(0), negative=False):
    nodes = {}
    root_actions = []
    for action in ("F", "A"):
        p = root_left if action == "F" else candidate_left
        root_outcomes = []
        for outcome, prob in (("low", p), ("high", Band(1-p.hi, 1-p.lo))):
            child = action + "/" + outcome
            prefix = ((action, outcome),)
            child_actions = []
            base = Q(0) if outcome == "low" else Q(1)
            if negative:
                base -= Q(3, 2)
            for follow in ("F", "A"):
                terminal = child + "/" + follow
                utility = base + (child_gain if follow == "A" and outcome == "low" else Q(0))
                width = terminal_width if (action, outcome, follow) == ("A", "high", "F") else Q(0)
                nodes[terminal] = History(prefix+((follow, "observed"),), 0, None, (),
                                          Band(utility-width, utility+width))
                edge = Outcome("observed", terminal, Band(1, 1), Band(0, 0), Band(1, 1), 1)
                child_actions.append(Action(follow, 1, (edge,)))
            nodes[child] = History(prefix, 1, "F", tuple(child_actions))
            flow = Q(0) if action == "F" else -candidate_cost
            gamma = Band(1, 1) if action == "F" else discount
            root_outcomes.append(Outcome(outcome, child, prob, Band(flow, flow), gamma, 1))
        root_actions.append(Action(action, 1, tuple(root_outcomes)))
    nodes["root"] = History((), 2, "F", tuple(root_actions))
    return Problem("root", 2, nodes, "synthetic-affine-fixed-objective:"+name)


def concrete_models(problem):
    components = []
    for key, node in sorted(problem.histories.items()):
        if node.terminal is not None:
            components.append((("g", key), tuple(sorted({node.terminal.lo, node.terminal.hi}))))
            continue
        for action in node.actions:
            components.append((("p", key, action.label), vertices(tuple(e.probability for e in action.outcomes))))
            for i, edge in enumerate(action.outcomes):
                for kind, band in (("r", edge.net_flow), ("d", edge.discount)):
                    components.append(((kind, key, action.label, i), tuple(sorted({band.lo, band.hi}))))
    size = 1
    for _, options in components:
        size *= len(options)
    assert size <= 4096
    for choices in itertools.product(*(options for _, options in components)):
        yield dict(zip((key for key, _ in components), choices))


def path_value(problem, concrete, policy, start=None):
    """Sum complete path payoff; no Bellman recursion, intervals, or greedy LP."""
    pending = [(problem.root if start is None else start, Q(1), Q(1), Q(0))]
    total = Q(0)
    while pending:
        key, probability, discount, paid_flow = pending.pop()
        node = problem.histories[key]
        if node.terminal is not None:
            total += probability * (paid_flow + discount * concrete[("g", key)])
            continue
        action = next(a for a in node.actions if a.label == policy[key])
        probabilities = concrete[("p", key, action.label)]
        for i, edge in enumerate(action.outcomes):
            pending.append((edge.child, probability * probabilities[i],
                            discount * concrete[("d", key, action.label, i)],
                            paid_flow + discount * concrete[("r", key, action.label, i)]))
    return total


def policy_checks(problem):
    result = improve(problem)
    baseline = {key: node.baseline for key, node in problem.histories.items()}
    internal = tuple(sorted(key for key, node in problem.histories.items() if node.actions))
    policies = tuple(dict(zip(internal, choices)) for choices in itertools.product(
        *(tuple(a.label for a in problem.histories[key].actions) for key in internal)))
    records = []
    for index, model in enumerate(concrete_models(problem)):
        old = path_value(problem, model, baseline)
        new = path_value(problem, model, result["selected_policy"])
        best = max(path_value(problem, model, policy) for policy in policies)
        assert new-old >= result["initial_gain_lower"] >= 0 and new <= best
        for key in problem.histories:
            value = path_value(problem, model, baseline, key)
            bound = result["baseline_value_bounds"][key]
            assert bound.lo <= value <= bound.hi
            local_new = path_value(problem, model, result["selected_policy"], key)
            assert local_new-value >= result["gain_lower_by_history"][key]
        records.append({"corner": index, "baseline": old, "improved": new,
                        "optimal_for_this_corner": best, "actual_gain": new-old})
    return {"objective": problem.objective_id, "result": result,
            "complete_policy_count": len(policies), "corner_count": len(records),
            "minimum_observed_corner_gain": min(r["actual_gain"] for r in records),
            "all_corner_rows": records}


def rejection_checks(problem):
    cases = {}
    nodes = problem.histories
    root = nodes["root"]
    first = root.actions[0]
    edge = first.outcomes[0]
    cases["missing_baseline"] = replace(root, baseline="absent")
    cases["reserve_exceeds_budget"] = replace(root, actions=(replace(first, reservation=3), root.actions[1]))
    bad_edges = {
        "missing_successor": replace(edge, child="absent"),
        "negative_discount": replace(edge, discount=Band(-1, 1)),
        "unfunded_spending": replace(edge, spent=2),
        "probability_mass_exceeds_one": replace(edge, probability=Band(1, 1)),
    }
    for label, bad in bad_edges.items():
        cases[label] = replace(root, actions=(replace(first, outcomes=(bad, first.outcomes[1])), root.actions[1]))
    records = []
    for label, bad_root in cases.items():
        mutated = dict(nodes)
        mutated["root"] = bad_root
        try:
            improve(replace(problem, histories=mutated))
        except ValueError as error:
            records.append({"case": label, "exception": type(error).__name__, "message": str(error)})
        else:
            raise AssertionError("unsafe model admitted: "+label)
    collapsed = dict(nodes)
    collapsed[edge.child] = replace(collapsed[edge.child], prefix=(("wrong-action", "low"),))
    try:
        admit(replace(problem, histories=collapsed))
    except ValueError as error:
        records.append({"case": "lost_history_identity", "exception": type(error).__name__, "message": str(error)})
    else:
        raise AssertionError("history collapse admitted")
    malformed = [
        ("untyped_problem", None),
        ("untyped_root", replace(problem, root=[])),
        ("untyped_history", replace(problem, histories={**nodes, "root": None})),
        ("untyped_action", replace(problem, histories={**nodes, "root": replace(root, actions=(None,))})),
        ("untyped_outcome", replace(problem, histories={**nodes, "root": replace(root, actions=(
            replace(first, outcomes=(None,)), root.actions[1]))})),
    ]
    for label, value in malformed:
        try:
            improve(value)
        except ValueError as error:
            records.append({"case": label, "exception": type(error).__name__, "message": str(error)})
        else:
            raise AssertionError("untyped model admitted: "+label)
    return records


def wire(value):
    if isinstance(value, Q):
        return [str(value.numerator), str(value.denominator)]
    if isinstance(value, Band):
        return {"lo": wire(value.lo), "hi": wire(value.hi)}
    if isinstance(value, dict):
        return {k: wire(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [wire(v) for v in value]
    return value


def main():
    began = time.monotonic_ns()
    cases = [
        fixture("root-and-descendant", Band(0, Q(1, 8)), Q(1, 16), Q(1, 4)),
        fixture("uncertain-discount", Band(0, Q(1, 8)), Q(1, 16), Q(1, 4), discount=Band(Q(3, 4), 1)),
        fixture("descendant-only", Band(Q(1, 2), Q(1, 2)), Q(1, 4), Q(1, 4)),
        fixture("ties-preserve-baseline", Band(Q(1, 2), Q(1, 2)), Q(0), Q(0)),
        fixture("zero-reach-positive-local", Band(1, 1), Q(2), Q(1, 4), root_left=Band(0, 0)),
        fixture("overlapping-terminal-envelope", Band(0, Q(1, 8)), Q(1, 16), Q(1, 4), terminal_width=Q(1)),
        fixture("negative-continuation", Band(0, Q(1, 8)), Q(1, 16), Q(1, 4), discount=Band(Q(1, 2), 1), negative=True),
    ]
    simplex = simplex_checks()
    comparisons = [policy_checks(case) for case in cases]
    rejections = rejection_checks(cases[0])
    assert comparisons[3]["result"]["initial_gain_lower"] == 0
    assert all(x in (None, "F") for x in comparisons[3]["result"]["selected_policy"].values())
    assert comparisons[4]["result"]["initial_gain_lower"] == 0
    assert any(x > 0 for x in comparisons[4]["result"]["local_advantage_lower"].values())
    original_gain = comparisons[0]["minimum_observed_corner_gain"]
    extra_selector_cost = original_gain + Q(1, 16)
    assert original_gain - extra_selector_cost < 0
    cost_counterexample = {"original_gain": original_gain, "previously_unmodeled_selector_cost": extra_selector_cost,
                           "net_gain_after_extra_fee": original_gain-extra_selector_cost,
                           "old_common_operator_assumption_violated": True}
    pins = []
    for name in ("affine_portfolio_improvement.py", "qualify_affine_improvement.py"):
        raw = (Path(__file__).parent/name).read_bytes()
        pins.append({"name": name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
    result = {"schema": "hepta.affine-safe-improvement.synthetic-qualification.v1", "status": "PASS",
              "scope": "FINITE_EXACT_ALGEBRA_ONLY", "neural_model_calls": 0,
              "held_out_data_reads": 0, "deployment_admissions": 0,
              "source_pins": pins, "simplex_checks": simplex, "policy_checks": comparisons,
              "unmodeled_cost_counterexample": cost_counterexample,
              "rejected_models": rejections, "wall_ns": time.monotonic_ns()-began}
    target = Path(sys.argv[1])
    with target.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(wire(result), sort_keys=True, separators=(",", ":"))+"\n")
    print(json.dumps({"status": "PASS", "result": str(target), "simplex_cases": len(simplex),
                      "history_models": len(cases), "concrete_corners": sum(c["corner_count"] for c in comparisons),
                      "policy_evaluations": sum(c["corner_count"]*c["complete_policy_count"] for c in comparisons),
                      "rejected_models": len(rejections), "model_calls": 0}))


if __name__ == "__main__":
    main()
