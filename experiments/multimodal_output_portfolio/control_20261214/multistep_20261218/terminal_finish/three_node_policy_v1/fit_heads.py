"""Two fixed ridge solves on development data; no backbone or validation fit."""
import math

import numpy as np

from observables import features, statistics
from policy import child_choice
from policy_math import TRAIN_RISK_COUNT, RIDGE, clock, continuation_target, g, outcome


def solve(design, targets):
    n = len(design)
    x, y = np.asarray(design, dtype=np.float64), np.asarray(targets, dtype=np.float64)
    if x.shape != (n, 12) or not n or y.ndim != 2 or y.shape[0] != n:
        raise ValueError("Registered fixed-feature matrix geometry required")
    if not np.isfinite(x).all() or not np.isfinite(y).all():
        raise ValueError("Finite complete training rows are required")
    penalty = np.eye(12, dtype=np.float64)
    penalty[0, 0] = 0.0
    aug_x = np.concatenate((x / math.sqrt(n), math.sqrt(RIDGE) * penalty))
    aug_y = np.concatenate((y / math.sqrt(n), np.zeros((12, y.shape[1]))))
    weights, residuals, rank, singular = np.linalg.lstsq(aug_x, aug_y, rcond=None)
    if rank != 12 or not np.isfinite(weights).all():
        raise ArithmeticError("The predeclared ridge solve is not finite and full rank")
    fitted = x @ weights
    normal = x.T @ (fitted - y) / n + RIDGE * penalty @ weights
    weights.setflags(write=False)
    return weights, {"rows": n, "features": 12, "rank": int(rank),
                     "singular_values": singular.tolist(), "residual_sums": residuals.tolist(),
                     "normal_max_abs": float(np.max(np.abs(normal))),
                     "targets": y.tolist(), "predictions": fitted.tolist(),
                     "residuals": (fitted - y).tolist()}


def fit(episodes):
    if len(episodes) != 12:
        raise ValueError("All twelve old-content cohorts are required")
    risks = [1.0 + math.cos(math.pi * (2 * j + 1) / (2 * TRAIN_RISK_COUNT))
             for j in range(TRAIN_RISK_COUNT)]
    stats = [{k: statistics(e["states"][k], e["context"], e["noise"]) for k in (0, 1, 7)}
             for e in episodes]
    x1, y1, index = [], [], []
    for episode, obs in zip(episodes, stats, strict=True):
        for eta in risks:
            x1.append(features(obs[1], eta))
            finish1 = outcome(2, episode["quality"][1])
            finish7 = outcome(2, episode["quality"][7])
            y1.append((g(eta, finish1), continuation_target(eta, 12, finish7)))
            index.append({"cohort": episode["key"], "eta": eta})
    head1, record1 = solve(x1, y1)
    x0, y0, selected = [], [], []
    d2, _ = clock(2)
    for episode, obs in zip(episodes, stats, strict=True):
        for eta in risks:
            action, raw, projected = child_choice(obs[1], eta * d2, head1)
            finish1 = outcome(2, episode["quality"][1])
            child_return = finish1 if action == "finish" else outcome(14, episode["quality"][7])
            x0.append(features(obs[0], eta))
            y0.append((g(eta, outcome(2, episode["quality"][0])),
                       continuation_target(eta, 2, finish1),
                       continuation_target(eta, 2, child_return)))
            selected.append({"cohort": episode["key"], "root_eta": eta,
                             "child_eta": eta * d2, "action": action,
                             "raw_scores": raw, "projected_scores": projected})
    head0, record0 = solve(x0, y0)
    return head0, head1, {"risk_grid": risks, "row_index": index,
                         "head1": record1, "head0": record0,
                         "old_child_decisions_for_root_targets": selected,
                         "least_squares_calls": 2, "backbone_calls": 0, "autodiff_steps": 0,
                         "effective_independent_content_batches": 1,
                         "scope": "In-sample fitted policy evaluation; no unbiasedness claim."}
