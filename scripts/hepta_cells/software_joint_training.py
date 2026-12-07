"""TRAIN-trace linear steps and checkpointed joint old-task descent guards."""

import hashlib
import json
import time

import numpy as np

from .retention import training_mac
from .software_retention import BoundSoftwareBank, canonical, digest
from .software_training import forward_mac, optimizer_state


SCHEMA = "hepta.software-joint-train-optimizer.v1"
EXTRA = {
    "initial_rates",
    "guard_contexts",
    "current_context",
    "old_reference_mse",
    "retention_tolerance",
    "training_sha256",
    "current_train_mse",
    "model_digest",
    "rate_rule",
    "initial_trace_dense_mac",
}


def checked_joint_state(value):
    base = optimizer_state(
        value["schedule"],
        rate=value["initial_rate"],
        max_backtracks=value["max_backtracks"],
        cursor=value["update_cursor"],
        geometry=value["geometry"],
    )
    if set(value) != set(base) | EXTRA or value["schema"] != SCHEMA:
        raise ValueError("complete versioned joint-TRAIN optimizer required")
    guards = value["guard_contexts"]
    if (
        not isinstance(guards, list)
        or not 1 <= len(guards) <= 32
        or len(set(guards)) != len(guards)
        or any(type(t) is not str for t in guards)
    ):
        raise ValueError("bounded distinct guard contexts required")
    current = value["current_context"]
    if current not in guards or not set(base["schedule"]) <= set(guards):
        raise ValueError("current and scheduled contexts must have TRAIN guards")
    expected = {
        "initial_rates": set(base["schedule"]),
        "current_train_mse": set(guards),
        "old_reference_mse": set(guards) - {current},
    }
    for field, keys in expected.items():
        observed = value[field]
        if (
            type(observed) is not dict
            or set(observed) != keys
            or any(
                type(x) not in (int, float) or not np.isfinite(x) or x < 0
                for x in observed.values()
            )
        ):
            raise ValueError("complete finite measured TRAIN state required")
    if any(
        not 0 < rate <= base["initial_rate"] for rate in value["initial_rates"].values()
    ):
        raise ValueError("stored rate exceeds its declared ceiling")
    tolerance = value["retention_tolerance"]
    if (
        type(tolerance) not in (int, float)
        or not np.isfinite(tolerance)
        or tolerance < 0
    ):
        raise ValueError("finite nonnegative TRAIN retention tolerance required")
    if not digest(value["training_sha256"]) or not digest(value["model_digest"]):
        raise ValueError("training data and model commitments required")
    if (
        value["rate_rule"] != "linear_augmented_trace_else_factor_backtracking"
        or type(value["initial_trace_dense_mac"]) is not int
        or value["initial_trace_dense_mac"] < 0
    ):
        raise ValueError("explicit rate rule and initialization cost required")
    reconstructed = {**base, **{key: value[key] for key in EXTRA}, "schema": SCHEMA}
    if canonical(reconstructed) != canonical(value):
        raise ValueError("optimizer conventions differ")
    return json.loads(canonical(reconstructed))


def panel_identity(panels):
    digest_value = hashlib.sha256()
    for task, (features, target) in panels.items():
        digest_value.update(canonical([task, features.shape, target.shape]))
        digest_value.update(features.tobytes())
        digest_value.update(target.tobytes())
    return digest_value.hexdigest()


def measured_losses(model, panels):
    return {
        task: float(np.mean((model.head(task).predict(x) - y) ** 2))
        for task, (x, y) in panels.items()
    }


def fit_joint_budget(
    model,
    panels,
    schedule,
    budget,
    *,
    geometry,
    initial_rate=0.05,
    max_backtracks=20,
    max_updates=256,
    retention_tolerance=0.005,
    state=None,
):
    """Accept only measured TRAIN-safe steps; DEVELOPMENT cannot enter this API.

    The input data role is enforced by the caller's strict importer. This numeric
    primitive additionally binds the complete admitted panel bytes to its state.
    The trace bound applies only to a direct linear/function-space update.
    Bilinear updates retain backtracking and are never called globally convex.
    """
    if not isinstance(model, BoundSoftwareBank) or tuple(panels) != model.tasks:
        raise ValueError("encoder-bound model and all admitted TRAIN contexts required")
    if type(max_updates) is not int or not 0 <= max_updates <= 8192:
        raise ValueError("bounded update count required")
    arrays = {
        task: tuple(np.asarray(a, dtype=np.float64) for a in pair)
        for task, pair in panels.items()
    }
    for task, (x, y) in arrays.items():
        if (
            x.ndim != 2
            or x.shape[1] != model.head(task).first.shape[0]
            or y.shape != (len(x), 1)
            or not 1 <= len(x) <= 4096
            or not np.isfinite(x).all()
            or not np.isin(y, (0.0, 1.0)).all()
        ):
            raise ValueError(
                "bounded finite feature/observed-binary TRAIN panels required"
            )
    started, cpu, before = time.perf_counter_ns(), time.process_time_ns(), budget.used
    train_pin = panel_identity(arrays)
    if state is None:
        state = optimizer_state(
            schedule,
            rate=initial_rate,
            max_backtracks=max_backtracks,
            geometry=geometry,
        )
        evaluation_cost = sum(
            forward_mac(model, task, len(x)) for task, (x, y) in arrays.items()
        )
        budget.charge("training", evaluation_cost)
        losses = measured_losses(model, arrays)
        rates, trace_mac = {}, 0
        for task in set(schedule):
            x, y = arrays[task]
            rate_inputs = x
            if geometry == "frozen_readout":
                projection_cost = int(len(x) * model.head(task).first.size)
                budget.charge("training", projection_cost)
                trace_mac += projection_cost
                rate_inputs = x @ model.head(task).first
            linear = (
                geometry in ("function_space_private", "frozen_readout")
                or model.head(task).second is None
            )
            if linear:
                cost = int(rate_inputs.size)
                budget.charge("training", cost)
                trace_mac += cost
                norm_squared = float(np.sum(rate_inputs * rate_inputs)) + len(x)
                rates[task] = min(initial_rate, len(x) / (2 * norm_squared))
            else:
                rates[task] = initial_rate
        state.update(
            schema=SCHEMA,
            initial_rates=rates,
            guard_contexts=list(arrays),
            current_context=model.tasks[-1],
            old_reference_mse={
                t: loss for t, loss in losses.items() if t != model.tasks[-1]
            },
            retention_tolerance=retention_tolerance,
            training_sha256=train_pin,
            current_train_mse=losses,
            model_digest=model.digest,
            rate_rule="linear_augmented_trace_else_factor_backtracking",
            initial_trace_dense_mac=trace_mac,
        )
    state = checked_joint_state(state)
    if (
        state["training_sha256"] != train_pin
        or state["model_digest"] != model.digest
        or state["guard_contexts"] != list(arrays)
    ):
        raise ValueError("resumed optimizer has different data, model or guard scope")
    current, attempts, accepted, stop = model, [], 0, "update_limit"
    for _ in range(max_updates):
        task = state["schedule"][state["update_cursor"] % len(state["schedule"])]
        x, y = arrays[task]
        forward = sum(forward_mac(current, t, len(a)) for t, (a, b) in arrays.items())
        update = training_mac(current, task, len(x), geometry=state["geometry"])
        old_losses = state["current_train_mse"]
        progressed = False
        for retry in range(state["max_backtracks"] + 1):
            if forward + update > budget.limit - budget.used:
                stop = "budget_exhausted"
                break
            budget.charge("training", forward + update)
            rate = state["initial_rates"][task] * 0.5**retry
            attempt = dict(
                task=task,
                update_cursor=state["update_cursor"],
                learning_rate=rate,
                before_digest=current.digest,
                before_loss=old_losses[task],
                dense_mac_reserved=forward + update,
            )
            try:
                with np.errstate(over="raise", invalid="raise", divide="raise"):
                    method = {
                        "factor": "step",
                        "function_space_private": "private_function_step",
                        "frozen_readout": "readout_step",
                    }[state["geometry"]]
                    step = getattr(current, method)
                    candidate, receipt = step(task, x, y, rate)
                    if receipt["forward_mac"] + receipt["gradient_mac"] != update:
                        raise RuntimeError("update arithmetic differs from reservation")
                    losses = measured_losses(candidate, arrays)
                task_descent = losses[task] <= old_losses[task]
                joint_descent = np.mean(list(losses.values())) <= np.mean(
                    list(old_losses.values())
                )
                old_retained = all(
                    losses[t] <= loss + state["retention_tolerance"]
                    for t, loss in state["old_reference_mse"].items()
                )
                admitted = bool(task_descent and joint_descent and old_retained)
                attempt.update(
                    after_digest=candidate.digest,
                    after_loss=losses[task],
                    train_losses=losses,
                    task_descent=bool(task_descent),
                    joint_descent=bool(joint_descent),
                    old_train_retained=old_retained,
                    update_receipt=receipt,
                    status="accepted" if admitted else "training_guard_rejected",
                )
            except (FloatingPointError, OverflowError) as error:
                attempt.update(status="nonfinite_attempt", error=type(error).__name__)
            attempts.append(attempt)
            if attempt["status"] == "accepted":
                current, progressed = candidate, True
                accepted += 1
                state.update(
                    update_cursor=state["update_cursor"] + 1,
                    model_digest=current.digest,
                    current_train_mse=losses,
                )
                break
        if not progressed:
            if stop != "budget_exhausted":
                stop = "no_guarded_descent_within_backtracking_bound"
            break
    return current, dict(
        optimizer_state=checked_joint_state(state),
        attempts=attempts,
        accepted_updates=accepted,
        stop=stop,
        dense_mac=budget.used - before,
        before_digest=model.digest,
        after_digest=current.digest,
        wall_ns=time.perf_counter_ns() - started,
        process_cpu_ns=time.process_time_ns() - cpu,
        cost_scope="TRAIN trace initialization, initial guards, all attempted updates and all guard forwards; cached committed losses avoid redundant reevaluation",
    )
