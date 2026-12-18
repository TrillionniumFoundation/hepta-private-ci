"""A frozen five-head policy; no labels, file reads, future states or model calls."""
import math

import numpy as np

from observables import features, statistics
from policy_math import project, risk


def coefficients(value, shape):
    value = np.asarray(value, dtype=np.float64)
    if value.shape != shape or not np.isfinite(value).all():
        raise ValueError("A finite fixed-size coefficient array is required")
    return value


def scores(stats, eta, weights):
    row = features(stats, eta)
    raw = [math.fsum(float(a) * float(b) for a, b in zip(row, col, strict=True))
           for col in np.asarray(weights).T]
    return raw, [project(v, eta) for v in raw]


def child_choice(stats, eta, weights):
    raw, clipped = scores(stats, eta, coefficients(weights, (12, 2)))
    return ("finish" if clipped[0] >= clipped[1] else "continue"), raw, clipped


def decide(node, state, context, initial_noise, remaining, eta, head0, head1):
    if type(node) is not int or node not in (0, 1, 7):
        raise ValueError("Only the three registered nodes exist")
    if type(remaining) is not int or not 2 <= remaining <= 16:
        raise ValueError("Physical FINISH reserve must be available")
    eta = risk(eta)
    stats = statistics(state, context, initial_noise)
    if node == 7:
        return {"action": "finish", "new_batch_nfe": 2, "node": node,
                "remaining": remaining, "eta": eta, "statistics": stats,
                "scores": None, "reason": "Forced actual terminal delivery"}
    shape = (12, 3) if node == 0 else (12, 2)
    weights = coefficients(head0 if node == 0 else head1, shape)
    raw, clipped = scores(stats, eta, weights)
    feasible_continue = remaining >= (4 if node == 0 else 14)
    column = (2 if remaining >= 16 else 1) if node == 0 else 1
    action = "finish"
    if feasible_continue and clipped[column] > clipped[0]:
        action = "continue"
    return {"action": action, "new_batch_nfe": 2 if action == "finish" or node == 0 else 12,
            "next_node": None if action == "finish" else (1 if node == 0 else 7),
            "node": node, "remaining": remaining, "eta": eta, "statistics": stats,
            "scores": {"raw": raw, "projected": clipped, "continue_column": column,
                       "continue_feasible": feasible_continue},
            "reason": "One feasible continue value selected by budget; exact ties FINISH"}
