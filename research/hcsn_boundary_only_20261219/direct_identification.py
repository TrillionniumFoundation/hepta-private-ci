"""Identify finite population-flow parameters from fully observed transitions.

The observations contain only inputs, probability/queue states and boundaries.
They contain no saved rates, preactivations, derivatives or teacher weights.
The grid, diffusion, speed interval, reset, L, B and alpha must be known.
This is system identification with state supervision, not label-only learning.
"""

import copy
import numpy as np

import boundary_only


class IdentificationError(ValueError):
    """The observations do not qualify a unique well-conditioned direct solve."""


def _finite_array(value, name):
    result = np.asarray(value, dtype=np.float64)
    if not np.isfinite(result).all():
        raise IdentificationError(name + " contains nonfinite values")
    return result


def _solve(design, target, condition_limit, relative_residual_limit):
    maximum = np.max(np.abs(design), axis=0)
    if np.any(maximum == 0):
        raise IdentificationError("An unexcited parameter column is not identifiable")
    scaled = design / maximum
    scale = np.linalg.norm(scaled, axis=0)
    normalized = scaled / scale
    try:
        left, singular, right = np.linalg.svd(normalized, full_matrices=False)
    except np.linalg.LinAlgError as error:
        raise IdentificationError("Design SVD did not converge") from error
    if len(singular) < design.shape[1] or singular[-1] <= singular[0] / condition_limit:
        raise IdentificationError("Design rank or condition does not identify every parameter")
    target_scale = max(1., float(np.max(np.abs(target))))
    with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
        coefficients = (right.T @ ((left.T @ (target / target_scale)) / singular)) / scale
        coefficients *= target_scale / maximum
        residual = design @ coefficients - target
    if not np.isfinite(coefficients).all() or not np.isfinite(residual).all():
        raise IdentificationError("Unrepresentable solve or residual")
    relative = float(np.linalg.norm(residual / target_scale)
                     / max(1. / target_scale, np.linalg.norm(target / target_scale)))
    if not np.isfinite(relative):
        raise IdentificationError("Unrepresentable relative residual")
    if relative > relative_residual_limit:
        raise IdentificationError("Observed transitions do not fit the declared model")
    return coefficients, {
        "rows": design.shape[0], "columns": design.shape[1],
        "normalized_singular_values": singular.tolist(),
        "normalized_condition": float(singular[0] / singular[-1]),
        "relative_residual": relative,
        "max_absolute_residual": float(np.max(np.abs(residual))),
    }


def identify(known, observations, *, occupancy_floor=1e-8,
             sigmoid_margin=1e-7, condition_limit=1e8,
             relative_residual_limit=1e-8):
    """Recover W, local Z/H, beta and both local channel weights.

    ``known`` is a strict boundary-only configuration with arbitrary unknown
    weights; those weights are never read during identification. Each observation
    is a mapping with u[T,2], x[T+1,D], b[T+1,2]. The list may contain several
    trajectories with different initial states. Full column rank is required.
    Floating point inversion has a declared interior domain and residual check.
    """
    if not isinstance(observations, (list, tuple)) or not observations:
        raise IdentificationError("At least one fully observed trajectory is required")
    limits = (occupancy_floor, sigmoid_margin, condition_limit, relative_residual_limit)
    if not all(np.isfinite(v) and v > 0 for v in limits):
        raise IdentificationError("Identification limits must be finite and positive")
    if sigmoid_margin >= .5 or condition_limit <= 1:
        raise IdentificationError("Invalid inverse domain or condition limit")
    # Validate only the supplied known geometry. Unknown teacher parameters
    # are replaced before validation, so their values cannot influence the fit.
    try:
        geometry = copy.deepcopy(known)
        observable_count = len(geometry["L"])
        for name, shape in (("W", (2, 2)), ("Z", (2, observable_count)),
                            ("H", (2, observable_count)), ("beta", (2,))):
            geometry[name] = np.zeros(shape)
        for cell in geometry["cells"]:
            cell["weight_call"] = cell["weight_risk"] = 0.
        known = boundary_only.checked(geometry)
    except (ValueError, KeyError, TypeError, OverflowError) as error:
        raise IdentificationError("Invalid known boundary-only geometry: " + str(error)) from error
    cells = known["cells"]
    if len(cells) != 2:
        raise IdentificationError("This implementation identifies exactly two cells")
    layout, offset = [], 0
    for cell in cells:
        n, q = cell["nodes"], cell["queue_length"]
        if isinstance(n, bool) or isinstance(q, bool) or int(n) != n or int(q) != q or n < 2 or q < 1:
            raise IdentificationError("Invalid probability grid or queue length")
        n, q = int(n), int(q)
        layout.append((offset, offset + n, offset + n + q))
        offset += n + q
    L = _finite_array(known["L"], "L")
    B = _finite_array(known["B"], "B")
    alpha = float(known["alpha"])
    if L.ndim != 2 or L.shape[1] != offset or B.shape != (2, 2):
        raise IdentificationError("Known readout or boundary scale has the wrong shape")
    if np.any(B - np.diag(np.diag(B))) or np.any(np.diag(B) == 0):
        raise IdentificationError("Boundary identification needs a nonzero diagonal B")
    if not np.isfinite(alpha) or not 0 < alpha <= 1:
        raise IdentificationError("Boundary identification requires positive alpha")
    owners = []
    for row in L:
        touched = [i for i, (start, _, end) in enumerate(layout) if np.any(row[start:end] != 0)]
        if len(touched) != 1:
            raise IdentificationError("Every L row must observe exactly one cell")
        owners.append(touched[0])
    owners = np.asarray(owners)
    local_columns = [np.flatnonzero(owners == i) for i in range(2)]
    if any(columns.size == 0 for columns in local_columns):
        raise IdentificationError("Each cell needs a local observable")
    rows = [[], []]
    targets = [[], []]
    filter_rows = [[], []]
    filter_targets = [[], []]
    diagnostics = []
    for observation in observations:
        u = _finite_array(observation["u"], "u")
        x = _finite_array(observation["x"], "x")
        b = _finite_array(observation["b"], "b")
        if u.ndim != 2 or u.shape[1] != 2 or u.shape[0] < 1:
            raise IdentificationError("u must have shape (T, 2), T > 0")
        steps = u.shape[0]
        if x.shape != (steps + 1, offset) or b.shape != (steps + 1, 2) or np.any(x < 0):
            raise IdentificationError("Observed state shapes or probabilities are invalid")
        moments = x[:-1] @ L.T
        scaled_boundary = (b[1:] - (1 - alpha) * b[:-1]) / (alpha * np.diag(B))
        if np.any(np.abs(scaled_boundary) >= 1 - sigmoid_margin):
            raise IdentificationError("Boundary filter inverse is saturated")
        eta = np.arctanh(scaled_boundary)
        eta_limit = float(known.get("filter_eta_limit", 1.))
        if np.any(np.abs(eta) > eta_limit + 1e-10):
            raise IdentificationError("Observed boundary leaves the declared filter domain")
        for i, cell in enumerate(cells):
            start, active_end, end = layout[i]
            active = x[:-1, start:active_end]
            following = x[1:, start:active_end]
            queue = x[:-1, active_end:end]
            next_queue = x[1:, active_end:end]
            if np.min(active) <= occupancy_floor:
                raise IdentificationError("Unobserved or too-small active occupancy cannot identify rates")
            h, dt = float(cell["spacing"]), float(cell["step"])
            diffusion = float(cell["diffusion"])
            vmin, vmax = float(cell["minimum_speed"]), float(cell["maximum_speed"])
            decay, gain = float(cell["feature_decay"]), float(cell["feature_gain"])
            if not all(np.isfinite(v) and v > 0 for v in (h, dt, diffusion, vmin, decay, gain)):
                raise IdentificationError("Invalid known physical scale")
            if not np.isfinite(vmax) or vmax <= vmin:
                raise IdentificationError("A positive speed interval is required to identify drive")
            base = .5 * diffusion**2 / h**2
            if not np.isfinite(base) or dt * (2 * base + vmax / h) > 1:
                raise IdentificationError("Known grid violates the positivity condition")
            reset = _finite_array(cell["reset_distribution"], "reset")
            n = active.shape[1]
            if reset.shape != (n,) or np.any(reset < 0) or abs(reset.sum() - 1) > 1e-12:
                raise IdentificationError("Invalid reset distribution")
            delta = (following - active - queue[:, :1] * reset) / dt
            tails = np.cumsum(delta[:, ::-1], axis=1)[:, ::-1]
            upward_inflow = np.zeros_like(active)
            upward_inflow[:, 1:] = base * active[:, :-1]
            down = (upward_inflow - tails) / active
            base_at_node = np.full(n, base)
            base_at_node[-1] += base
            speed = h * (down - base_at_node)
            probability = (speed - vmin) / (vmax - vmin)
            if not np.isfinite(probability).all() or np.any(probability <= sigmoid_margin) or np.any(probability >= 1 - sigmoid_margin):
                raise IdentificationError("Recovered drive is outside the identifiable sigmoid interior")
            queue_error = max(float(np.max(np.abs(next_queue[:, -1] - dt * down[:, 0] * active[:, 0]))),
                              float(np.max(np.abs(next_queue[:, :-1] - queue[:, 1:]), initial=0.)))
            if queue_error > relative_residual_limit:
                raise IdentificationError("Observed refractory queue violates the transition law")
            argument = np.log(probability) - np.log1p(-probability)
            grid = h * np.arange(1, n + 1)
            z = decay * grid
            F = np.expm1(-z) + z
            small = z < 1e-3
            if np.any(small):
                y = z[small]
                F[small] = y*y*(.5 + y*(-1/6 + y*(1/24 + y*(-1/120 + y/720))))
            call = gain / decay * F
            risk = (1 + z) * np.exp(-z)
            columns = local_columns[i]
            common = np.column_stack((b[:-1], moments[:, columns]))
            expanded = np.repeat(common, n, axis=0)
            design = np.column_stack((expanded, np.tile(-call, steps), np.tile(risk, steps)))
            rows[i].append(design)
            targets[i].append((argument - u[:, i, None]).reshape(-1))
            filter_rows[i].append(np.column_stack((np.ones(steps), moments[:, columns])))
            filter_targets[i].append(eta[:, i])
            diagnostics.append({"cell": i, "steps": steps, "minimum_occupancy": float(active.min()),
                                "minimum_sigmoid_margin": float(np.minimum(probability, 1-probability).min()),
                                "queue_max_error": queue_error})
    result = copy.deepcopy(known)
    result["W"], result["Z"], result["H"], result["beta"] = (
        np.zeros((2, 2)), np.zeros((2, L.shape[0])), np.zeros((2, L.shape[0])), np.zeros(2))
    fits = []
    for i in range(2):
        columns = local_columns[i]
        theta, drive_fit = _solve(np.vstack(rows[i]), np.concatenate(targets[i]),
                                  condition_limit, relative_residual_limit)
        gamma, filter_fit = _solve(np.vstack(filter_rows[i]), np.concatenate(filter_targets[i]),
                                   condition_limit, relative_residual_limit)
        if np.any(theta[-2:] < 0):
            raise IdentificationError("Identified channel weights violate nonnegativity")
        result["W"][i] = theta[:2]
        result["Z"][i, columns] = theta[2:-2]
        result["cells"][i]["weight_call"], result["cells"][i]["weight_risk"] = theta[-2:]
        result["beta"][i], result["H"][i, columns] = gamma[0], gamma[1:]
        fits.append({"cell": i, "drive": drive_fit, "filter": filter_fit})
    return {"config": result, "fits": fits, "transition_diagnostics": diagnostics,
            "method": "fully-observed-transition-direct-identification-v1",
            "optimizer_steps": 0, "uses_label_only_supervision": False}
