"""One same-step implicit finite margin-flow map, with fixed QVI physics.

This designed finite model does not solve a joint nonstationary stochastic QVI.
Derivatives refer to its exact fixed-point equations, evaluated at an admitted
numerical root, and never differentiate the fixed-point iteration history.
"""

import importlib.util
from pathlib import Path

import numpy as np


_SPEC = importlib.util.spec_from_file_location(
    "_hcsn_implicit_dynamic", Path(__file__).resolve().parents[1]
    / "qvi_dynamic_v1" / "qvi_dynamic.py")
dynamic = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(dynamic)
DomainError = dynamic.DomainError
SCHEMA = "hcsn.qvi-implicit-coupling.finite-step.v1"


def _system_check(matrix, condition_limit, singular_floor):
    if not np.isfinite(matrix).all():
        raise DomainError("Nonfinite implicit system")
    try:
        singular_values = np.linalg.svd(matrix, compute_uv=False)
    except np.linalg.LinAlgError as error:
        raise DomainError("Implicit system decomposition failed") from error
    smallest = float(singular_values[-1])
    if smallest <= singular_floor:
        raise DomainError("Degenerate implicit system: singular value below floor")
    condition = float(singular_values[0] / smallest)
    if not np.isfinite(condition) or condition > condition_limit:
        raise DomainError("Ill-conditioned implicit system")
    return {"condition": condition, "smallest_singular_value": smallest}


def _linear_solve(matrix, right_hand_side, trace):
    _system_check(matrix, trace["condition_limit"], trace["singular_floor"])
    try:
        solution = np.linalg.solve(matrix, right_hand_side)
    except np.linalg.LinAlgError as error:
        raise DomainError("Implicit linear solve failed") from error
    scale = max(1., np.linalg.norm(matrix, np.inf) * np.linalg.norm(solution, np.inf)
                + np.linalg.norm(right_hand_side, np.inf))
    residual = np.linalg.norm(matrix @ solution - right_hand_side, np.inf)
    if (not np.isfinite(solution).all() or not np.isfinite([scale, residual]).all()
            or residual > 64 * len(matrix) * np.finfo(float).eps * scale):
        raise DomainError("Implicit linear solve failed its residual check")
    return solution


def _evaluate(trace, drive):
    layer, core = dynamic.modules()
    config, initial, layout = trace["config"], trace["initial"], trace["layout"]
    count, dimension = len(layout), len(initial)
    state, transition = np.empty(dimension), np.zeros((dimension, dimension))
    drive_state, channel_state = np.zeros((dimension, count)), np.zeros((dimension, 2 * count))
    for cell_index, (start, end, stop) in enumerate(layout):
        cell = config["cells"][cell_index]
        rates = core.coefficients(cell, drive[cell_index], trace["features"][cell_index])
        active, queue, _, _ = core.step(cell, initial[start:end], initial[end:stop], rates)
        state[start:end], state[end:stop] = active, queue
        transition[start:end, start:end] = np.eye(end - start) + cell["step"] * core.generator(
            rates["down"], rates["up"])
        transition[start:end, end] = cell["reset_distribution"]
        queue_indices = np.arange(end, stop - 1)
        transition[queue_indices, queue_indices + 1] = 1.
        transition[stop - 1, start] = cell["step"] * rates["down"][0]
        transfer = trace["transfers"][cell_index]
        drive_state[start:stop, cell_index] = transfer @ rates["down_input_derivative"]
        channel_state[start:stop, 2 * cell_index:2 * cell_index + 2] = (
            transfer @ rates["down_weight_jacobian"])
        if abs(state[start:stop].sum() - initial[start:stop].sum()) > 2e-12:
            raise DomainError("Finite step failed mass conservation")
    readout = config["L"] @ state
    centers = config["beta"] + config["H"] @ readout
    if not np.isfinite(centers).all() or np.any(np.abs(centers) > config["center_limit"]):
        raise DomainError("Center outside the declared numerical domain")
    roots = [layer.boundary_map(physical, center)
             for physical, center in zip(config["physics"], centers)]
    boundary = np.array([root["boundary"] for root in roots])
    slopes = np.array([root["center_derivative"] for root in roots])
    root_errors = []
    for root, geometry in zip(roots, trace["geometry"]):
        details = root["qvi"]
        bracket = np.asarray(details["bracket_final"], dtype=float)
        scaled_residual, root_tolerance = details["scaled_root_residual"], details["root_tolerance"]
        if (bracket.shape != (2,) or not np.isfinite(bracket).all()
                or bracket[1] < bracket[0] or not np.isfinite([scaled_residual, root_tolerance]).all()
                or scaled_residual < 0 or root_tolerance <= 0):
            raise DomainError("Invalid scalar QVI root diagnostics")
        diagnostic = max(scaled_residual, float(bracket[1] - bracket[0]))
        if diagnostic > root_tolerance:
            raise DomainError("Unconverged scalar QVI root")
        if not geometry["epsilon"] - 1e-12 <= root["center_derivative"] <= 1. + 1e-12:
            raise DomainError("Scalar QVI slope outside its admitted range")
        root_errors.append(diagnostic / details["lambda"])
    feedback_state = (config["W"] @ (slopes[:, None] * config["H"]) + config["Z"]) @ config["L"]
    following_drive = trace["inputs"] + config["W"] @ boundary + config["Z"] @ readout
    outputs = {"state": state, "boundary": boundary, "events": state[trace["event_indices"]],
               "drive": drive.copy(), "readout": readout, "centers": centers, "slopes": slopes,
               "transition": transition, "drive_state": drive_state, "channel_state": channel_state,
               "feedback_state": feedback_state, "system": np.eye(count) - feedback_state @ drive_state,
               "root_errors": np.array(root_errors), "following_drive": following_drive}
    if not all(np.isfinite(value).all() for value in outputs.values()):
        raise DomainError("Nonfinite finite-map output or derivative")
    outputs["regimes"] = tuple(root["regime"] for root in roots)
    return outputs


def solve(config, inputs, initial, *, tolerance=1e-12, max_iterations=200,
          condition_limit=1e10, singular_floor=1e-10, initial_drive=None):
    """Solve one probability-preserving same-step map; return only accepted tapes.

    W alone mixes cells; H and Z are local. L, physics and grid are fixed.
    The residual/root error estimate is computed, not a directed-rounding bound.
    """
    if (not np.isfinite([tolerance, condition_limit, singular_floor]).all()
            or tolerance <= 0 or condition_limit < 1 or singular_floor <= 0):
        raise DomainError("Invalid solver tolerances")
    if (isinstance(max_iterations, (bool, np.bool_))
            or not isinstance(max_iterations, (int, np.integer)) or max_iterations < 1):
        raise DomainError("A positive integer iteration budget is required")
    try:
        parameters, layout, mask, geometry = dynamic.checked(config)
        _, core = dynamic.modules()
        features = [core.features(cell) for cell in parameters["cells"]]
    except (ValueError, KeyError, TypeError, OverflowError, FloatingPointError) as error:
        raise DomainError("Invalid finite-model configuration: " + str(error)) from error
    count, dimension = len(layout), layout[-1][2]
    initial = dynamic.array(initial, (dimension,), "initial", True)
    inputs = dynamic.array(inputs, (count,), "inputs")
    center_weights = parameters["H"] @ parameters["L"]
    readout_bound = np.zeros((len(parameters["L"]), count))
    transfers, center_ranges = [], []
    for cell_index, (start, end, stop) in enumerate(layout):
        if abs(initial[start:stop].sum() - 1.) > 1e-12:
            raise DomainError("Each initial cell must have unit probability mass")
        cell = parameters["cells"][cell_index]
        node_indices = np.arange(end - start)
        destinations = np.r_[stop - start - 1, node_indices[:-1]]
        transfer = np.zeros((stop - start, end - start))
        transfer[node_indices, node_indices] = -1.
        transfer[destinations, node_indices] = 1.
        transfer *= cell["step"] * initial[None, start:end]
        transfers.append(transfer)
        maximum_slope = (cell["maximum_speed"] - cell["minimum_speed"]) / (4 * cell["spacing"])
        readout_bound[:, cell_index] = np.abs(parameters["L"][:, start:stop] @ transfer).sum(axis=1) * maximum_slope
        weights = center_weights[cell_index, start:stop]
        center_ranges.append(parameters["beta"][cell_index] + np.array([weights.min(), weights.max()]))
    center_ranges = np.array(center_ranges)
    if not np.isfinite(center_ranges).all() or np.any(np.abs(center_ranges) > parameters["center_limit"]):
        raise DomainError("Full simplex center range exceeds the numerical domain")
    contraction_matrix = (np.abs(parameters["W"]) @ np.abs(parameters["H"])
                          + np.abs(parameters["Z"])) @ readout_bound
    contraction = float(np.linalg.norm(contraction_matrix, np.inf))
    if not np.isfinite(contraction) or not contraction < 1.:
        raise DomainError("Global contraction certificate must be below one")
    trace = {"config": parameters, "layout": layout, "mask": mask, "geometry": geometry,
             "initial": initial, "inputs": inputs, "features": features, "transfers": transfers,
             "event_indices": np.array([stop - 1 for _, _, stop in layout]),
             "contraction": contraction, "center_ranges": center_ranges,
             "tolerance": tolerance, "condition_limit": condition_limit, "singular_floor": singular_floor}
    drive = inputs.copy() if initial_drive is None else dynamic.array(initial_drive, (count,), "initial_drive")
    for iteration in range(1, max_iterations + 1):
        try:
            trace.update(_evaluate(trace, drive))
        except (ValueError, OverflowError, FloatingPointError, ZeroDivisionError) as error:
            raise DomainError("Same-step evaluation rejected: " + str(error)) from error
        residual = float(np.linalg.norm(trace["following_drive"] - drive, np.inf))
        scalar_error = float(np.max(np.abs(parameters["W"]) @ trace["root_errors"]))
        estimate = (residual + scalar_error) / (1 - contraction)
        trace.update({"iterations": iteration, "residual": residual, "error_estimate": estimate})
        if np.isfinite(estimate) and max(estimate, float(np.max(trace["root_errors"]))) <= tolerance:
            trace.update(_system_check(trace["system"], condition_limit, singular_floor))
            trace.update({"schema": SCHEMA, "converged": True})
            return trace
        drive = trace["following_drive"]
    failure = DomainError("Unconverged same-step solve: iteration budget exhausted")
    failure.diagnostics = {name: trace[name] for name in ("iterations", "residual", "error_estimate", "contraction")}
    raise failure


def _tape(trace):
    if (not isinstance(trace, dict) or trace.get("schema") != SCHEMA
            or trace.get("converged") is not True):
        raise DomainError("A complete converged implicit tape is required")
    if (not np.isfinite([trace["error_estimate"], trace["tolerance"]]).all()
            or trace["error_estimate"] > trace["tolerance"]):
        raise DomainError("Unconverged implicit tape")
    return trace["config"], len(trace["layout"])


def jvp(trace, directions):
    """Implicit JVP for inputs, initial simplex state, W/Z/H/beta and channels."""
    config, count = _tape(trace)
    shapes = {name: config[name].shape for name in ("W", "Z", "H", "beta")}
    shapes.update({"initial": trace["initial"].shape, "inputs": (count,), "channels": (count, 2)})
    if not isinstance(directions, dict) or set(directions) - set(shapes):
        raise DomainError("Unknown tangent parameter")
    direction = {name: dynamic.array(directions.get(name, np.zeros(shape)), shape, name)
                 for name, shape in shapes.items()}
    if any(np.any(direction[name][~trace["mask"]] != 0) for name in ("Z", "H")):
        raise DomainError("Tangent leaves the local feedback parameter space")
    for start, _, stop in trace["layout"]:
        values = direction["initial"][start:stop]
        if abs(values.sum()) > 1e-12 * max(1., np.linalg.norm(values, 1)):
            raise DomainError("Initial-state tangent must preserve each cell's mass")
    direct_state = trace["transition"] @ direction["initial"] + trace["channel_state"] @ direction["channels"].ravel()
    direct_center = direction["beta"] + direction["H"] @ trace["readout"]
    right_hand_side = (direction["inputs"] + direction["W"] @ trace["boundary"]
                       + direction["Z"] @ trace["readout"] + config["W"] @ (trace["slopes"] * direct_center)
                       + trace["feedback_state"] @ direct_state)
    drive = _linear_solve(trace["system"], right_hand_side, trace)
    state = direct_state + trace["drive_state"] @ drive
    boundary = trace["slopes"] * (direct_center + config["H"] @ (config["L"] @ state))
    outputs = {"state": state, "boundary": boundary, "events": state[trace["event_indices"]], "drive": drive}
    if not all(np.isfinite(value).all() for value in outputs.values()):
        raise DomainError("Nonfinite implicit tangent")
    return outputs


def vjp(trace, cotangents):
    """Implicit VJP; initial-state covectors are ambient representatives."""
    config, count = _tape(trace)
    names = ("state", "boundary", "events", "drive")
    if not isinstance(cotangents, dict) or set(cotangents) - set(names):
        raise DomainError("Unknown output cotangent")
    seeds = {name: dynamic.array(cotangents.get(name, np.zeros_like(trace[name])), trace[name].shape, name)
             for name in names}
    state_seed = seeds["state"].copy()
    state_seed[trace["event_indices"]] += seeds["events"]
    state_seed += config["L"].T @ (config["H"].T @ (trace["slopes"] * seeds["boundary"]))
    multiplier = _linear_solve(trace["system"].T, seeds["drive"] + trace["drive_state"].T @ state_seed, trace)
    total_state = state_seed + trace["feedback_state"].T @ multiplier
    center_seed = trace["slopes"] * (seeds["boundary"] + config["W"].T @ multiplier)
    outputs = {"inputs": multiplier, "initial": trace["transition"].T @ total_state,
               "channels": (trace["channel_state"].T @ total_state).reshape(count, 2),
               "W": np.outer(multiplier, trace["boundary"]), "Z": np.outer(multiplier, trace["readout"]),
               "H": np.outer(center_seed, trace["readout"]), "beta": center_seed}
    for name in ("Z", "H"):
        outputs[name][~trace["mask"]] = 0.
    if not all(np.isfinite(value).all() for value in outputs.values()):
        raise DomainError("Nonfinite implicit adjoint")
    return outputs
