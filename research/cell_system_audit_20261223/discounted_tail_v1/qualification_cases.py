"""Small, fixed deterministic fixtures and an independent infinite-value oracle."""
from fractions import Fraction as F
from itertools import product

from research.cell_system_audit_20261223.finite_future_v1.finite_future import Edge, Memory, Model
from research.cell_system_audit_20261223.moment_future_v1.moment_future import MomentBelief, TagMoments


def fixtures():
    # An evaluation cost is not included in the visible input. The fixed visible
    # next input is (observation=0, payload). Ideal memory is unchanged forever.
    return (
        ("aligned_zero", (0, 0, True), 0, (((0, 0, True), F(1)),)),
        ("opposite_pair", (1, -1, True), 1, (((-1, 1, True), F(1)),)),
        ("empty_actual", (0, 0, False), -1, (((1, -1, True), F(1)),)),
        ("hidden_pair_mixture", (0, 0, True), 1,
         (((-1, -1, True), F(1, 2)), ((1, 1, True), F(1, 2)))),
    )


def inputs(fixture):
    _, actual, payload, atoms = fixture
    values = (F(1), sum(p * int(s[2]) for s, p in atoms),
              sum(p * s[0] for s, p in atoms), sum(p * s[0] ** 2 for s, p in atoms),
              sum(p * int(s[2]) for s, p in atoms),
              sum(p * s[1] for s, p in atoms), sum(p * s[1] ** 2 for s, p in atoms))
    return dict(model=Model((Edge(0, 0, 0, payload, 0, F(1)),), 1),
                belief=MomentBelief(1, (TagMoments(0, values),)),
                memory=Memory(*actual), payload=payload)


def literal_next(state, action, payload):
    # Deliberately does not import production transition or loss.
    first, latest, valid = state
    if action == 0:
        return state, 2
    if action == 1:
        return (first if valid else payload, payload, True), 4 if valid else 5
    if action == 2:
        return (0, 0, False), 4
    raise AssertionError("fixed three-action oracle")


def literal_stage(state, action, payload, atoms, cost):
    after, calls = literal_next(state, action, payload)
    expected = sum(p * F((after[0] - ideal[0]) ** 2 + (after[1] - ideal[1]) ** 2
                         + 2 * (after[2] != ideal[2]), 10)
                   for ideal, p in atoms)
    return after, expected + cost * F(calls, 5)


def oracle(fixture, discount, cost):
    """Enumerate at most 81 stationary policies on at most four actual states.

    This exact functional-graph evaluation is an independent small-fixture
    reference. It is not a general partially observed infinite planner.
    """
    _, actual, payload, atoms = fixture
    states, cursor = [actual], 0
    while cursor < len(states):
        for action in range(3):
            after, _ = literal_next(states[cursor], action, payload)
            if after not in states:
                states.append(after)
        cursor += 1
    if not 1 <= len(states) <= 4:
        raise AssertionError("fixed oracle state bound")
    index = {state: i for i, state in enumerate(states)}
    transition = tuple(tuple((index[after], value)
                       for after, value in (literal_stage(state, a, payload, atoms, cost)
                                            for a in range(3))) for state in states)
    best = [None] * len(states)
    policy_count = 0
    for policy in product(range(3), repeat=len(states)):
        policy_count += 1
        for start in range(len(states)):
            seen, costs, current = {}, [], start
            while current not in seen:
                seen[current] = len(costs)
                following, value = transition[current][policy[current]]
                costs.append(value)
                current = following
            begin = seen[current]
            prefix = sum((discount ** t * value for t, value in enumerate(costs[:begin])), F(0))
            cycle = sum((discount ** t * value for t, value in enumerate(costs[begin:])), F(0))
            value = prefix + discount ** begin * cycle / (1 - discount ** (len(costs) - begin))
            best[start] = value if best[start] is None else min(best[start], value)
    q = tuple(tuple(value + discount * best[following] for following, value in row)
              for row in transition)
    if any(min(row) != value for row, value in zip(q, best, strict=True)):
        raise AssertionError("independent oracle Bellman identity")
    costs = q[0]
    return dict(costs=costs, action=min(range(3), key=costs.__getitem__),
                states=len(states), stationary_policies=policy_count)
