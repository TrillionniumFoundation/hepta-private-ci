"""Complete carried-state trials. This file has no reset, teacher or head fit."""
import time

import numpy as np

from kinetic_capsule import save
from kinetic_clock import Backend
from kinetic_state import KineticState
from kinetic_state_values import aligned, bits_equal


EPSILON = 1e-4
FD_ATOL, FD_RTOL = 2e-7, 2e-5


def selected_state(state):
    return {name: value.copy() for name, value in state._a.items() if name.startswith(("fast.", "eligibility.", "slow."))}


def state_trace(state, event, end_frame, capture, cost, save_at, save_context):
    values, complete, fd = {}, {}, None
    receipt = None
    try:
        for frame in range(40, end_frame):
            read = state.advance(event, (frame + 1) * state._factor, capture, cost)
            for name, value in read.items():
                values.setdefault(name, []).append(value.copy())
                cost["copied_bytes"] += value.nbytes
            for name, value in state._a.items():
                if name.startswith(("fast.", "eligibility.", "slow.")):
                    complete.setdefault(name, []).append(value.copy())
                    cost["copied_bytes"] += value.nbytes
            if frame == 43:
                fd = selected_state(state)
                cost["copied_bytes"] += sum(v.nbytes for v in fd.values())
            if frame + 1 == save_at:
                path, source_root, pins, load_cost, capsule_cost = save_context
                receipt = save(path, state, source_root, pins, capture, cost, capsule_cost)
        return {name: np.asarray(value) for name, value in values.items()}, fd, receipt
    finally:
        capture.update({"trace_read__" + name: np.asarray(value) for name, value in values.items()})
        capture.update({"trace_state__" + name: np.asarray(value) for name, value in complete.items()})


def new_trial(cut, identifier, theta, event, path, root, pins, capture, costs, end=104, checkpoint=True):
    state = KineticState.from_cut(cut, identifier, float(theta), capture, costs["load"], costs["state"])
    read, fd, receipt = state_trace(state, event, end, capture, costs["state"], 103 if checkpoint else None,
        (path / "STATE-103", root, pins, costs["load"], costs["capsule"]))
    metadata, arrays = state.snapshot(costs["state"])
    documents = metadata.pop("original_documents")
    capture.update({"original_document__" + name: body for name, body in documents.items()})
    capture.update({"final__" + name: value for name, value in arrays.items()})
    capture["final_metadata"] = metadata
    return {"read": read, "fd": fd, "receipt": receipt, "final": arrays, "metadata": metadata,
        "output_scale": state._a["head.output_scale"].copy(), "capsule": str(path / "STATE-103")}


def old_tanh(cut, identifier, event, capture, costs):
    began, cpu = time.perf_counter(), time.process_time()
    engine = cut.context(identifier, capture, costs["load"])
    if engine.backend != "tanh":
        raise ValueError("only previously uncomputed old-tanh suffix may execute")
    values, complete = {}, {}
    try:
        for frame in range(40, 104):
            costs["legacy"]["step_bound"] += engine.meta["input_factor"]
            costs["legacy"]["kernel_bound"] += engine.meta["input_factor"] * 4
            read = engine.advance(event, (frame + 1) * engine.meta["input_factor"])
            costs["legacy"]["read_returns"] += 1
            tracks = [engine.a["fast." + t] for t in engine.meta["tracks"]]
            full = np.column_stack((aligned(tracks[0] - tracks[1], Backend.TANH, engine.meta["input_factor"]).reshape(4, 224), engine.a["slow.value"]))
            read["full_feature"] = full
            for name, value in read.items():
                values.setdefault(name, []).append(value.copy())
            for name, value in engine.a.items():
                if name.startswith(("fast.", "eligibility.", "slow.")):
                    complete.setdefault(name, []).append(value.copy())
        result = {name: np.asarray(value) for name, value in values.items()}
        return result, {name: value.copy() for name, value in engine.a.items()}
    finally:
        capture.update({"old_trace_read__" + name: np.asarray(value) for name, value in values.items()})
        capture.update({"old_trace_state__" + name: np.asarray(value) for name, value in complete.items()})
        capture.update({"old_return_state__" + name: value for name, value in engine.a.items()})
        costs["legacy"]["completed_steps"] += engine.steps
        costs["legacy"]["kernel_returns"] += engine.kernel_calls
        costs["legacy"]["seconds"] += time.perf_counter() - began
        costs["legacy"]["cpu_seconds"] += time.process_time() - cpu


def compare_slow(new, old, feature, capture):
    for name, value in old.items():
        if name.startswith("slow.") and not bits_equal(new["final"]["current." + name], value):
            raise ArithmeticError("same-mesh full slow state was not carried unchanged")
    if not bits_equal(new["read"]["full_feature"][..., -2:], feature[..., -2:]):
        raise ArithmeticError("same-mesh complete physical slow trace differs")
    capture["slow_full_and_trace_exact"] = True


def finite_difference(plus, minus, center, capture):
    rows = []
    for name, tangent in center.items():
        if not name.startswith("eligibility."):
            continue
        state_name = "fast." + name[len("eligibility."):]
        difference = (plus[state_name] - minus[state_name]) / (2 * EPSILON)
        actual = tangent[2]
        error = abs(difference - actual)
        limit = FD_ATOL + FD_RTOL * np.maximum(abs(difference), abs(actual))
        capture.update({"fd__" + name: difference, "analytic__" + name: actual,
            "fd_error__" + name: error, "fd_limit__" + name: limit})
        rows.append({"track": name, "passed": bool(np.all(error <= limit)),
            "maximum_error": float(error.max()), "maximum_scaled_error": float((error / limit).max())})
    for name, value in center.items():
        if name.startswith("slow.") and (not bits_equal(value, plus[name]) or not bits_equal(value, minus[name])):
            raise ArithmeticError("FD perturbed old slow owner state")
    return {"epsilon": EPSILON, "atol": FD_ATOL, "rtol": FD_RTOL, "theta": 0.0,
        "conditional_complete_cut_fixed": True, "rows": rows, "passed": all(r["passed"] for r in rows),
        "floating_numerical_check_not_certificate": True}
