"""Declared finite-difference and exact-zero-factor fixtures; no study generator."""

import argparse
import hashlib
import json
import os
import time
from pathlib import Path

import neural_fit as original
import numpy as np
import regularized_fit as changed
from learning_core import Budget, prepare_batch
from penalty_model import squared_norm


def data():
    index = np.arange(12 * 6 * 2, dtype=float).reshape(12, 6, 2)
    numeric = np.sin(index / 11) + 0.25 * np.cos(index / 7)
    tasks = np.repeat([0, 1], [8, 4])
    context = np.broadcast_to(np.eye(3)[tasks, None], (12, 6, 3))
    episode = np.concatenate((numeric, context), axis=2)
    labels = (np.arange(12) % 3 == 0).astype(np.int64)
    return prepare_batch(episode, labels, {0: 0.5, 1: 0.5})


def objective(pair, batch):
    logits = changed.predict(pair, batch.episodes, batch.mem_features)
    margin = logits[:, 1] - logits[:, 0]
    ce = float(
        batch.weights @ np.logaddexp(0.0, np.where(batch.labels, -margin, margin))
    )
    norm = squared_norm([pair.mem_weight, pair.mem_bias, *pair.pred.params.values()])
    return ce + 0.5 * pair.pred.l2 * norm


def finite_difference(batch):
    pair = changed.initial_pair(84037, l2=0.1)
    # Nonzero deterministic MEM coordinates ensure its penalty is actually tested.
    pair.mem_weight[:] = np.sin(np.arange(22).reshape(11, 2)) / 9
    pair.mem_bias[:] = [0.12, -0.08]
    offset = batch.mem_features @ pair.mem_weight + pair.mem_bias
    q = pair.pred
    _, q_gradient = q.loss_and_grads(
        batch.episodes,
        np.zeros((batch.rows, 1)),
        np.eye(2, dtype=bool)[batch.labels],
        sample_weights=batch.weights,
        logit_offset=offset,
    )
    logits = changed.predict(pair, batch.episodes, batch.mem_features)
    margin = logits[:, 1] - logits[:, 0]
    residual = (np.exp(-np.logaddexp(0.0, -margin)) - batch.labels) * batch.weights
    dl = np.column_stack((-residual, residual))
    gradients = [
        batch.mem_features.T @ dl + 0.1 * pair.mem_weight,
        dl.sum(axis=0) + 0.1 * pair.mem_bias,
        *q_gradient.values(),
    ]
    parameters = [pair.mem_weight, pair.mem_bias, *q.params.values()]
    before = changed.pair_identity(pair)
    errors = []
    epsilon = 1e-5
    evaluations = 0
    for parameter, gradient in zip(parameters, gradients, strict=True):
        for index in np.ndindex(parameter.shape):
            old = parameter[index]
            parameter[index] = old + epsilon
            plus = objective(pair, batch)
            parameter[index] = old - epsilon
            minus = objective(pair, batch)
            parameter[index] = old
            evaluations += 2
            errors.append(abs((plus - minus) / (2 * epsilon) - gradient[index]))
    if (
        len(errors) != 302
        or max(errors) > 2e-8
        or changed.pair_identity(pair) != before
    ):
        raise AssertionError("full-coordinate regularized derivative differs")
    return {
        "coordinates": len(errors),
        "forward_objective_evaluations": evaluations,
        "epsilon": epsilon,
        "maximum_absolute_difference": max(errors),
    }


def run(output):
    start, cpu = time.perf_counter_ns(), time.process_time_ns()
    batch = data()
    receipts = {}
    for order in ("parallel_joint", "coupled_joint"):
        parent_old, parent_new = (
            original.initial_pair(84037),
            changed.initial_pair(84037),
        )
        a, old = original.fit_pair(parent_old, batch, 3, order, Budget(72, 10000000))
        b, new = changed.fit_pair(parent_new, batch, 3, order, Budget(72, 10000000))
        aa, bb = original.arrays(a), changed.arrays(b)
        if set(aa) != set(bb) or any(aa[k].tobytes() != bb[k].tobytes() for k in aa):
            raise AssertionError("zero factor changed original parameter/Adam bytes")
        if new["costs"]["dense_mac"] != old["costs"]["dense_mac"] + 302:
            raise AssertionError("zero factor added more than terminal diagnostic norm")
        regularized_parent = changed.initial_pair(84037, l2=0.1)
        parent_pin = changed.pair_identity(regularized_parent)
        candidate, regularized = changed.fit_pair(
            regularized_parent, batch, 3, order, Budget(72, 10000000)
        )
        if changed.pair_identity(regularized_parent) != parent_pin:
            raise AssertionError("source changed")
        if abs(regularized["final"]["objective"] - objective(candidate, batch)) > 1e-13:
            raise AssertionError("terminal full objective differs")
        if regularized["costs"]["dense_mac"] != new["costs"]["dense_mac"] + 906:
            raise AssertionError("penalty dot cost differs")
        for row in regularized["iterations"]:
            expected = (
                row["mem_before"] if order == "parallel_joint" else row["mem_after"]
            )
            if row["pred_peer_mem_identity"] != expected:
                raise AssertionError("updated/old peer mismatch")
        receipts[order] = {"old": old, "zero": new, "regularized": regularized}
    derivative = finite_difference(batch)
    record = {
        "status": "PASS",
        "fixture": True,
        "study_samples": 0,
        "native_calls": 0,
        "derivative": derivative,
        "receipts": receipts,
        "wall_ns": time.perf_counter_ns() - start,
        "process_cpu_ns": time.process_time_ns() - cpu,
        "scope": "fixed derivative and execution fixtures; no quality evidence",
    }
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    with (output / "RESULT.json").open("x") as stream:
        json.dump(record, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    return {
        "status": record["status"],
        "path": str(output / "RESULT.json"),
        "sha256": hashlib.sha256((output / "RESULT.json").read_bytes()).hexdigest(),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    print(json.dumps(run(parser.parse_args().output)))
