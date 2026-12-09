"""Constructed negative control for claimed improvement of an update rule across generations."""
import hashlib
import inspect
import json
import math
import time


L2, RATE = 1 / 16, 1 / 4
TARGET = 1 / 5
CHECKPOINTS = (0, 4, 8, 12)
MATCHED_BUDGET = 12


def objective(theta, z, y):
    s = theta[0] * z[0] + theta[1] * z[1]
    return max(s, 0) + math.log1p(math.exp(-abs(s))) - y * s + L2 * sum(w*w for w in theta) / 2


def update(theta, z, y):
    s = theta[0] * z[0] + theta[1] * z[1]
    p = 1 / (1 + math.exp(-s)) if s >= 0 else math.exp(s) / (1 + math.exp(s))
    rate = min(RATE, 1 / (L2 + (z[0]*z[0] + z[1]*z[1]) / 4))
    return tuple(w - rate*((p-y)*coordinate + L2*w) for w, coordinate in zip(theta, z))


def advance(start, row, label, count):
    w = start
    for _ in range(count):
        w = update(w, row, label)
    return w


def run():
    start, cpu = time.perf_counter_ns(), time.process_time_ns()
    row = (1.0, 1.0)
    cold = (0.0, 0.0)
    warm_results = []
    for prior_steps in CHECKPOINTS:
        theta = advance(cold, row, 1, prior_steps)
        initial = objective(theta, row, 1)
        steps = 0
        while objective(theta, row, 1) > TARGET and steps < 128:
            theta = update(theta, row, 1)
            steps += 1
        assert objective(theta, row, 1) <= TARGET
        warm_results.append({"inherited_steps": prior_steps, "start_objective": initial,
                             "additional_updates_to_same_threshold": steps,
                             "total_updates_charged": prior_steps + steps})
    assert len({r["total_updates_charged"] for r in warm_results}) == 1
    matched = []
    for label, feature in ((0, -0.75), (1, 1.5), (0, 0.125), (1, -2.0)):
        new_row = (feature, 1.0)
        identical_start = advance(cold, row, 1, 8)
        before = objective(identical_start, new_row, label)
        measured = []
        for _ in ("parent", "descendant"):
            final = advance(identical_start, new_row, label, MATCHED_BUDGET)
            measured.append(before - objective(final, new_row, label))
        assert measured[0] == measured[1]
        matched.append({"constructed_feature": feature, "label": label,
                        "updates_per_arm": MATCHED_BUDGET, "paired_gain_difference": measured[1] - measured[0]})
    return {"schema": "hepta.fixed-operator-generational-attribution-control.v1",
            "update_source_sha256": hashlib.sha256(inspect.getsource(update).encode()).hexdigest(),
            "regularization": L2, "requested_rate": RATE, "target": TARGET,
            "warm_unmatched_start": warm_results, "matched_operator_comparisons": matched,
            "actual_models_used": 0, "learned_update_rules": 0, "scientific_n": 0,
            "wall_ns": time.perf_counter_ns()-start, "cpu_ns": time.process_time_ns()-cpu}


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, indent=2))
