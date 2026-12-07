"""Budgeted TRAIN-only backtracking without altering committed hidden features."""

import hashlib
import json
import os
from pathlib import Path
import time

import numpy as np

from .retention import training_mac
from .semantic import _frozen
from .software_retention import BoundSoftwareBank, canonical, unique_object


def optimizer_state(
    schedule, *, rate=0.05, max_backtracks=20, cursor=0, geometry="factor"
):
    schedule = list(schedule)
    if not schedule or len(schedule) > 32 or any(type(t) is not str for t in schedule):
        raise ValueError("bounded public training schedule required")
    if type(rate) not in (int, float) or not np.isfinite(rate) or not 0 < rate <= 1:
        raise ValueError("finite bounded initial step size required")
    if type(max_backtracks) is not int or not 0 <= max_backtracks <= 24:
        raise ValueError("bounded backtracking attempts required")
    if type(cursor) is not int or not 0 <= cursor < 10**9:
        raise ValueError("bounded accepted-update cursor required")
    if geometry not in ("factor", "function_space_private", "frozen_readout"):
        raise ValueError("explicit supported update geometry required")
    return dict(
        schema="hepta.software-sgd-backtracking.v2",
        schedule=schedule,
        initial_rate=float(rate),
        max_backtracks=max_backtracks,
        update_cursor=cursor,
        moments="none",
        feature_transform="fixed head-U projection; original encoder values retained"
        if geometry == "frozen_readout"
        else "none",
        geometry=geometry,
    )


def checked_state(value):
    if value.get("schema") == "hepta.software-joint-train-optimizer.v1":
        from .software_joint_training import checked_joint_state

        return checked_joint_state(value)
    result = optimizer_state(
        value["schedule"],
        rate=value["initial_rate"],
        max_backtracks=value["max_backtracks"],
        cursor=value["update_cursor"],
        geometry=value["geometry"],
    )
    if canonical(result) != canonical(value):
        raise ValueError("optimizer state has unsupported fields or conventions")
    return result


def forward_mac(model, context, rows):
    head = model.head(context)
    return int(
        rows * (head.first.size + (0 if head.second is None else head.second.size))
    )


def fit_stable_budget(model, panels, state, budget, *, max_updates=256):
    """Fit immutable candidates, returning every accepted/rejected attempt receipt.

    Each update restarts from the declared initial rate, so no hidden adaptive
    moments or step-size cache exist. All attempted arithmetic is charged before
    execution; a nonfinite attempt pays its full analytic reservation. The budget
    counts dense multiply-adds and excludes scalar/reduction/control operations.
    """
    if not isinstance(model, BoundSoftwareBank):
        raise ValueError("encoder-bound software model required")
    state = checked_state(state)
    if type(max_updates) is not int or not 0 <= max_updates <= 8192:
        raise ValueError("bounded update count required")
    arrays = {}
    for task in state["schedule"]:
        x, y = map(_frozen, panels[task])
        if (
            x.ndim != 2
            or y.shape != (len(x), 1)
            or x.shape[1] != model.head(task).first.shape[0]
        ):
            raise ValueError("training feature and target shapes differ")
        if not 1 <= len(x) <= 4096 or not np.isin(y, (0.0, 1.0)).all():
            raise ValueError("bounded observed binary software outcomes required")
        arrays[task] = x, y
    current, attempts, accepted, before = model, [], 0, budget.used
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    stop = "update_limit"
    for _ in range(max_updates):
        task = state["schedule"][state["update_cursor"] % len(state["schedule"])]
        x, y = arrays[task]
        forward = forward_mac(current, task, len(x))
        update = training_mac(current, task, len(x), geometry=state["geometry"])
        if 2 * forward + update > budget.limit - budget.used:
            stop = "budget_exhausted"
            break
        budget.charge("training", forward)
        with np.errstate(over="raise", invalid="raise", divide="raise"):
            initial_loss = float(np.mean((current.head(task).predict(x) - y) ** 2))
        progressed = False
        for retry in range(state["max_backtracks"] + 1):
            if forward + update > budget.limit - budget.used:
                stop = "budget_exhausted"
                break
            rate = state["initial_rate"] * (0.5**retry)
            budget.charge("training", forward + update)
            attempt = dict(
                task=task,
                update_cursor=state["update_cursor"],
                learning_rate=rate,
                before_digest=current.digest,
                before_loss=initial_loss,
                dense_mac_reserved=forward + update,
            )
            try:
                with np.errstate(over="raise", invalid="raise", divide="raise"):
                    method = {
                        "factor": "step",
                        "function_space_private": "private_function_step",
                        "frozen_readout": "readout_step",
                    }[state["geometry"]]
                    step_function = getattr(current, method)
                    candidate, receipt = step_function(task, x, y, rate)
                    if receipt["forward_mac"] + receipt["gradient_mac"] != update:
                        raise RuntimeError(
                            "training receipt differs from reserved arithmetic"
                        )
                    loss = float(np.mean((candidate.head(task).predict(x) - y) ** 2))
                attempt.update(
                    after_digest=candidate.digest,
                    after_loss=loss,
                    update_receipt=receipt,
                    status="accepted" if loss <= initial_loss else "loss_increased",
                )
            except (FloatingPointError, OverflowError) as error:
                attempt.update(status="nonfinite_attempt", error=type(error).__name__)
            attempts.append(attempt)
            if attempt["status"] == "accepted":
                current, progressed = candidate, True
                accepted += 1
                state["update_cursor"] += 1
                break
        if not progressed:
            if stop != "budget_exhausted":
                stop = "no_descent_within_backtracking_bound"
            break
    return current, dict(
        optimizer_state=state,
        attempts=attempts,
        accepted_updates=accepted,
        stop=stop,
        dense_mac=budget.used - before,
        before_digest=model.digest,
        after_digest=current.digest,
        wall_ns=time.perf_counter_ns() - started,
        process_cpu_ns=time.process_time_ns() - cpu,
        cost_scope="analytic attempted dense MACs including failed attempts; no hidden feature normalization",
    )


def checkpoint_training(directory, model, state, *, phase_cursor, plan_sha256):
    root = Path(directory)
    root.mkdir(exist_ok=False)
    pin = model.checkpoint(root / "model", cursor=phase_cursor, plan_sha256=plan_sha256)
    record = dict(
        schema="hepta.software-training-checkpoint.v1",
        model_manifest_sha256=pin,
        model_digest=model.digest,
        optimizer=checked_state(state),
        phase_cursor=phase_cursor,
        plan_sha256=plan_sha256,
    )
    raw = canonical(record)
    with (root / "training.json").open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return hashlib.sha256(raw).hexdigest()


def restore_training(directory, *, manifest_sha256, plan_sha256, encoder_identity):
    root = Path(directory)
    raw = (root / "training.json").read_bytes()
    if len(raw) > 65536 or hashlib.sha256(raw).hexdigest() != manifest_sha256:
        raise ValueError("training checkpoint commitment differs")
    record = json.loads(raw, object_pairs_hook=unique_object)
    if (
        record["schema"] != "hepta.software-training-checkpoint.v1"
        or record["plan_sha256"] != plan_sha256
    ):
        raise ValueError("training plan or checkpoint schema differs")
    model, cursor = BoundSoftwareBank.restore(
        root / "model",
        manifest_sha256=record["model_manifest_sha256"],
        plan_sha256=plan_sha256,
        encoder_identity=encoder_identity,
    )
    if cursor != record["phase_cursor"] or model.digest != record["model_digest"]:
        raise ValueError("optimizer and model checkpoints differ")
    state = checked_state(record["optimizer"])
    if any(t not in model.tasks for t in state["schedule"]):
        raise ValueError("optimizer routes to an unregistered context")
    return model, state, cursor
