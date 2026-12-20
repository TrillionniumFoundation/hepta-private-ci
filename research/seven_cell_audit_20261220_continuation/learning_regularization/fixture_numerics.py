"""Fixed twelve-row algebra fixture, never the formal study generator."""

import json
import os

import numpy as np
import regularized_fit as changed
from learning_core import prepare_batch
from penalty_model import squared_norm


def data():
    index = np.arange(12 * 6 * 2, dtype=float).reshape(12, 6, 2)
    numeric = np.sin(index / 11) + 0.25 * np.cos(index / 7)
    tasks = np.repeat([0, 1], [8, 4])
    context = np.broadcast_to(np.eye(3)[tasks, None], (12, 6, 3))
    episode = np.concatenate((numeric, context), axis=2)
    labels = (np.arange(12) % 3 == 0).astype(np.int64)
    return prepare_batch(episode, labels, {0: 0.5, 1: 0.5})


def objective(pair, batch, counters):
    counters["objective_calls_started"] = counters.get("objective_calls_started", 0) + 1
    logits = changed.predict(pair, batch.episodes, batch.mem_features)
    margin = logits[:, 1] - logits[:, 0]
    ce = float(
        batch.weights @ np.logaddexp(0.0, np.where(batch.labels, -margin, margin))
    )
    norm = squared_norm([pair.mem_weight, pair.mem_bias, *pair.pred.params.values()])
    counters["objective_calls_completed"] = (
        counters.get("objective_calls_completed", 0) + 1
    )
    return ce + 0.5 * pair.pred.l2 * norm


def finite_difference(batch, output, counters):
    pair = changed.initial_pair(84037, l2=0.1)
    pair.mem_weight[:] = np.sin(np.arange(22).reshape(11, 2)) / 9
    pair.mem_bias[:] = [0.12, -0.08]
    offset = batch.mem_features @ pair.mem_weight + pair.mem_bias
    q = pair.pred
    counters["analytical_gradient_calls_started"] = 1
    _, q_gradient = q.loss_and_grads(
        batch.episodes,
        np.zeros((batch.rows, 1)),
        np.eye(2, dtype=bool)[batch.labels],
        sample_weights=batch.weights,
        logit_offset=offset,
    )
    counters["analytical_gradient_calls_completed"] = 1
    logits = changed.predict(pair, batch.episodes, batch.mem_features)
    counters["analytical_composed_forward_calls"] = 1
    margin = logits[:, 1] - logits[:, 0]
    residual = (np.exp(-np.logaddexp(0.0, -margin)) - batch.labels) * batch.weights
    dl = np.column_stack((-residual, residual))
    gradients = [
        batch.mem_features.T @ dl + 0.1 * pair.mem_weight,
        dl.sum(axis=0) + 0.1 * pair.mem_bias,
        *q_gradient.values(),
    ]
    parameters = [pair.mem_weight, pair.mem_bias, *q.params.values()]
    before, errors, epsilon = changed.pair_identity(pair), [], 1e-5
    with (output / "DERIVATIVE_TRACE.jsonl").open("x") as stream:
        for group, (parameter, gradient) in enumerate(
            zip(parameters, gradients, strict=True)
        ):
            for index in np.ndindex(parameter.shape):
                old = parameter[index]
                try:
                    parameter[index] = old + epsilon
                    plus = objective(pair, batch, counters)
                    parameter[index] = old - epsilon
                    minus = objective(pair, batch, counters)
                finally:
                    parameter[index] = old
                difference = (plus - minus) / (2 * epsilon)
                error = abs(difference - gradient[index])
                errors.append(float(error))
                counters["completed_difference_coordinates"] = len(errors)
                stream.write(
                    json.dumps(
                        {
                            "group": group,
                            "index": index,
                            "plus": plus,
                            "minus": minus,
                            "numerical": difference,
                            "analytical": float(gradient[index]),
                            "error": float(error),
                        },
                        allow_nan=False,
                    )
                    + "\n"
                )
                stream.flush()
                os.fsync(stream.fileno())
    if (
        len(errors) != 302
        or max(errors) > 2e-8
        or changed.pair_identity(pair) != before
    ):
        raise AssertionError("full-coordinate regularized derivative differs")
    return {
        "coordinates": len(errors),
        "forward_objective_evaluations": 604,
        "epsilon": epsilon,
        "maximum_absolute_difference": max(errors),
    }
