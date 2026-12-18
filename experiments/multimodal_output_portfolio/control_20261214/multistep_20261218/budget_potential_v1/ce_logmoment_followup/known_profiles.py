"""Fixed law inputs and two-layer CE dynamic programming; no content or fitting."""
from fractions import Fraction
from itertools import product
import math
from case_laws import build_tree, policies, serial_tree
import direct_ce as backend

ETAS = (0.0, 1e-20, 1e-14, 1e-10, 0.125, 1.0, 2.0, 16.0)


def profiles():
    axes = (ETAS, (Fraction(0), Fraction(1, 4)),
            ("zero", "log2_over32"), ("ordinary", "coupled"))
    for index, (eta, rate, clock, mode) in enumerate(product(*axes)):
        yield {"id": index, "eta": eta, "rate": rate, "lower": Fraction(1, 4),
               "budget": Fraction(8), "clock": clock, "mode": mode,
               "kappa": 0.0 if clock == "zero" else math.log(2.0)/32.0}


def atoms(spec, budget, edges, shifted=False):
    result = []
    for edge in edges:
        reward = edge.reward
        if shifted:
            p = spec["rate"]*budget+spec["lower"]
            after = spec["rate"]*edge.next_budget+spec["lower"]
            reward = float(Fraction.from_float(reward)+p-
                           Fraction.from_float(edge.discount)*after)
        result.append(backend.Atom(edge.probability, reward, edge.discount,
                                   edge.cost, edge.next_budget, edge))
    return result


def terminal(spec, edge, shifted):
    value = Fraction.from_float(edge.quality)
    if shifted:
        value += spec["rate"]*edge.next_budget+spec["lower"]
    return float(value)


def solve(spec, tree, policy=None, shifted=False, biases=False):
    choices, child_scores = {}, {}
    def continuation(edge, budget, eta):
        if edge.child is None:
            return terminal(spec, edge, shifted)
        expected, actions = tree["children"][edge.child]
        if budget != expected:
            raise ValueError("Child physical budget identity changed")
        admissible = (0, 1) if policy is None else (
            policy[1] if edge.child.endswith("0") else policy[2],)
        values = {}
        for action in admissible:
            value = backend.backup(eta, budget, atoms(spec, budget, actions[action], shifted),
                                   continuation).ce
            if biases:
                value += (1 if action == 0 else -1)/32
            values[action] = value
        choice = max(values, key=values.get)
        choices[edge.child] = choice
        child_scores[edge.child] = {"eta_hex": eta.hex(), "scores": values}
        return values[choice]
    names = tuple(tree["root"]) if policy is None else (policy[0],)
    raw, scores = {}, {}
    for name in names:
        raw[name] = backend.backup(spec["eta"], spec["budget"],
                                  atoms(spec, spec["budget"], tree["root"][name], shifted),
                                  continuation)
        scores[name] = raw[name].ce
        if biases:
            scores[name] += (1 if name == "A" else -1)/16
    chosen = max(scores, key=scores.get)
    selected = (chosen, None, None) if chosen == "finish" else (
        chosen, choices.get(chosen+"0", 0), choices.get(chosen+"1", 0))
    return {"ce": scores[chosen], "log_moment": raw[chosen].log_moment,
            "policy": selected, "root_scores": scores, "children": child_scores,
            "branches": {name: value.branch for name, value in raw.items()}}


def groups(spec, tree):
    result = [(spec["budget"], edges) for edges in tree["root"].values()]
    for budget, actions in tree["children"].values():
        result.extend((budget, edges) for edges in actions)
    return result


def admission(spec, tree):
    laws = groups(spec, tree)
    for budget, edges in laws:
        backend.admitted_atoms(budget, atoms(spec, budget, edges))
        for edge in edges:
            if not -spec["rate"]*edge.cost <= Fraction.from_float(edge.reward) <= 0:
                raise ValueError("Registered reward support violated")
            if edge.child is None and not -spec["lower"] <= edge.quality <= 1:
                raise ValueError("Registered terminal quality support violated")
    return serial_tree(spec, tree), len(laws)


def beta(spec, tree):
    return max(edge.discount for _, edges in groups(spec, tree) for edge in edges)


def operator_with_constant(spec, tree, value):
    def continuation(edge, budget, eta):
        return edge.quality if edge.child is None else value
    return max(backend.backup(spec["eta"], spec["budget"],
                              atoms(spec, spec["budget"], edges), continuation).ce
               for edges in tree["root"].values())
