"""Six frozen passive cases and an independent full-state fixed-HOLD reference.

This reference evaluates one prescribed policy; the runtime never imports it.
"""
from fractions import Fraction as F

from research.cell_system_audit_20261223.finite_future_v1.finite_future import (
    Belief, Edge, Hidden, Memory, Model,
)
from research.cell_system_audit_20261223.moment_future_v1.moment_future import from_belief


def cases():
    empty = (0, 0, False)

    def package(name, scale, edges, atoms, actual, payload):
        model = Model(tuple(Edge(*e) for e in sorted(edges)), scale)
        posterior = Belief(tuple(sorted((Hidden(tag, Memory(*memory)), mass)
                                       for tag, memory, mass in atoms)))
        return dict(name=name, model=model, full=posterior,
                    belief=from_belief(posterior, scale),
                    memory=Memory(*actual), payload=payload)

    return (
        package("write_reset", 2,
                [(0, 0, 1, -2, 0, F(1, 2)), (0, 0, 2, 0, 0, F(1, 2))],
                [(0, empty, F(1, 2)), (0, (2, -1, True), F(1, 2))],
                (1, -1, True), -2),
        package("hidden_same_observation", 1,
                [(0, 1, 0, 0, 0, F(1, 3)), (0, 1, 1, 1, 0, F(2, 3)),
                 (1, 0, 0, 0, 0, F(1, 4)), (1, 0, 1, -1, 0, F(1, 4)),
                 (1, 0, 2, 0, 0, F(1, 2))],
                [(0, empty, F(1, 3)), (1, (1, -1, True), F(2, 3))],
                (-1, 1, True), 1),
        package("initially_absent_reachable_tags", 1,
                [(0, 1, 1, 1, 0, F(1)),
                 (1, 2, 0, 0, 0, F(1, 2)), (1, 2, 2, 0, 0, F(1, 2)),
                 (2, 2, 1, -1, 0, F(1)), (7, 7, 0, 0, 0, F(1))],
                [(0, empty, F(1))], empty, 1),
        package("eight_signed_cycle_tags", 1,
                [(tag, (tag+1) % 8, event,
                  (-1 if tag % 2 else 1) if event == 1 else 0, 0, F(1, 3))
                 for tag in range(8) for event in range(3)],
                [(0, empty, F(1, 3)), (7, (1, -1, True), F(2, 3))],
                (-1, -1, True), 1),
        package("max_scale_reset", 2048, [(0, 0, 2, 0, 0, F(1))],
                [(0, (-2048, 2048, True), F(2, 5)), (0, empty, F(3, 5))],
                (2048, -2048, True), -2048),
        package("unreachable_declared_classes", 2,
                [(0, 0, 0, 0, 0, F(1)), (1, 1, 1, 2, 0, F(1)),
                 (3, 3, 2, 0, 0, F(1))],
                [(0, (-2, 1, True), F(1, 129)),
                 (0, (2, -1, True), F(128, 129))], (0, 0, True), 2),
    )


def literal_move(memory, action, payload):
    first, latest, valid = memory
    if action == 0:
        return memory, 2
    if action == 1:
        return (first if valid else payload, payload, True), 4 if valid else 5
    if action == 2:
        return (0, 0, False), 4
    raise AssertionError("three fixed memory operations")


def fixed_hold_reference(case, gamma, cost):
    """Exact literal-state occupancy, bounded to these six cases and 48 states.

    Uses full memory triples and ordinary forward elimination/back substitution,
    independently of the runtime's six moment equations and Gauss-Jordan code.
    """
    initial = {(s.tag, (s.ideal.first, s.ideal.latest, s.ideal.valid)): p
               for s, p in case["full"].mass}
    states, transitions, cursor = sorted(initial), {}, 0
    while cursor < len(states):
        state, following = states[cursor], {}
        for edge in case["model"].edges:
            if edge.source == state[0]:
                moved, _ = literal_move(state[1], edge.event, edge.payload)
                key = (edge.target, moved)
                following[key] = following.get(key, F(0)) + edge.probability
                if key not in states:
                    states.append(key)
        assert sum(following.values(), F(0)) == 1
        transitions[state] = following
        cursor += 1
        assert len(states) <= 48, "frozen reference domain"
    n = len(states)
    index = {s: i for i, s in enumerate(states)}
    matrix = [[F(i == j) for j in range(n)] + [initial.get(s, F(0))]
              for i, s in enumerate(states)]
    for source, successors in transitions.items():
        for target, probability in successors.items():
            matrix[index[target]][index[source]] -= gamma*probability
    for column in range(n):
        pivot = next(row for row in range(column, n) if matrix[row][column])
        matrix[column], matrix[pivot] = matrix[pivot], matrix[column]
        for row in range(column+1, n):
            coefficient = matrix[row][column] / matrix[column][column]
            if coefficient:
                for j in range(column, n+1):
                    matrix[row][j] -= coefficient*matrix[column][j]
    occupancy = [F(0)]*n
    for row in range(n-1, -1, -1):
        occupancy[row] = (matrix[row][-1] - sum(
            (matrix[row][j]*occupancy[j] for j in range(row+1, n)), F(0))) / matrix[row][row]
    assert sum(occupancy, F(0)) == 1/(1-gamma)
    actual = case["memory"]
    actual = (actual.first, actual.latest, actual.valid)
    values = []
    for action in range(3):
        after, calls = literal_move(actual, action, case["payload"])
        value = F(0)
        for (_, ideal), mass in zip(states, occupancy, strict=True):
            query = (F((after[0]-ideal[0])**2 + (after[1]-ideal[1])**2,
                       10*case["model"].payload_scale**2)
                     + F(2*int(after[2] != ideal[2]), 10))
            value += mass*(query + F(2, 5)*cost)
        values.append(value + F(calls-2, 5)*cost)
    moments = {}
    for (tag, ideal), mass in zip(states, occupancy, strict=True):
        row = moments.setdefault(tag, [F(0)]*7)
        raw = (1, int(ideal[2]), ideal[0], ideal[0]**2,
               int(ideal[2]), ideal[1], ideal[1]**2)
        for i, value in enumerate(raw):
            row[i] += mass*value
    return dict(costs=tuple(values), occupancy=moments, full_states=n)
