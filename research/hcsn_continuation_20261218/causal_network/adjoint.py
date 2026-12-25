"""Reverse time through boundary feedback and all renewal checkpoint state."""

import numpy as np

from streaming_renewal.adjoint import vjp
from .model import NetworkTape


def backward(tape, intensity_bar=None, terminal=None, stop_messages=False):
    if not isinstance(tape, NetworkTape):
        raise TypeError("recorded NetworkTape required")
    net, count = tape.network, len(tape.inputs)
    c, dt = len(net.models), net.models[0].profile.dt
    upstream = np.zeros((count, c)) if intensity_bar is None else np.asarray(intensity_bar)
    if upstream.shape != (count, c) or not np.isfinite(upstream).all():
        raise ValueError("intensity cotangent shape mismatch")
    bars = [{} for _ in range(c)] if terminal is None else list(terminal)
    if len(bars) != c or type(stop_messages) is not bool:
        raise ValueError("one terminal state cotangent per cell is required")
    controller = {name: np.zeros_like(getattr(net, name)) for name in (
        "boundary_weights", "flux_weights", "input_weights", "bias")}
    physical = np.zeros((c, 4))
    input_bar = np.zeros_like(tape.inputs)
    for n in range(count - 1, -1, -1):
        steps = tape.steps[n]
        b = np.array([t.initial.boundary for t in steps])
        j = np.array([t.initial.queue[-1] for t in steps])
        mb = np.tanh((b - net.anchors) / net.scales)
        mj = j / (1.0 + j)
        drive = net.bias + net.boundary_weights @ mb + net.flux_weights @ mj
        drive += net.input_weights @ tape.inputs[n]
        result = [vjp(t, [upstream[n, i]], terminal=bars[i])
                  for i, t in enumerate(steps)]
        g = np.array([r["boundary"][0] for r in result])
        bars = [r["state"] for r in result]
        for i, r in enumerate(result):
            physical[i] += [r["physical"][key] for key in (
                "initial_margin", "reset_margin", "drift", "sigma")]
            bars[i]["boundary"] += g[i]
        drive_bar = g * dt * net.velocity * (1.0 - np.tanh(drive) ** 2)
        controller["boundary_weights"] += drive_bar[:, None] * mb[None, :]
        controller["flux_weights"] += drive_bar[:, None] * mj[None, :]
        controller["input_weights"] += drive_bar[:, None] * tape.inputs[n][None, :]
        controller["bias"] += drive_bar
        input_bar[n] = net.input_weights.T @ drive_bar
        if not stop_messages:
            mb_bar = (net.boundary_weights.T @ drive_bar) * (1.0 - mb ** 2) / net.scales
            mj_bar = (net.flux_weights.T @ drive_bar) / (1.0 + j) ** 2
            for i in range(c):
                bars[i]["boundary"] += mb_bar[i]
                if steps[i].initial.step > 0:
                    bars[i]["queue"][-1] += mj_bar[i]
    return {"controller": controller, "physical": physical,
            "inputs": input_bar, "state": bars,
            "scope": "first-order deterministic population feedback on accepted finite map"}
