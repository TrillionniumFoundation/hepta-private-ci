"""Exact derivatives in a finite four-scalar conditional generator.

This mathematical example enumerates every context and failure atom.
It is not a natural-media generator or a full-model performance benchmark.
"""

import numpy as np

RISK = 1.25
FAILURE_LOSS = 0.8
LOWER = np.array([0.05] + [0.25] * 4 + [-1.0] * 4)
UPPER = np.array([2.0] + [4.0] * 4 + [1.0] * 4)


def atoms(parameters, contexts):
    """Exact joint probabilities, rewards, and parameter derivatives."""
    p = np.asarray(parameters, dtype=float)
    x = np.asarray(contexts, dtype=float)
    if p.shape != (9,) or x.ndim != 1 or len(x) == 0:
        raise ValueError("nine parameters and nonempty contexts required")
    h = np.tanh(p[0] * x)
    dh = x * (1.0 - h * h)
    output = np.tanh(h[:, None] * p[None, 1:5] + p[None, 5:9])
    target = np.tanh(
        x[:, None] * np.array([1.4, 1.1, 0.8, 1.7])
        + np.array([-0.1, 0.1, 0.0, 0.2])
    )
    error = output - target
    collective_error = error.sum(axis=1)
    quality = 1.0 - 0.12 * (error * error).sum(axis=1) - 0.08 * collective_error**2
    dq_dy = -0.24 * error - 0.16 * collective_error[:, None]
    local = dq_dy * (1.0 - output * output)
    dquality = np.zeros((len(x), 9))
    dquality[:, 0] = (local * p[None, 1:5]).sum(axis=1) * dh
    dquality[:, 1:5] = local * h[:, None]
    dquality[:, 5:9] = local
    failure_probability = 1.0 / (1.0 + np.exp(-(4.0 * h - 3.0)))
    dq = 4.0 * failure_probability * (1.0 - failure_probability) * dh
    probability = np.stack((1.0 - failure_probability, failure_probability), axis=1) / len(x)
    outcome = np.stack((quality, quality - FAILURE_LOSS), axis=1)
    dlogp = np.zeros((len(x), 2, 9))
    dlogp[:, 0, 0] = -dq / (1.0 - failure_probability)
    dlogp[:, 1, 0] = dq / failure_probability
    doutcome = np.repeat(dquality[:, None, :], 2, axis=1)
    return probability, outcome, doutcome, dlogp, output, target


def evaluate(parameters, contexts):
    probability, outcome, doutcome, dlogp, output, target = atoms(parameters, contexts)
    exponent = -RISK * outcome
    offset = exponent.max()
    weighted = probability * np.exp(exponent - offset)
    normalizer = weighted.sum()
    tilted = weighted / normalizer
    path = (tilted[:, :, None] * doutcome).sum(axis=(0, 1))
    score = -(tilted[:, :, None] * dlogp).sum(axis=(0, 1)) / RISK
    return {
        "ce": float(-(np.log(normalizer) + offset) / RISK),
        "gradient": path + score,
        "path_gradient": path,
        "score_gradient": score,
        "mean_quality": float(np.mean(outcome[:, 0])),
        "mean_failure_probability": float(probability[:, 1].sum()),
        "mean_squared_output_error": float(np.mean((output - target) ** 2)),
    }


def numerical_gradient(parameters, contexts, step=1e-5):
    gradient = np.zeros(9)
    for j in range(9):
        displacement = np.zeros(9)
        displacement[j] = step
        gradient[j] = (
            -evaluate(parameters + 2 * displacement, contexts)["ce"]
            + 8 * evaluate(parameters + displacement, contexts)["ce"]
            - 8 * evaluate(parameters - displacement, contexts)["ce"]
            + evaluate(parameters - 2 * displacement, contexts)["ce"]
        ) / (12 * step)
    return gradient


def train(initial, contexts, method, steps, learning_rate):
    if method not in ("full", "frozen_probability"):
        raise ValueError("unknown derivative")
    p = np.array(initial, dtype=float)
    trajectory = []
    for iteration in range(steps + 1):
        result = evaluate(p, contexts)
        trajectory.append({"iteration": iteration, "ce": result["ce"], "parameters": p.tolist()})
        if iteration != steps:
            key = "gradient" if method == "full" else "path_gradient"
            p = np.clip(p + learning_rate * result[key], LOWER, UPPER)
    return p, trajectory
