"""Batched analytic event tangents of an existing three-cell dynamic QVI trace.

No forward solve, QVI solve, scalar JVP, optimizer or experimental runner is
called here. The derivatives are those of the real-valued finite model using
the rates and boundary derivatives already recorded in the supplied trace.
"""

import numpy as np


TRACE_SCHEMA = "hcsn.qvi-dynamic.finite-flow.v1"
SHARED_COLUMNS = ("W[1,0]", "W[2,1]", "H[0,0]", "cell2.weight_call", "cell2.weight_risk")


def _array(value, shape, name):
    result = np.asarray(value)
    if result.shape != shape or result.dtype.kind not in "fiu" or not np.isfinite(result).all():
        raise ValueError(name + " has invalid finite real shape")
    return np.asarray(result, dtype=float)


def event_jacobian(trace, *, include_shared=True, include_initial_state=True):
    """Return the unscaled Jacobian of ``trace['e'][:, 1:].reshape(-1)``.

    Columns are the five shared parameters above, then each cell's anchored
    logits (last logit fixed at zero), then b0[0], b0[1]. Set include_shared
    to False for frozen-weight calibration, or include_initial_state to False
    for nominal/oracle fixed states. The usual 6/7/8-bin layout gives 25, 20
    or 5 columns. Other admitted three-cell layouts use their actual sizes.

    Initial-state columns require strictly positive unit-mass blocks. As in
    latent_fit.decode_state, b0[2] has no column; W[:, 2] must vanish. Its
    recorded value need not equal 0.6 because the observed events are exactly
    invariant to that value. Inputs, physics and all other coefficients stay
    fixed. Supply a prefix trace when only prefix observations are permitted.

    The result contains a (2 * steps, columns) ``jacobian``, ordered ``columns``
    names, shared/initial column counts, and work ``counts``. The trace is not
    modified. local_tangent_steps counts equivalent scalar-direction work;
    batched_cell_steps counts the actual cell updates, independently of width.
    """
    if any(not isinstance(value, (bool, np.bool_)) for value in (include_shared, include_initial_state)):
        raise ValueError("Column selectors must be boolean")
    if not include_shared and not include_initial_state:
        raise ValueError("At least one parameter block is required")
    if not isinstance(trace, dict) or trace.get("schema") != TRACE_SCHEMA:
        raise ValueError("A complete dynamic QVI trace is required")
    required = {"config", "layout", "u", "x", "b", "m", "boundary_slopes", "rates", "mask"}
    if not required <= set(trace):
        raise ValueError("The dynamic QVI trace is incomplete")
    config, layout = trace["config"], trace["layout"]
    if len(layout) != 3 or len(config["cells"]) != 3:
        raise ValueError("Exactly three cells are required")
    dimension, sizes, resets, time_steps = 0, [], [], []
    for block, cell in zip(layout, config["cells"]):
        if len(block) != 3 or any(isinstance(layout_offset, (bool, np.bool_)) or
                                  not isinstance(layout_offset, (int, np.integer)) for layout_offset in block):
            raise ValueError("Invalid cell layout")
        start, end, stop = block
        if start != dimension or not start < end < stop:
            raise ValueError("Cell layout must have contiguous active and queue blocks")
        if cell["nodes"] != end - start or cell["queue_length"] != stop - end:
            raise ValueError("Cell layout does not match its finite geometry")
        sizes.append(stop - start)
        resets.append(_array(cell["reset_distribution"], (end - start,), "reset distribution"))
        time_steps.append(float(cell["step"]))
        dimension = stop
    if not np.isfinite(time_steps).all() or min(time_steps) <= 0:
        raise ValueError("Cell time steps must be positive and finite")
    steps = len(trace["u"])
    if steps < 1 or np.asarray(trace["u"]).shape != (steps, 3):
        raise ValueError("A nonempty three-cell input trace is required")
    readout_matrix = np.asarray(config["L"])
    if readout_matrix.ndim != 2 or readout_matrix.shape[0] < 3:
        raise ValueError("Invalid local readout shape")
    readout_matrix = _array(readout_matrix, (len(readout_matrix), dimension), "L")
    coupling_matrix = _array(config["W"], (3, 3), "W")
    center_matrix = _array(config["H"], (3, len(readout_matrix)), "H")
    local_drive_matrix = _array(config["Z"], center_matrix.shape, "Z")
    if np.any(coupling_matrix[:, 2] != 0):
        raise ValueError("The third initial boundary must be exactly unobservable")
    mask = np.asarray(trace["mask"])
    if mask.shape != center_matrix.shape or (include_shared and not mask[0, 0]):
        raise ValueError("H[0,0] must be an admitted local parameter")
    states = _array(trace["x"], (steps + 1, dimension), "x")
    boundaries = _array(trace["b"], (steps + 1, 3), "b")
    readouts = _array(trace["m"], (steps, len(readout_matrix)), "m")
    boundary_slopes = _array(trace["boundary_slopes"], (steps, 3), "boundary slopes")
    if len(trace["rates"]) != steps or any(len(row) != 3 for row in trace["rates"]):
        raise ValueError("The trace must retain every cell's rates")

    shared = len(SHARED_COLUMNS) if include_shared else 0
    local = sum(size - 1 for size in sizes) + 2 if include_initial_state else 0
    width = shared + local
    names = list(SHARED_COLUMNS) if include_shared else []
    state_tangents, boundary_tangents = np.zeros((dimension, width)), np.zeros((3, width))
    if include_initial_state:
        column = shared
        for cell_index, (start, _end, stop) in enumerate(layout):
            probability = states[0, start:stop]
            if np.any(probability <= 0) or abs(probability.sum() - 1.) > 1e-12:
                raise ValueError("Anchored logits require strictly positive unit cell mass")
            size = stop - start
            state_tangents[start:stop, column:column + size - 1] = (
                np.diag(probability) - np.outer(probability, probability))[:, :-1]
            names.extend(f"initial_logits[{cell_index},{coordinate}]" for coordinate in range(size - 1))
            column += size - 1
        boundary_tangents[0, column], boundary_tangents[1, column + 1] = 1., 1.
        names.extend(("b0[0]", "b0[1]"))

    jacobian, batched_steps = np.empty((2 * steps, width)), 0
    for step_index in range(steps):
        readout_tangents = readout_matrix @ state_tangents
        drive_tangents = coupling_matrix @ boundary_tangents + local_drive_matrix @ readout_tangents
        center_tangents = center_matrix @ readout_tangents
        if include_shared:
            drive_tangents[1, 0] += boundaries[step_index, 0]
            drive_tangents[2, 1] += boundaries[step_index, 1]
            center_tangents[0, 2] += readouts[step_index, 0]
        next_boundary_tangents = boundary_slopes[step_index, :, None] * center_tangents
        next_state_tangents = np.empty_like(state_tangents)
        for cell_index, (start, end, stop) in enumerate(layout):
            rates, node_count, time_step = trace["rates"][step_index][cell_index], end - start, time_steps[cell_index]
            down_rates = _array(rates["down"], (node_count,), "down rates")
            up_rates = _array(rates["up"], (node_count,), "up rates")
            input_rate_derivative = _array(rates["down_input_derivative"], (node_count,), "input rate derivative")
            down_rate_tangents = input_rate_derivative[:, None] * drive_tangents[cell_index]
            if include_shared and cell_index == 2:
                down_rate_tangents[:, 3:5] += _array(
                    rates["down_weight_jacobian"], (node_count, 2), "channel rate derivative")
            active_mass = states[step_index, start:end]
            active_tangents, queue_tangents = state_tangents[start:end], state_tangents[end:stop]
            next_active_tangents = ((1 - time_step * (down_rates + up_rates))[:, None] * active_tangents
                                    - time_step * active_mass[:, None] * down_rate_tangents)
            next_active_tangents[:-1] += time_step * (
                down_rates[1:, None] * active_tangents[1:] + active_mass[1:, None] * down_rate_tangents[1:])
            next_active_tangents[1:] += time_step * up_rates[:-1, None] * active_tangents[:-1]
            next_active_tangents += resets[cell_index][:, None] * queue_tangents[0]
            event_tangent = time_step * (down_rates[0] * active_tangents[0] + active_mass[0] * down_rate_tangents[0])
            next_state_tangents[start:end] = next_active_tangents
            next_state_tangents[end:stop - 1] = queue_tangents[1:]
            next_state_tangents[stop - 1] = event_tangent
            if cell_index > 0:
                jacobian[2 * step_index + cell_index - 1] = event_tangent
            batched_steps += 1
        if not np.isfinite(next_state_tangents).all() or not np.isfinite(next_boundary_tangents).all():
            raise ValueError("Nonfinite batched tangent")
        state_tangents, boundary_tangents = next_state_tangents, next_boundary_tangents
    return {"jacobian": jacobian, "columns": tuple(names), "shared_columns": shared,
            "initial_state_columns": local,
            "counts": {"scalar_qvi_solves": 0, "scalar_root_iterations": 0,
                       "local_tangent_steps": batched_steps * width,
                       "batched_cell_steps": batched_steps}}
