"""Uniform multi-step stability bounds for the exact finite implicit model."""

import math

import numpy as np

import implicit_coupling as model


def lower_transition(cell):
    """Entrywise lower transition, uniform over all finite real drives."""
    nodes, queue = cell["nodes"], cell["queue_length"]
    step, spacing = cell["step"], cell["spacing"]
    diffusion = cell["diffusion"] ** 2 / (2 * spacing ** 2)
    down_minimum = np.full(nodes, diffusion + cell["minimum_speed"] / spacing)
    down_maximum = np.full(nodes, diffusion + cell["maximum_speed"] / spacing)
    upward = np.full(nodes, diffusion)
    down_minimum[-1] += diffusion
    down_maximum[-1] += diffusion
    upward[-1] = 0.
    matrix = np.zeros((nodes + queue, nodes + queue))
    active = np.arange(nodes)
    matrix[active, active] = 1 - step * (down_maximum + upward)
    matrix[np.arange(nodes - 1), np.arange(1, nodes)] = step * down_minimum[1:]
    matrix[np.arange(1, nodes), np.arange(nodes - 1)] = step * upward[:-1]
    matrix[-1, 0] = step * down_minimum[0]
    matrix[:nodes, nodes] = cell["reset_distribution"]
    matrix[np.arange(nodes, nodes + queue - 1), np.arange(nodes + 1, nodes + queue)] = 1.
    if not np.isfinite(matrix).all() or np.any(matrix < 0) or np.max(matrix.sum(axis=0)) > 1 + 1e-12:
        raise model.DomainError("Invalid nonnegative substochastic lower transition")
    return matrix


def analyze(config, block_length):
    """Compute a sufficient uniform contraction bound, without a fit or RNG.

    Floating evaluations are diagnostics of a real-arithmetic theorem, not
    directed-rounding enclosures. A failed sufficient condition is inconclusive.
    """
    if isinstance(block_length, (bool, np.bool_)) or not isinstance(block_length, (int, np.integer)) or block_length < 1:
        raise model.DomainError("Positive integer block length required")
    parameters, layout, _, _ = model.dynamic.checked(config)
    center_rows = parameters["H"] @ parameters["L"]
    local_rows = parameters["Z"] @ parameters["L"]
    center_ranges, center_gains, local_gains, drive_gains = [], [], [], []
    lower, minorization = [], []
    solver_readout_bound = np.zeros((len(parameters["L"]), len(layout)))
    for cell_index, (start, end, stop) in enumerate(layout):
        cell = parameters["cells"][cell_index]
        center_row, local_row = center_rows[cell_index, start:stop], local_rows[cell_index, start:stop]
        center_ranges.append(parameters["beta"][cell_index] + np.array([center_row.min(), center_row.max()]))
        center_gains.append(float(np.ptp(center_row) / 2))
        local_gains.append(float(np.ptp(local_row) / 2))
        maximum_slope = (cell["maximum_speed"] - cell["minimum_speed"]) / (4 * cell["spacing"])
        drive_gains.append(2 * cell["step"] * maximum_slope)
        transfer = np.zeros((stop - start, end - start))
        active = np.arange(end - start)
        transfer[active, active] = -1.
        transfer[np.r_[stop - start - 1, active[:-1]], active] = 1.
        solver_readout_bound[:, cell_index] = (
            np.abs(parameters["L"][:, start:stop] @ transfer).max(axis=1) * cell["step"] * maximum_slope)
        envelope = lower_transition(cell)
        power = np.linalg.matrix_power(envelope, int(block_length))
        lower.append(envelope)
        minorization.append(float(power.min(axis=1).sum()))
    center_ranges = np.asarray(center_ranges)
    if not np.isfinite(center_ranges).all() or np.any(np.abs(center_ranges) > parameters["center_limit"]):
        raise model.DomainError("Full simplex center ranges exceed the model domain")
    feedback_rows = np.abs(parameters["W"]) @ np.asarray(center_gains) + local_gains
    drive_gain, feedback_gain = max(drive_gains), float(np.max(feedback_rows))
    contraction = drive_gain * feedback_gain
    solver_matrix = (np.abs(parameters["W"]) @ np.abs(parameters["H"]) + np.abs(parameters["Z"])) @ solver_readout_bound
    solver_contraction = float(np.linalg.norm(solver_matrix, np.inf))
    alpha = min(minorization)
    if not np.isfinite([contraction, solver_contraction, alpha]).all() or not 0 <= alpha <= 1:
        raise model.DomainError("Nonfinite or invalid uniform bound")
    result = {"schema": "hcsn.implicit-uniform-stability.v1", "block_length": int(block_length),
              "center_ranges": center_ranges, "center_gains": center_gains, "local_gains": local_gains,
              "drive_gains": drive_gains, "drive_gain": drive_gain, "feedback_gain": feedback_gain,
              "drive_contraction": contraction, "implementation_contraction_bound": solver_contraction,
              "lower_transitions": lower, "cell_minorizations": minorization, "minorization": alpha,
              "admitted": False, "arithmetic": "binary64; no directed-rounding claim"}
    if contraction >= 1:
        result["reason"] = "Uniform drive contraction sufficient condition failed"
        return result
    growth_log = -math.log1p(-contraction)
    if block_length * growth_log > math.log(np.finfo(float).max):
        result["reason"] = "Multi-step perturbation bound exceeds the representable range"
        return result
    block_factor = 1 - alpha + math.expm1(block_length * growth_log)
    within_block = math.exp((block_length - 1) * growth_log)
    result.update(block_contraction_bound=block_factor, within_block_amplification=within_block,
                  input_step_gain=drive_gain / (1 - contraction))
    if block_factor < 1 and solver_contraction < 1:
        result.update(admitted=True, reason="Uniform multi-step sufficient condition holds",
                      bounded_input_gain=within_block * block_length * result["input_step_gain"] / (1 - block_factor))
    else:
        result["reason"] = "Multi-step or implementation sufficient condition failed; stability undecided"
    return result


def tangent_block_bound(matrix, layout):
    """Upper norm on cellwise zero-mass tangents in maximum cell L1 norm."""
    dimension = layout[-1][2]
    matrix = np.asarray(matrix, dtype=float)
    if matrix.shape != (dimension, dimension) or not np.isfinite(matrix).all():
        raise model.DomainError("Invalid state derivative matrix")
    row_bounds = []
    for output_start, _, output_stop in layout:
        total = 0.
        for input_start, _, input_stop in layout:
            block = matrix[output_start:output_stop, input_start:input_stop]
            diameter = max(float(np.linalg.norm(block[:, left] - block[:, right], 1))
                           for left in range(block.shape[1]) for right in range(left))
            total += diameter / 2
        row_bounds.append(total)
    return max(row_bounds)
