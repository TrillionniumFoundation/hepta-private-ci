"""Local equivalent initializations for a three-cell delayed boundary chain."""

import numpy as np


def transition_matrix(cell, rates):
    nodes, queue = cell["nodes"], cell["queue_length"]
    time_step = cell["step"]
    down, up = np.asarray(rates["down"]), np.asarray(rates["up"])
    matrix = np.zeros((nodes + queue, nodes + queue))
    matrix[np.arange(nodes), np.arange(nodes)] = 1. - time_step * (down + up)
    matrix[np.arange(nodes - 1), np.arange(1, nodes)] = time_step * down[1:]
    matrix[np.arange(1, nodes), np.arange(nodes - 1)] = time_step * up[:-1]
    matrix[:nodes, nodes] = cell["reset_distribution"]
    matrix[np.arange(nodes, nodes + queue - 1), np.arange(nodes + 1, nodes + queue)] = 1.
    matrix[-1, 0] = time_step * down[0]
    if not np.isfinite(matrix).all() or np.any(matrix < 0.) or not np.allclose(matrix.sum(axis=0), 1., atol=2e-15, rtol=0.):
        raise ValueError("Transition must be finite, nonnegative and column stochastic")
    return matrix


def equivalent_initialization(model, trace, initial_messages, *, singular_floor=1e-12):
    """Retain every observed event while transporting two initial messages.

    The input is a complete accepted three-cell trace with Z=0, strict chain
    W[1,0], W[2,1], and at least two terminal refractory slots. The returned
    probabilities must remain strictly interior. This is a local construction,
    not a promise that arbitrary replacement messages stay in the simplex or
    the fitting protocol's bounded logit domain. No fitting or clipping occurs.
    """
    config, layout, _mask, _geometry = model.checked(trace["config"])
    if trace.get("schema") != model.SCHEMA or len(layout) != 3 or len(trace["u"]) < 2:
        raise ValueError("A complete three-cell trace of at least two steps is required")
    expected = np.zeros((3, 3))
    expected[1, 0], expected[2, 1] = config["W"][1, 0], config["W"][2, 1]
    if np.any(config["W"] != expected) or np.any(config["Z"] != 0.):
        raise ValueError("Only the strict delayed chain with Z=0 is admitted")
    if config["cells"][2]["queue_length"] < 2:
        raise ValueError("Two terminal refractory slots are required to retain both early events")
    replacement = model.array(initial_messages, (2,), "replacement initial messages")
    if not np.isfinite(singular_floor) or singular_floor <= 0.:
        raise ValueError("Positive finite singular-value floor required")
    initial = trace["x"][0].copy()
    if np.any(initial <= 0.):
        raise ValueError("The local gauge requires strictly interior probabilities")
    boundary = trace["b"][0].copy()
    boundary[:2] = replacement
    layer, core = model.modules()
    diagnostics = []

    def solve(matrix, target, name):
        singular = np.linalg.svd(matrix, compute_uv=False)
        if not np.isfinite(singular).all() or singular[-1] <= singular_floor:
            raise ValueError("Noninvertible or numerically rejected transition: " + name)
        solution = np.linalg.solve(matrix, target)
        residual = float(np.max(np.abs(matrix @ solution - target)))
        if not np.isfinite(solution).all() or residual > 1e-12:
            raise ValueError("Transition solve residual rejected: " + name)
        diagnostics.append({"name": name, "smallest_singular_value": float(singular[-1]),
                            "condition_number": float(singular[0] / singular[-1]), "residual": residual})
        return solution

    middle_start, _middle_end, middle_stop = layout[1]
    middle_drive = trace["u"][0, 1] + config["W"][1, 0] * boundary[0]
    middle_rates = core.coefficients(config["cells"][1], middle_drive, trace["features"][1])
    middle_matrix = transition_matrix(config["cells"][1], middle_rates)
    initial[middle_start:middle_stop] = solve(middle_matrix, trace["x"][1, middle_start:middle_stop], "middle_step0")
    middle_center = config["beta"][1] + config["H"][1] @ (config["L"] @ initial)
    if not np.isfinite(middle_center) or abs(middle_center) > config["center_limit"]:
        raise ValueError("Transported center is outside the accepted domain")
    middle_root = layer.boundary_map(config["physics"][1], middle_center)
    next_middle_boundary = middle_root["boundary"]
    terminal_drives = (trace["u"][0, 2] + config["W"][2, 1] * boundary[1],
                       trace["u"][1, 2] + config["W"][2, 1] * next_middle_boundary)
    terminal_matrices = [transition_matrix(config["cells"][2], core.coefficients(
                         config["cells"][2], drive, trace["features"][2])) for drive in terminal_drives]
    terminal_start, _terminal_end, terminal_stop = layout[2]
    initial[terminal_start:terminal_stop] = solve(terminal_matrices[1] @ terminal_matrices[0],
        trace["x"][2, terminal_start:terminal_stop], "terminal_steps0_and1")
    if np.any(initial <= 0.):
        raise ValueError("Replacement messages leave the interior simplex; no clipping or fallback")
    mass = np.asarray([initial[start:stop].sum() for start, _end, stop in layout])
    if not np.isfinite(initial).all() or np.max(np.abs(mass - 1.)) > 1e-12:
        raise ValueError("Transported probabilities do not have unit cell mass")
    return {"initial": initial, "boundary": boundary, "middle_boundary_at_step1": next_middle_boundary,
            "linear_solves": diagnostics, "cell_mass": mass,
            "counts": {"scalar_qvi_solves": 1, "scalar_root_iterations": middle_root["qvi"]["iterations"],
                       "coefficient_evaluations": 3, "linear_system_solves": 2},
            "scope": "Local initial-message equivalence; shared parameters and all input rows stay fixed."}
