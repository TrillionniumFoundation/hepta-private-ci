"""Independent masked SVD control and a fresh-process numerical next-use API."""

import argparse
import json
from pathlib import Path
import sys
import time

import numpy as np

from experiments.verification_cell_verify1.masked_credit import (
    ObservedActionRidge,
    finite_vector,
)
from experiments.verification_cell_verify1.model_protocol import (
    canonical,
    digest,
    file_sha,
)
from experiments.verification_cell_verify1.software_service import read_pinned

from .software_credit_sources import write_json


def ordinary_svd(observations, *, parent, regularization, actions, profile):
    """Same observed targets and objective, independently augmented design."""
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    weights = np.asarray(parent, dtype=np.float64).copy()
    width = weights.shape[1]
    counts, solves, designs = [], 0, []
    seen = set()
    for row in observations:
        if row["feature_profile"] != profile or row["executed_action"] not in actions:
            raise ValueError("ordinary control must use the same feature/action basis")
        if type(row["goal_error"]) is not bool or row["outcome_sha256"] in seen:
            raise ValueError(
                "ordinary control requires distinct observed binary targets"
            )
        seen.add(row["outcome_sha256"])
    for index, action in enumerate(actions):
        rows = [row for row in observations if row["executed_action"] == action]
        counts.append(len(rows))
        if not rows:
            continue
        x = np.stack(
            [np.append(finite_vector(row["features"], width - 1), 1.0) for row in rows]
        )
        y = np.asarray([float(row["goal_error"]) for row in rows])
        augmented = np.vstack([x, np.sqrt(regularization) * np.eye(width)])
        target = np.concatenate([y, np.sqrt(regularization) * weights[index]])
        weights[index] = np.linalg.lstsq(augmented, target, rcond=None)[0]
        designs.append(dict(action=action, rows=augmented.shape[0], columns=width))
        solves += 1
    return weights, dict(
        visible_feedback=len(observations),
        observed_counts=counts,
        solve_calls=solves,
        augmented_designs=designs,
        solver_scalar_operations=None,
        cpu_ns=time.process_time_ns() - cpu,
        wall_ns=time.perf_counter_ns() - started,
        implementation="numpy.linalg.lstsq; augmented design; no shared Gram",
    )


def predict(weights, features, task_ids):
    phi = np.append(finite_vector(features, 6), 1.0)
    scores = (np.asarray(weights, dtype=np.float64) @ phi).tolist()
    selected = min(range(2), key=lambda index: (scores[index], task_ids[index]))
    return dict(
        raw_scores=scores,
        selected_index=selected,
        parameters_sha256=digest(np.asarray(weights).tolist()),
    )


def save_bound_checkpoint(
    directory, *, model, observations, weights, profile, protocol
):
    root = Path(directory)
    root.mkdir(exist_ok=False)
    state = None
    if model is not None:
        model.checkpoint(root / "observed_state.json")
        state = json.loads((root / "observed_state.json").read_text())
    payload = dict(
        schema="hepta.masked-credit-bound-checkpoint.v1",
        kind="observed_action_gram" if model is not None else "ordinary_augmented_svd",
        state=state,
        observations=observations,
        parameters=np.asarray(weights).tolist(),
        parameters_sha256=digest(np.asarray(weights).tolist()),
        parent=protocol["parent"],
        actions=protocol["actions"],
        regularization=protocol["regularization"],
        feature_profile=profile,
        feature_profile_sha256=digest(profile),
        source_sha256=file_sha(__file__),
        authority="none; research numerical state",
    )
    path = root / "checkpoint.json"
    return path, write_json(path, payload)


def restore_bound_checkpoint(path, expected_sha):
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    payload = read_pinned(path, expected_sha)
    if payload["schema"] != "hepta.masked-credit-bound-checkpoint.v1" or payload[
        "source_sha256"
    ] != file_sha(__file__):
        raise ValueError("exact bound numerical checkpoint implementation required")
    if payload["feature_profile_sha256"] != digest(payload["feature_profile"]):
        raise ValueError("bound feature/encoder basis changed")
    if payload["parameters_sha256"] != digest(payload["parameters"]):
        raise ValueError("bound numerical parameters changed")
    if payload["kind"] == "observed_action_gram":
        owner, replay = ObservedActionRidge.restore(payload["state"])
        if (
            owner.feature_profile != payload["feature_profile_sha256"]
            or owner.actions != payload["actions"]
            or owner.parent.tolist() != payload["parent"]
            or owner.regularization != payload["regularization"]
            or owner.sources != payload["observations"]
        ):
            raise ValueError(
                "restored state substituted its observed source or objective"
            )
        before = dict(owner.cost)
        weights = owner.solve()
        solve = {
            key: owner.cost[key] - before[key]
            for key in ("solve_calls", "solve_cpu_ns", "solve_wall_ns")
        }
        reconstruction = dict(replayed_updates=replay, solve=solve)
    elif payload["kind"] == "ordinary_augmented_svd":
        weights, reconstruction = ordinary_svd(
            payload["observations"],
            parent=payload["parent"],
            regularization=payload["regularization"],
            actions=payload["actions"],
            profile=payload["feature_profile_sha256"],
        )
    else:
        raise ValueError("unknown cold restoration method")
    if not np.allclose(weights, payload["parameters"], atol=1e-12, rtol=1e-12):
        raise ValueError(
            "cold reconstruction did not reproduce checkpointed predictions"
        )
    costs = dict(
        cpu_ns=time.process_time_ns() - cpu,
        wall_ns=time.perf_counter_ns() - started,
        numerical_reconstruction=reconstruction,
        newly_acquired_feedback=0,
        source_observations_replayed=len(payload["observations"]),
    )
    return payload, weights, costs


def next_use(path, expected_sha, request):
    payload, weights, costs = restore_bound_checkpoint(path, expected_sha)
    return restored_prediction(payload, weights, costs, expected_sha, request)


def restored_prediction(payload, weights, costs, expected_sha, request):
    if set(request) != {"schema", "features", "task_ids", "feature_profile_sha256"}:
        raise ValueError(
            "next-use accepts declared features and public identities only, never targets"
        )
    if (
        request["schema"] != "hepta.masked-credit-next-input.v1"
        or request["feature_profile_sha256"] != payload["feature_profile_sha256"]
    ):
        raise ValueError("next input substituted its encoder or feature profile")
    task_ids = request["task_ids"]
    if (
        len(task_ids) != 2
        or len(set(task_ids)) != 2
        or any(
            type(value) is not str
            or len(value) != 64
            or any(c not in "0123456789abcdef" for c in value)
            for value in task_ids
        )
    ):
        raise ValueError("exact two public task digests required")
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    result = dict(
        schema="hepta.masked-credit-cold-next-use.v1",
        checkpoint_sha256=expected_sha,
        feature_profile_sha256=payload["feature_profile_sha256"],
        input_sha256=digest(request),
        parent=predict(payload["parent"], request["features"], task_ids),
        updated=predict(weights, request["features"], task_ids),
        restoration_cost=costs,
        new_encoder_forwards=0,
        new_feedback_observations=0,
        source="reused exact original features; no live foundation model",
        authority="none",
    )
    result["prediction_cost"] = dict(
        cpu_ns=time.process_time_ns() - cpu,
        wall_ns=time.perf_counter_ns() - started,
        dense_dot_multiplications=28,
    )
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkpoint", required=True)
    parser.add_argument("--expected-sha", required=True)
    args = parser.parse_args()
    payload, weights, costs = restore_bound_checkpoint(
        args.checkpoint, args.expected_sha
    )
    # No outcome or reference implementation crosses this inference boundary.
    request = json.loads(sys.stdin.buffer.readline(16385))
    print(
        canonical(
            restored_prediction(payload, weights, costs, args.expected_sha, request)
        )
    )


if __name__ == "__main__":
    main()
