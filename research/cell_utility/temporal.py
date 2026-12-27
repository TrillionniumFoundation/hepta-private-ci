"""Post hoc grouped training-task ablation of the native Sparse mechanism."""

import argparse
import json
import os
from pathlib import Path

import numpy as np

from moments import contract, native, quantize, solve
from prefix import ACTIONS, DOMAINS, Q, project, read, root, split, task_root


def episodes(archive, domain):
    packet = {"encoder": contract(domain)["encoder_digest"], "episodes": []}
    steps, allowed = [], None
    for teacher in ("gpt", "claude"):
        tasks, records = read(archive, domain, teacher)
        train = set(split(tasks)[0])
        if allowed is not None and train != allowed:
            raise ValueError("different task groups")
        allowed = train
        for record in records:
            key = task_root(domain, record["task_id"])
            if key not in train or record["reward_info"]["reward"] != 1:
                continue
            seq = list(project(domain, teacher, record))
            if seq:
                scope = root(["sparse-v1", domain, teacher, key, record["trial"]])
                packet["episodes"].append({"scope": scope, "features": [s.x for s in seq]})
                steps.extend(seq)
    if not steps or len({s.sample for s in steps}) != len(steps):
        raise ValueError("invalid sample inventory")
    return packet, steps


def half(a):
    """Exact ties-to-even for nonnegative integer Q24 values divided by two."""
    return (a // 2) + ((a % 4) == 3)


def reference(packet, trace):
    activations, projections, dense, lag = [], [], [], []
    for episode in packet["episodes"]:
        old = np.zeros(64, dtype=np.int64)
        previous = np.zeros(64, dtype=np.int64)
        for bits in episode["features"]:
            bits = np.array(bits, dtype=np.int64)
            current = bits * (Q // 2)
            old = current + half(old) if trace else current
            keep = np.argsort(-old, kind="stable")[:12]
            active = np.zeros(64, dtype=np.int64)
            active[keep] = old[keep]
            activations.append(active)
            projections.append(int((bits * half(active)).sum() > 4 * Q))
            dense.append(old)
            lag.append(previous)
            previous = current
    return np.array(activations), projections, np.array(dense), np.array(lag)


def features(binary, packet):
    results = native(binary, packet)
    matrices, audit = {}, {}
    for name in ("memoryless", "trace"):
        result = results[name]
        output = np.array(result["activations"], dtype=np.int64)
        expected, projected, dense, lag = reference(packet, name == "trace")
        if not np.array_equal(output, expected) or result["projections"] != projected:
            raise ValueError("native tick disagrees with integer recurrence")
        if len(result["terminal"]) != len(packet["episodes"]):
            raise ValueError("missing terminal state")
        matrices[name] = output / Q
        audit[name] = dict(config=result["config"], terminal_root=root(result["terminal"]),
                           activations_root=root(result["activations"]),
                           eligibility_projections=sum(projected), ticks=len(output))
        if name == "trace":
            matrices.update(dense_ema=dense / Q, previous=lag / Q)
    return matrices, audit


def evaluate(x, y, groups, split_heads):
    """One out-of-fold prediction per row. Report per-task mean, counting ties as misses."""
    prediction = np.full(len(x), -2)
    for k in range(4):
        for mask in ([x[:, 0] == 0, x[:, 0] == 1] if split_heads else [np.ones(len(x), bool)]):
            train = mask & (groups % 4 != k)
            valid = mask & (groups % 4 == k)
            if not train.any() or not valid.any():
                raise ValueError("empty fitting or validation partition")
            z = x[train]
            w = np.asarray(quantize(solve(z.T @ z, z.T @ y[train])), dtype=np.int64)
            # All inputs are Q24 dyadics. Compare full integer accumulators.
            q = np.rint(x[valid] * Q).astype(np.int64)
            values = q @ w.T
            unique = (values == values.max(axis=1, keepdims=True)).sum(axis=1) == 1
            prediction[valid] = np.where(unique, values.argmax(axis=1), -1)
    if (prediction == -2).any():
        raise ValueError("unscored input")
    correct = prediction == y.argmax(axis=1)
    return np.bincount(groups, weights=correct) / np.bincount(groups), int((prediction == -1).sum())


def analyze(binary, archive, domain):
    packet, steps = episodes(archive, domain)
    extra, audit = features(binary, packet)
    x = np.asarray([s.x for s in steps], dtype=float)
    y = np.eye(len(ACTIONS[domain]))[[s.y for s in steps]]
    tasks, groups = np.unique([s.source for s in steps], return_inverse=True)
    result = {}
    for name in ("pooled", "speaker"):
        accuracies, ties = {}, {}
        for key, m in {"prefix": x[:, :0], **extra}.items():
            design = np.column_stack([x, m, np.ones(len(x))])
            accuracies[key], ties[key] = evaluate(design, y, groups, name == "speaker")
        result[name] = {}
        for key, acc in accuracies.items():
            delta = accuracies["trace"] - acc
            result[name][key] = {
                "macro": float(acc.mean()), "ties": ties[key],
                "trace_delta": float(delta.mean()), "wins": int(sum(delta > 0)),
                "losses": int(sum(delta < 0)), "equal": int(sum(delta == 0)),
                "fold_means": [float(acc[k::4].mean()) for k in range(4)]
            }
    return dict(tasks=len(tasks), episodes=len(packet["episodes"]), rows=len(steps),
                audit=audit, results=result, packet_root=root(packet))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    args = parser.parse_args()
    output = {d: analyze(args.binary.resolve(), os.environ["TAU"], d) for d in DOMAINS}
    print(json.dumps(output, sort_keys=True, allow_nan=False, indent=2))
