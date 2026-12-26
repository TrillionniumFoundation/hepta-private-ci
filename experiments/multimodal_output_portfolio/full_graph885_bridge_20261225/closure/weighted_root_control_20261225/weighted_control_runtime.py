"""Lazy target-free execution: actor first, then only the selected kernel."""
from dataclasses import dataclass
import math
import sys
import numpy as np
import weighted_control_core as core
from weighted_control_dependencies import physical, q
from weighted_visible_kernel import FrozenVisibleKernel


class ExecutionFailure(RuntimeError):
    def __init__(self, cause, ledger, remaining):
        super().__init__(str(cause))
        self.cause, self.ledger, self.remaining = cause, tuple(dict(x) for x in ledger), remaining


@dataclass
class Run:
    path: tuple
    state: object
    outputs: np.ndarray
    visited: tuple
    ledger: tuple
    work_units: int
    remaining_units: int
    visible_kernel_source_id: str
    profile: str = core.PROFILE
    target_or_target_law_consumed: bool = False
    actual_codec_executed: bool = False


def uniforms(values, count):
    if not isinstance(values, (tuple, list)) or len(values) != count:
        raise ValueError("one explicit uniform per admitted stage is required")
    if any(isinstance(x, bool) or not isinstance(x, (int, float))
           or not math.isfinite(float(x)) or not 0 <= x < 1 for x in values):
        raise ValueError("uniforms must be finite reals in [0,1)")
    return tuple(float(x) for x in values)


def sample(probability, draw):
    draw = uniforms([draw], 1)[0]
    words = tuple(float(x) for x in probability)
    if (not words or any(not math.isfinite(x) or not 0 <= x <= 1 for x in words)
            or abs(sum(words)-1) > 16*sys.float_info.epsilon):
        raise ValueError("the categorical law is not normalized")
    cumulative, last = 0., None
    for index, mass in enumerate(words):
        if mass > 0:
            last = index
        cumulative += mass
        if draw < cumulative:
            return index
    if last is None:
        raise ValueError("empty categorical support")
    return last


def run(parameters, observed, mean, visible_kernel, *, actor_uniforms,
        result_uniforms, budget=core.CAP):
    if type(budget) is not int or budget != core.CAP:
        raise ValueError("this separately versioned runtime requires cap40")
    if type(visible_kernel) is not FrozenVisibleKernel:
        raise ValueError("the declared synthetic executed innovation kernel is required")
    visible_kernel.check()
    draws, observations = uniforms(actor_uniforms, 3), uniforms(result_uniforms, 2)
    raw_observed, raw_mean = np.asarray(observed, dtype=np.float64), np.asarray(mean, dtype=np.float64)
    if raw_observed.shape != (1, 64):
        raise ValueError("the lazy execution API processes exactly one request")
    if (set(parameters) != set(core.SHAPES)
            or any(np.asarray(v).shape != core.SHAPES[k] or not np.isfinite(v).all()
                   for k, v in parameters.items())
            or raw_mean.shape != (64,) or not np.isfinite(raw_observed).all()
            or not np.isfinite(raw_mean).all() or np.any(raw_observed < 0)
            or np.any(raw_observed > 1) or np.any(raw_mean < 0) or np.any(raw_mean > 1)
            or np.any(raw_observed[:, core.MISSING] != 0) or np.any(raw_mean[core.MISSING] != 0)):
        raise ValueError("invalid parameter or observed-only request admission")
    ledger, visited, path, remaining = [], [], (), budget

    def charge(kind, units):
        nonlocal remaining
        if remaining < units:
            raise ValueError("the admitted execution budget is exhausted")
        remaining -= units
        event = {"kind": kind, "units": units, "status": "started"}
        ledger.append(event)
        return event

    try:
        event = charge("encoder_and_initial_state", core.INIT_UNITS)
        prepared = physical.prepare(parameters, raw_observed, raw_mean)
        p, encoded = prepared.parameters, prepared.encoded
        state = q.initial_state(p["body"], encoded, p["adapter"])
        event["status"] = "completed"
        for generation in range(3):
            if remaining != core.remaining(generation):
                raise AssertionError("the runtime clock differs from the training profile")
            event = charge("controller", 1)
            features = physical.readout(state)
            inputs, logits, soft, policy, logs = core.actor(p, features, encoded, generation)
            action = sample(policy[0], draws[generation])
            event["status"] = "completed"
            visited.append({"path": path, "state_words": state.flat().copy(),
                            "policy": policy.copy(), "action": action})
            if action == 0:
                event = charge("two_terminal_heads", 2)
                outputs = features @ p["head_w"]+p["head_b"]
                if not np.isfinite(outputs).all():
                    raise FloatingPointError("nonfinite actual terminal head computation")
                event["status"] = "completed"
                units = sum(x["units"] for x in ledger)
                if units != core.work(generation) or units+remaining != budget:
                    raise AssertionError("the executed integer ledger does not reconcile")
                return Run(path, state, outputs, tuple(visited), tuple(ledger), units, remaining,
                           visible_kernel.source_id)
            if generation == 2 or remaining < core.KERNEL_UNITS+core.TICKS+core.EMIT_UNITS:
                raise ValueError("refinement would spend the final output reserve")
            event = charge("selected_innovation_kernel", core.KERNEL_UNITS)
            signal = visible_kernel.evaluate(inputs, action)
            sign = -1 if observations[generation] < 1-signal.probability_plus[0] else 1
            event["status"] = "completed"
            held = encoded+core.OFFSET*np.tanh(p["driver_raw"][action-1]+sign*core.DELTA)
            for _ in range(core.TICKS):
                event = charge("qvi_tick", 1)
                state = q.step(p["body"], state, held).state
                event["status"] = "completed"
            path += ((action, sign),)
        raise AssertionError("the finite profile failed to terminate")
    except (ValueError, FloatingPointError, AssertionError) as exc:
        if ledger and ledger[-1]["status"] == "started":
            ledger[-1]["status"] = "failed_attempt"
        raise ExecutionFailure(exc, ledger, remaining) from exc
