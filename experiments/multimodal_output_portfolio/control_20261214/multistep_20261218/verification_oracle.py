"""Independent <=3-step two-state oracle for the registered joint-CE profile.

Only explicit Decimal recursion evaluates policy trees. All fixture inputs are
exact decimal strings. This module performs no file writes or experiments on import. Enumerated deterministic policies are complete binary history trees,
including entries made unreachable by stop. No training or media is performed.
"""
from __future__ import annotations

from decimal import Decimal

D = Decimal
FIXTURE = {
    "precision": 80,
    "horizon": 3,
    "initial_state": 0,
    "terminal_quality": ["0", "1"],
    "emit_fee": "0.05",
    "refine_fee": ["0.06", "0.12"],
    "transition": [["0.25", "0.75"], ["0.6", "0.4"]],
    "rho_by_remaining": [["0.4", "1.5"], ["1.2", "0.6"], ["0.8", "1.8"]],
    "discount_by_remaining": [["0.9", "0.8"], ["0.7", "0.95"], ["0.85", "0.75"]],
    "refine_probability_by_remaining": [["0.65", "0.35"], ["0.8", "0.25"], ["0.7", "0.4"]],
    "modeled_refine_work": 1,
    "modeled_emit_work": 1,
}


def ce_decimal(values, probabilities, rho):
    assert len(values) == len(probabilities) and values
    assert all(p >= 0 for p in probabilities)
    assert sum(probabilities, D(0)) == 1
    assert rho >= 0
    if rho == 0:
        return sum((p * x for p, x in zip(probabilities, values)), D(0))
    return -sum((p * (-rho * x).exp() for p, x in zip(probabilities, values)), D(0)).ln() / rho


def fixture_decimal(fixture=FIXTURE):
    return {
        "g": [D(x) - D(fixture["emit_fee"]) for x in fixture["terminal_quality"]],
        "c": [D(x) for x in fixture["refine_fee"]],
        "p": [[D(x) for x in row] for row in fixture["transition"]],
        "rho": [[D(x) for x in row] for row in fixture["rho_by_remaining"]],
        "d": [[D(x) for x in row] for row in fixture["discount_by_remaining"]],
        "pi": [[D(x) for x in row] for row in fixture["refine_probability_by_remaining"]],
    }


def policy_tree_value(model, remaining, state, decisions=None, node=0):
    """Direct tree recursion. decisions=None uses the frozen randomized policy.

    A deterministic tree stores stop/refine bits in heap order. On refinement,
    the children represent actual successor states 0 and 1, not action choices.
    """
    if remaining == 0:
        return model["g"][state]
    refine = model["pi"][remaining - 1][state] if decisions is None else D(decisions[node])
    if refine == 0:
        return model["g"][state]
    rho = model["rho"][remaining - 1][state]
    discount = model["d"][remaining - 1][state]
    values, probabilities = [model["g"][state]], [1 - refine]
    for successor in range(2):
        child = policy_tree_value(model, remaining - 1, successor, decisions, 2 * node + 1 + successor)
        values.append(-model["c"][state] + discount * child)
        probabilities.append(refine * model["p"][state][successor])
    return ce_decimal(values, probabilities, rho)


def physical_paths(model, remaining, state):
    """Explicit physical law; reward discounts never change work or path mass."""
    if remaining == 0:
        return [(D(1), model["g"][state], 1, state)]
    refine = model["pi"][remaining - 1][state]
    discount = model["d"][remaining - 1][state]
    paths = [(1 - refine, model["g"][state], 1, state)]
    for successor in range(2):
        for probability, payoff, work, terminal in physical_paths(model, remaining - 1, successor):
            paths.append((refine * model["p"][state][successor] * probability,
                          -model["c"][state] + discount * payoff, 1 + work, terminal))
    return paths


def equivalence_counterexample():
    rho, discount, cost, stop = D("1.3"), D("0.6"), D("0.2"), D("0.1")
    future, environment, policy = [D("-0.4"), D("1.2")], [D("0.3"), D("0.7")], [D("0.4"), D("0.6")]
    joint = ce_decimal([stop] + [-cost + discount * x for x in future],
                       [policy[0]] + [policy[1] * p for p in environment], rho)
    proper_refine = -cost + discount * ce_decimal(future, environment, rho * discount)
    wrong_refine = -cost + discount * ce_decimal(future, environment, rho)
    factored = ce_decimal([stop, proper_refine], policy, rho)
    wrong = ce_decimal([stop, wrong_refine], policy, rho)
    assert abs(joint - factored) < D("1e-75")
    assert abs(joint - wrong) > D("0.01")
    return {"rho": str(rho), "discount": str(discount), "eta_env_correct": str(rho * discount),
            "joint_value": str(joint), "proper_factored_value": str(factored),
            "wrong_same_eta_value": str(wrong), "factorization_error": str(abs(joint - factored)),
            "wrong_target_gap": str(joint - wrong)}

