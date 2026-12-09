"""Forward law state plus an exact recursive-preference pullback expression.

A compressed current-state marginal can lose resolved utility information.
For a complete history law on a fixed tree, this expression is reconstructible
from prefix masses. Storing it explicitly is computational bookkeeping, not a
claim that full history laws are insufficient. It maps a future continuation
vector back to the original root inverse utility.
"""

from fractions import Fraction as F

from harmonic_grid import require, transform


def substitute(expression, replacements):
    tag = expression[0]
    if tag == "variable":
        return replacements.get(expression[1], expression)
    if tag == "linear":
        return tag, tuple((weight, substitute(child, replacements)) for weight, child in expression[1])
    if tag == "harmonic":
        return tag, expression[1], expression[2], substitute(expression[3], replacements)
    raise ValueError("Unknown preference expression")


def evaluate(expression, values):
    tag = expression[0]
    if tag == "variable":
        return values[expression[1]]
    if tag == "linear":
        return sum(weight * evaluate(child, values) for weight, child in expression[1])
    if tag == "harmonic":
        return transform(evaluate(expression[3], values), expression[1], expression[2])
    raise ValueError("Unknown preference expression")


def forward_state(model, complete_policy):
    """Propagate (nu, preference expression, expected cost) exactly."""
    require(set(complete_policy) == set(model.decisions), "Complete frozen policy required")
    distribution = {model.root: F(1)}
    preference = "variable", model.root
    expected_cost = [F(0)] * model.resources
    trace = []
    maximum_depth = max(node["depth"] for node in model.nodes.values())
    for depth in range(maximum_depth):
        replacements, following = {}, {}
        for key in model.decisions:
            node = model.nodes[key]
            if node["depth"] != depth:
                continue
            row_index = complete_policy[key]
            require(type(row_index) is int and 0 <= row_index < len(node["rows"]), "Policy row")
            row = node["rows"][row_index]
            terms = []
            for pa, action in zip(row, node["actions"], strict=True):
                for child, chance in action["transitions"]:
                    if pa * chance:
                        terms.append((pa * chance, ("variable", child)))
            replacements[key] = "harmonic", node["income"], node["beta"], ("linear", tuple(terms))
        for key, occupancy in distribution.items():
            node = model.nodes[key]
            if "output" in node:
                following[key] = following.get(key, F(0)) + occupancy
                continue
            require(node["depth"] == depth, "Wrong flow time")
            row = node["rows"][complete_policy[key]]
            for pa, action in zip(row, node["actions"], strict=True):
                for index, cost in enumerate(action["cost"]):
                    expected_cost[index] += occupancy * pa * cost
                for child, chance in action["transitions"]:
                    following[child] = following.get(child, F(0)) + occupancy * pa * chance
        distribution = following
        preference = substitute(preference, replacements)
        require(sum(distribution.values()) == 1, "Lost occupation mass")
        trace.append(dict(depth=depth + 1, state_law={key: str(p) for key, p in sorted(distribution.items())},
                          expected_cost=list(map(str, expected_cost))))
    law = [F(0)] * len(model.outputs)
    terminal_values = {}
    for key, node in model.nodes.items():
        if "output" in node:
            terminal_values[key] = node["inverse"]
            law[node["output"]] += distribution.get(key, F(0))
    inverse = evaluate(preference, terminal_values)
    return dict(law=tuple(law), cost=tuple(expected_cost), inverse=inverse,
                preference_expression=preference, trace=trace)
