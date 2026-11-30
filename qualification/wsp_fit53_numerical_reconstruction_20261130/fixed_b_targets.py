"""New exact fixed-B Bellman targets from authenticated stored DAGs.

This computes new targets. It does not recover missing historical action files
or certify equivalence to a previous numerical execution by itself.
"""
from fractions import Fraction
import numpy as np
from exact_dag_certificate import TERMINAL, validate


def compute(graph, scores, work, budget):
    scores = np.asarray(scores)
    n = len(graph["states"])
    if scores.dtype != np.dtype("<f8") or scores.shape != (n, 6) or not np.isfinite(scores).all():
        raise ValueError("complete finite original six-score F64 matrix required")
    winners = []
    for node, mask in enumerate(graph["masks"]):
        legal = [action for action in TERMINAL if mask[action]]
        if not legal:
            raise ValueError("at least one legal fixed terminal required")
        winners.append(max(legal, key=lambda action: (float(scores[node, action]), -action)))
    work["new_exact_graph_validation_attempts"] = work.get("new_exact_graph_validation_attempts", 0) + 1
    budget()
    checked = validate(graph, winners, winners)
    work["new_exact_graph_validations_completed"] = work.get("new_exact_graph_validations_completed", 0) + 1
    n, order, initial, masks, terminal, edges, _, _ = checked
    values = [Fraction(0) for _ in range(n)]
    continuation = [[None, None, None] for _ in range(n)]
    actions, optimal = [0] * n, [[] for _ in range(n)]
    work["new_fixed_b_exact_DP_attempts"] = work.get("new_fixed_b_exact_DP_attempts", 0) + 1
    for node in reversed(order):
        budget()
        work["new_fixed_b_exact_DP_nodes"] = work.get("new_fixed_b_exact_DP_nodes", 0) + 1
        winner = winners[node]
        options = [(terminal[node][winner], -winner)]
        for action in (1, 2, 3):
            if not masks[node][action]:
                continue
            value = sum((probability * (values[after] - fee)
                         for probability, after, fee in edges[node][action - 1]), Fraction(0))
            continuation[node][action - 1] = value
            work["new_fixed_b_exact_DP_edges"] = work.get("new_fixed_b_exact_DP_edges", 0) + len(edges[node][action - 1])
            options.append((value, -action))
        values[node], negative = max(options)
        actions[node] = -negative
        optimal[node] = sorted(-action for value, action in options if value == values[node])
    work["new_fixed_b_exact_DPs_completed"] = work.get("new_fixed_b_exact_DPs_completed", 0) + 1
    return dict(values=values, continuation=continuation, actions=actions, optimal_actions=optimal,
                terminal_winners=winners, terminal_rewards=[terminal[i][winners[i]] for i in range(n)],
                initial=initial, checked_graph=checked)
