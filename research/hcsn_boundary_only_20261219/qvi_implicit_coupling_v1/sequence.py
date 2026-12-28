"""Conditional C1 finite-horizon composition of accepted implicit finite steps.

All steps share one configuration. State includes time zero; boundary, events
and drive contain only step-end rows. This is not nonstationary optimal control.
"""

import copy

import numpy as np

import implicit_coupling as single_step


DomainError = single_step.DomainError
SCHEMA = "hcsn.qvi-implicit-coupling.finite-sequence.v1"
SHARED_PARAMETERS = ("W", "Z", "H", "beta", "channels")
OUTPUTS = ("state", "boundary", "events", "drive")


def forward(config, inputs, initial, *, tolerance=1e-12, max_iterations=200,
            condition_limit=1e10, singular_floor=1e-10):
    """Compose nonempty time-by-cell inputs; failed steps never return a tape."""
    input_sequence = np.asarray(inputs, dtype=float)
    if (input_sequence.ndim != 2 or min(input_sequence.shape) < 1
            or not np.isfinite(input_sequence).all()):
        raise DomainError("inputs must be a nonempty finite time-by-cell array")
    input_sequence = input_sequence.copy()
    shared_config, tapes, current_state = copy.deepcopy(config), [], initial
    for step_index, input_row in enumerate(input_sequence):
        try:
            tape = single_step.solve(shared_config, input_row, current_state, tolerance=tolerance,
                                     max_iterations=max_iterations, condition_limit=condition_limit,
                                     singular_floor=singular_floor)
        except (ValueError, TypeError, OverflowError, FloatingPointError) as error:
            failure = DomainError(f"Implicit sequence step {step_index} rejected: {error}")
            failure.failed_step = step_index
            failure.completed_steps = len(tapes)
            failure.step_diagnostics = getattr(error, "diagnostics", None)
            raise failure from error
        tapes.append(tape)
        current_state = tape["state"]
    state = np.stack([tapes[0]["initial"], *(tape["state"] for tape in tapes)])
    outputs = {name: np.stack([tape[name] for tape in tapes]) for name in OUTPUTS if name != "state"}
    outputs["state"] = state
    state_times = tapes[0]["config"]["cells"][0]["step"] * np.arange(len(tapes) + 1)
    if not np.isfinite(state_times).all():
        raise DomainError("Sequence times exceed the finite numerical domain")
    layout = tapes[0]["layout"]
    outputs.update({"schema": SCHEMA, "converged": True, "tapes": tuple(tapes),
                    "config": tapes[0]["config"], "inputs": input_sequence, "layout": layout,
                    "state_times": state_times, "output_times": state_times[1:].copy(),
                    "mass": np.column_stack([state[:, start:stop].sum(axis=1)
                                             for start, active_end, stop in layout])})
    return outputs


def _tape(trace):
    if (not isinstance(trace, dict) or trace.get("schema") != SCHEMA
            or trace.get("converged") is not True):
        raise DomainError("A complete accepted implicit sequence tape is required")
    tapes = trace.get("tapes")
    if not isinstance(tapes, tuple) or not tapes:
        raise DomainError("A nonempty tuple of implicit step tapes is required")
    config, count = single_step._tape(tapes[0])
    shapes = {"inputs": (len(tapes), count), "state": (len(tapes) + 1, len(tapes[0]["initial"]))}
    shapes.update({name: (len(tapes), count) for name in OUTPUTS if name != "state"})
    if any(np.shape(trace.get(name)) != shape for name, shape in shapes.items()):
        raise DomainError("Incomplete or inconsistent sequence tape shapes")
    for tape in tapes:
        single_step._tape(tape)
    return config, count


def jvp(trace, directions):
    """Propagate one shared-parameter direction and the full input direction."""
    config, count = _tape(trace)
    shapes = {name: config[name].shape for name in SHARED_PARAMETERS if name != "channels"}
    shapes.update({"channels": (count, 2), "initial": trace["state"][0].shape,
                   "inputs": trace["inputs"].shape})
    if not isinstance(directions, dict) or set(directions) - set(shapes):
        raise DomainError("Unknown sequence tangent parameter")
    direction = {name: single_step.dynamic.array(directions.get(name, np.zeros(shape)), shape, name)
                 for name, shape in shapes.items()}
    outputs = {name: np.zeros_like(trace[name]) for name in OUTPUTS}
    outputs["state"][0] = direction["initial"]
    shared_direction = {name: direction[name] for name in SHARED_PARAMETERS}
    for step_index, tape in enumerate(trace["tapes"]):
        tangent = single_step.jvp(tape, {**shared_direction, "inputs": direction["inputs"][step_index],
                                         "initial": outputs["state"][step_index]})
        outputs["state"][step_index + 1] = tangent["state"]
        for name in OUTPUTS[1:]:
            outputs[name][step_index] = tangent[name]
    if not all(np.isfinite(value).all() for value in outputs.values()):
        raise DomainError("Nonfinite sequence tangent")
    return outputs


def vjp(trace, cotangents):
    """Accumulate shared gradients and all temporal dependencies, including x0."""
    config, count = _tape(trace)
    if not isinstance(cotangents, dict) or set(cotangents) - set(OUTPUTS):
        raise DomainError("Unknown sequence output cotangent")
    seeds = {name: single_step.dynamic.array(cotangents.get(name, np.zeros_like(trace[name])),
                                             trace[name].shape, name) for name in OUTPUTS}
    result = {name: np.zeros_like(config[name]) for name in SHARED_PARAMETERS if name != "channels"}
    result.update({"channels": np.zeros((count, 2)), "inputs": np.zeros_like(trace["inputs"])})
    state_adjoint = seeds["state"].copy()
    for step_index in range(len(trace["tapes"]) - 1, -1, -1):
        local_seeds = {name: seeds[name][step_index] for name in OUTPUTS[1:]}
        local_seeds["state"] = state_adjoint[step_index + 1]
        adjoint = single_step.vjp(trace["tapes"][step_index], local_seeds)
        state_adjoint[step_index] += adjoint["initial"]
        result["inputs"][step_index] = adjoint["inputs"]
        for name in SHARED_PARAMETERS:
            result[name] += adjoint[name]
    result["initial"] = state_adjoint[0].copy()
    if not all(np.isfinite(value).all() for value in result.values()):
        raise DomainError("Nonfinite accumulated sequence adjoint")
    return result
