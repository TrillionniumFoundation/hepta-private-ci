"""Exact causal verification of fixed terminal interventions; no candidate search."""
from fractions import Fraction


def charge(work, name, amount=1):
    work[name] = work.get(name, 0) + amount


def certify_absorption(graph, old_actions, new_actions, target, exact, work, budget):
    budget()
    charge(work, "independent_exact_graph_validation_calls")
    n, order, initial, _, terminal, edges, _, _ = exact.validate(graph, old_actions, new_actions)
    charge(work, "independent_old_dp_started")
    old_values = [Fraction(0) for _ in range(n)]
    for node in reversed(order):
        budget(); charge(work, "independent_old_dp_rows")
        action = old_actions[node]
        old_values[node] = terminal[node][action] if action in (0, 4, 5) else sum(
            (p * (old_values[after] - fee) for p, after, fee in edges[node][action - 1]),
            Fraction(0))
    charge(work, "independent_old_dp_completed")
    occupancies = []
    for actions in (old_actions, new_actions):
        charge(work, "independent_occupancy_started")
        occupancy = [Fraction(0) for _ in range(n)]
        occupancy[initial] = Fraction(1)
        for node in order:
            budget(); charge(work, "independent_occupancy_rows")
            if actions[node] not in (0, 4, 5):
                for p, after, _ in edges[node][actions[node] - 1]:
                    charge(work, "independent_occupancy_edges")
                    occupancy[after] += occupancy[node] * p
        occupancies.append(occupancy)
        charge(work, "independent_occupancy_completed")
    old_d, new_d = occupancies
    changed = [i for i in range(n) if old_d[i] > 0 and old_actions[i] != new_actions[i]]
    if changed != ([] if target is None else [target]):
        raise ValueError("fixed old-positive-occupancy change set does not match")
    if target is not None and new_actions[target] not in (4, 5):
        raise ValueError("the fixed changed action must terminate")
    if any(new > old for old, new in zip(old_d, new_d)):
        raise ArithmeticError("terminal absorption unexpectedly created occupancy")
    advantage, expected = Fraction(0), Fraction(0)
    if target is not None:
        if new_d[target] != old_d[target]:
            raise ArithmeticError("target occupancy changed before absorption")
        advantage = terminal[target][new_actions[target]] - old_values[target]
        expected = old_d[target] * advantage
        if advantage <= 0 or expected <= 0:
            raise ValueError("fixed selected terminal intervention is not exactly beneficial")
    budget()
    charge(work, "full_exact_certificate_attempted")
    certificate = exact.certify(graph, old_actions, new_actions)
    charge(work, "full_exact_certificate_completed")
    charge(work, "checker_policy_DPs_completed", certificate["exact_policy_DPs"])
    charge(work, "checker_occupancy_completed", certificate["exact_candidate_occupancy_passes"])
    pair = certificate["initial_delta"]
    delta = Fraction(int(pair["numerator"]), int(pair["denominator"]))
    if delta != expected or certificate["reached_negative_advantage_nodes"]:
        raise ArithmeticError("exact full-policy effect differs from fixed absorption identity")
    return dict(exact=certificate, changed_old_positive_nodes=changed,
        old_target_occupancy=None if target is None else exact.pair(old_d[target]),
        terminal_advantage=exact.pair(advantage), absorption_effect=exact.pair(expected),
        candidate_occupancy_never_increases=True, no_new_reachable_nodes=True)
