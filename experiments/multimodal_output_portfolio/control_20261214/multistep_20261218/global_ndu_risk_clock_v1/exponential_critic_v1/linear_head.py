"""One fixed-feature linear least-squares solve; no backbone or autodiff."""
import math

import numpy as np

from transformed import g, project_terminal, risk


NAMES = ("safe", "risky")


def features(eta):
    x = risk(eta) - 1.0
    values = [1.0, x]
    for _ in range(2, 9):
        values.append(2.0 * x * values[-1] - values[-2])
    return values


def predict(coefficients, eta, column):
    total = 0.0
    for weight, feature in zip(coefficients[:, column], features(eta), strict=True):
        total = total + float(weight) * feature
    return total


def fit_heads(actions):
    if tuple(action.name for action in actions) != NAMES:
        raise ValueError("The two frozen terminal actions in source order are required")
    points = [1.0 + math.cos(math.pi * (2 * j + 1) / 128) for j in range(64)]
    design = np.array([features(eta) for eta in points], dtype=np.float64)
    targets = np.array([
        [math.fsum(atom.probability * g(eta, atom.reward) for atom in action.atoms)
         for action in actions] for eta in points], dtype=np.float64)
    coefficients, residuals, rank, singular = np.linalg.lstsq(design, targets, rcond=None)
    if (rank != 9 or coefficients.shape != (9, 2)
            or not np.isfinite(coefficients).all()
            or any(math.fsum(abs(float(x)) for x in coefficients[:, j]) > 2 ** 20 for j in range(2))):
        raise ArithmeticError("The registered finite full-rank linear head was not obtained")
    predicted = np.array([[predict(coefficients, eta, j) for j in range(2)] for eta in points])
    errors = predicted - targets
    normal = [[math.fsum(float(design[i, k]) * float(errors[i, j]) for i in range(64))
               for j in range(2)] for k in range(9)]
    return coefficients, {
        "training_risks": points, "training_targets": targets.tolist(),
        "training_predictions": predicted.tolist(), "training_residuals": errors.tolist(),
        "coefficients": coefficients.tolist(), "rank": int(rank),
        "singular_values": singular.tolist(), "lstsq_residual_sums": residuals.tolist(),
        "normal_equation_residual": normal,
        "normal_equation_max_abs": max(abs(x) for row in normal for x in row),
        "least_squares_calls": 1, "autodiff_steps": 0, "backbone_calls": 0,
        "labels": "Complete known-law expectations; not sampled returns or new tasks.",
    }


def choose_policy(controller, coefficients, budget, eta):
    eta = risk(eta)
    roots = controller.actions("root", budget)
    if len(roots) != 1 or roots[0].name != "observe":
        raise ValueError("A pathwise feasible registered observation root is required")
    policy, decisions = {"root": "observe"}, []
    for atom in roots[0].atoms:
        remaining, child_eta = budget - atom.cost, eta * atom.discount
        candidates = []
        for action in controller.actions(atom.successor, remaining):
            column = NAMES.index(action.name)
            raw = predict(coefficients, child_eta, column)
            value, projection = project_terminal(raw, child_eta)
            candidates.append({"action": action.name, "raw_u": raw, "projected_u": value,
                               "projection": projection})
        if not candidates:
            raise ValueError("Every realized branch must admit physical completion")
        chosen = max(candidates, key=lambda row: row["projected_u"])
        policy[atom.successor] = chosen["action"]
        decisions.append({"node": atom.successor, "remaining_budget": remaining,
                          "effective_eta": child_eta, "discount": atom.discount,
                          "candidates": candidates, "chosen": chosen["action"]})
    return policy, decisions
