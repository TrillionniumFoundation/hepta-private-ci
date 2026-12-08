"""Complete-array checks and read-only observations; no permission objects."""
import hashlib
import json

import numpy as np

from kinetic_clock import Backend


def bits_equal(left, right):
    return left.dtype == right.dtype and left.shape == right.shape and left.tobytes(order="C") == right.tobytes(order="C")


def records(arrays, cost):
    result = {}
    for name, value in sorted(arrays.items()):
        if not isinstance(value, np.ndarray) or value.dtype.hasobject:
            raise TypeError("complete non-object ndarray required: " + name)
        raw = value.tobytes(order="C")
        cost["array_hash_bytes"] += len(raw)
        result[name] = {"dtype": value.dtype.str, "shape": list(value.shape),
            "sha256": hashlib.sha256(raw).hexdigest()}
    return result


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def validate(arrays, shapes, backend, tracks, cost):
    if set(arrays) != set(shapes):
        raise ValueError("complete current array roster differs")
    for name, value in arrays.items():
        dtype, shape = shapes[name]
        if not isinstance(value, np.ndarray) or value.dtype.str != dtype or value.shape != shape:
            raise TypeError("current array dtype/shape differs: " + name)
        if value.dtype.kind == "f":
            cost["finite_positions"] += value.size
            if not np.isfinite(value).all():
                raise ArithmeticError("nonfinite current array: " + name)
    for track in tracks:
        state, credit = arrays["fast." + track], arrays["eligibility." + track]
        if backend is Backend.HCSN:
            if state.min() < -1e-13 or abs(state.sum(-1) - 1).max() > 1e-11 or abs(credit.sum(-1)).max() > 1e-10:
                raise ArithmeticError("actual probability/eligibility mass domain")
        elif backend is Backend.TANH and (state.min() < -1 or state.max() > 1):
            raise ArithmeticError("actual ordinary tanh state left [-1,1]")


def slow_step(arrays, raw, dt):
    # Preserve the original expression order, including the same-mesh floating
    # accumulation and event-marker resets. All writes target fresh arrays.
    result = {name: arrays[name].copy() for name in ("slow.value", "slow.total", "slow.duration", "slow.previous", "slow.age")}
    active = raw[:, [1, 3]] > 0.5
    starts = active & ~result["slow.previous"]
    result["slow.total"][starts] = 0.0
    result["slow.duration"][starts] = 0.0
    result["slow.total"][active] += dt * raw[:, [0, 2]][active]
    result["slow.duration"][active] += dt
    result["slow.value"][active] = result["slow.total"][active] / result["slow.duration"][active]
    result["slow.previous"] = active
    result["slow.age"] = np.where(active, 0.0, result["slow.age"] + dt)
    return result


def aligned(value, backend, factor):
    if backend in (Backend.LINEAR, Backend.TANH):
        if value.shape[-1] != 28:
            raise ValueError("ordinary complete state width")
        return value.copy()
    if value.shape[-1] != 26 + 2 * factor:
        raise ValueError("complete physical refractory queue width")
    age = value[..., 26:].reshape(*value.shape[:-1], 2, factor).sum(-1)
    return np.concatenate((value[..., :26], age), axis=-1)


def observe(arrays, model, backend, tracks, factor, tick, step_ns, cost):
    state = [arrays["fast." + name] for name in tracks]
    credit = [arrays["eligibility." + name] for name in tracks]
    effective = state[0] if len(state) == 1 else state[0] - state[1]
    tangent = credit[0] if len(credit) == 1 else credit[0] - credit[1]
    batch = len(effective)
    full = np.column_stack((aligned(effective, backend, factor).reshape(batch, 224), arrays["slow.value"]))
    full_credit = np.concatenate((aligned(tangent, backend, factor).reshape(3, batch, 224), np.zeros((3, batch, 2))), axis=-1)
    old = [(value @ model.features).reshape(batch, 24) for value in state]
    legacy = np.column_stack((old[0] if len(old) == 1 else old[0] - old[1], arrays["slow.value"]))
    prediction = (legacy / arrays["head.scale"]) @ arrays["head.weights"] * arrays["head.output_scale"]
    memory = []
    for sign in (-1.0, 1.0):
        value = arrays["slow.value"]
        query = np.full(batch, sign)
        observation = np.column_stack((value, value * query[:, None], query))
        memory.append(((observation - arrays["memory.center"]) / arrays["memory.scale"]) @ arrays["memory.weights"][:-1] + arrays["memory.weights"][-1])
    cost["readout_matmuls"] += len(tracks) + 3
    return {"full_feature": full, "full_feature_eligibility": full_credit,
        "native_effective": effective.copy(), "native_effective_eligibility": tangent.copy(),
        "legacy_feature": legacy, "legacy_prediction": prediction, "memory": np.column_stack(memory),
        "tick": np.asarray(tick, dtype=np.int64), "physical_time_ns": np.asarray(tick * step_ns, dtype=np.int64)}
