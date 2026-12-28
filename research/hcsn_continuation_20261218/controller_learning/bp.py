"""Boundary-history Adam baseline using unchanged one-step NetworkTape VJPs."""

import time

import numpy as np

from known import NAMES, forward, observation, pack, unpack
from causal_network.adjoint import backward
from causal_network.model import NetworkState, NetworkTape


def loss_and_gradient(known, vector, observed, scale, counts, gradient=True,
                      stop_messages=False):
    records = [observation(known, o["boundary"], o["inputs"]) for o in observed]
    denominator = sum(o["inputs"].shape[0] * known.cells for o in records)
    loss, raw_square = 0.0, 0.0
    controller_bar = {key: np.zeros_like(value) for key, value in
                      unpack(known, vector).items()}
    predictions = []
    for o in records:
        result = forward(known, vector, o["inputs"], counts, record=gradient)
        residual = result["boundary"] - o["boundary"][1:]
        raw_square += float(np.sum(residual ** 2))
        loss += 0.5 * float(np.sum((residual / scale) ** 2)) / denominator
        predictions.append({"boundary": result["boundary"], "intensity": result["intensity"]})
        if not gradient:
            continue
        tape, bars = result["tape"], [{} for _ in range(known.cells)]
        local = residual / (scale * scale * denominator)
        for n in range(len(o["inputs"]) - 1, -1, -1):
            bars = [dict(item) for item in bars]
            for i in range(known.cells):
                bars[i]["boundary"] = bars[i].get("boundary", 0.0) + local[n, i]
            pieces = tape.steps[n]
            one = NetworkTape(
                tape.network,
                NetworkState(tape.network.identity, tuple(t.initial for t in pieces)),
                NetworkState(tape.network.identity, tuple(t.final for t in pieces)),
                tape.inputs[n:n+1], (pieces,))
            counts.backward_calls_attempted += 1
            reverse = backward(one, terminal=bars, stop_messages=stop_messages)
            counts.backward_cell_steps_completed += known.cells
            bars = reverse["state"]
            for key in NAMES:
                controller_bar[key] += reverse["controller"][key]
    counts.loss_evaluations_completed += 1
    return {"loss": loss, "boundary_rmse": float(np.sqrt(raw_square / denominator)),
            "gradient": pack(controller_bar) if gradient else None,
            "predictions": predictions}


def adam(known, initial_vector, observed, settings, counts):
    vector = np.asarray(initial_vector, dtype=float).copy()
    first, second = np.zeros_like(vector), np.zeros_like(vector)
    trace, started, updates_completed = [], time.perf_counter(), 0
    try:
        for step in range(settings["steps"]):
            result = loss_and_gradient(known, vector, observed, settings["loss_scale"], counts)
            g = result["gradient"]
            if not np.isfinite(g).all():
                raise ArithmeticError("nonfinite boundary-loss gradient")
            trace.append({"iteration": step, "vector": vector.copy(), "loss": result["loss"],
                          "boundary_rmse": result["boundary_rmse"],
                          "gradient_norm": float(np.linalg.norm(g))})
            first = settings["beta1"] * first + (1 - settings["beta1"]) * g
            second = settings["beta2"] * second + (1 - settings["beta2"]) * g * g
            corrected_first = first / (1 - settings["beta1"] ** (step + 1))
            corrected_second = second / (1 - settings["beta2"] ** (step + 1))
            vector -= settings["learning_rate"] * corrected_first / (
                np.sqrt(corrected_second) + settings["epsilon"])
            if not np.isfinite(vector).all():
                raise ArithmeticError("nonfinite Adam parameters")
            updates_completed += 1
        final = loss_and_gradient(known, vector, observed, settings["loss_scale"], counts,
                                  gradient=False)
        trace.append({"iteration": settings["steps"], "vector": vector.copy(),
                      "loss": final["loss"], "boundary_rmse": final["boundary_rmse"]})
        return {"status": "completed", "vector": vector, "trace": trace,
                "final": final, "updates_completed": updates_completed,
                "fit_seconds": time.perf_counter() - started}
    except Exception as error:
        counts.failures.append(str(error))
        return {"status": "failed", "vector": vector if np.isfinite(vector).all() else None,
                "trace": trace,
                "updates_completed": updates_completed,
                "exception": f"{type(error).__name__}: {error}",
                "fit_seconds": time.perf_counter() - started}

