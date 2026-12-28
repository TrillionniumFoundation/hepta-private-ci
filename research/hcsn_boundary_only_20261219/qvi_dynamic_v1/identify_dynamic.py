"""Direct identification of the dynamic QVI finite model from complete states.

Inputs are only u, x and b trajectories plus known geometry and physics.
Unknown weights are erased before validation. This conditional full-state
result is not label-only learning on arbitrary tasks.
"""

import copy
import numpy as np
import qvi_dynamic as model


class IdentificationError(ValueError):
    """Incomplete, inconsistent or ill-conditioned observations cannot be fitted."""


def _solve(design, target, condition_limit, residual_limit):
    maximum = np.max(np.abs(design), axis=0)
    if np.any(maximum == 0):
        raise IdentificationError("Unexcited parameter column")
    scaled = design / maximum
    norm = np.linalg.norm(scaled, axis=0)
    left, singular, right = np.linalg.svd(scaled / norm, full_matrices=False)
    if len(singular) < design.shape[1] or singular[-1] <= singular[0] / condition_limit:
        raise IdentificationError("Design is rank deficient or exceeds the condition limit")
    scale = max(1., float(np.max(np.abs(target))))
    coefficients = (right.T @ ((left.T @ (target / scale)) / singular)) * scale / norm / maximum
    residual = design @ coefficients - target
    relative = float(np.linalg.norm(residual / scale) / max(1. / scale, np.linalg.norm(target / scale)))
    if (not np.isfinite(coefficients).all() or not np.isfinite(relative)
            or relative > residual_limit):
        raise IdentificationError("Observations do not fit the declared finite model")
    return coefficients, {"rows": len(design), "columns": design.shape[1],
                          "normalized_singular_values": singular,
                          "normalized_condition": float(singular[0] / singular[-1]),
                          "relative_residual": relative,
                          "max_absolute_residual": float(np.max(np.abs(residual)))}


def identify(known, observations, *, occupancy_floor=1e-8,
             sigmoid_margin=1e-7, condition_limit=1e8, residual_limit=1e-8):
    """Recover W, local Z/H, beta and Call/Risk coefficients without BP."""
    if not isinstance(observations, (list, tuple)) or not observations:
        raise IdentificationError("Nonempty fully observed trajectories are required")
    if (not np.isfinite([occupancy_floor, sigmoid_margin, condition_limit, residual_limit]).all()
            or min(occupancy_floor, sigmoid_margin, residual_limit) <= 0
            or sigmoid_margin >= .5 or condition_limit <= 1):
        raise IdentificationError("Invalid identification limits")
    geometry = copy.deepcopy(known)
    count, readouts = len(geometry["cells"]), len(geometry["L"])
    for name, shape in (("W", (count, count)), ("Z", (count, readouts)),
                        ("H", (count, readouts)), ("beta", (count,))):
        geometry[name] = np.zeros(shape)
    for cell in geometry["cells"]:
        cell["weight_call"] = cell["weight_risk"] = 0.
    p, layout, mask, _ = model.checked(geometry)
    layer, core = model.modules()
    dimension = layout[-1][2]
    local = [np.flatnonzero(mask[i]) for i in range(count)]
    if any(len(columns) == 0 for columns in local):
        raise IdentificationError("Every cell requires local observations")
    rate_design, rate_target, boundary_design, boundary_target = [[[] for _ in range(count)] for _ in range(4)]
    diagnostics, inverse_calls = [], 0
    for record in observations:
        u = np.asarray(record["u"], dtype=float)
        if u.ndim != 2 or len(u) < 1 or u.shape[1] != count:
            raise IdentificationError("u must be a nonempty time-by-cell array")
        steps = len(u)
        x = model.array(record["x"], (steps + 1, dimension), "x", True)
        b = model.array(record["b"], (steps + 1, count), "b")
        if not np.isfinite(u).all():
            raise IdentificationError("u is nonfinite")
        m = x[:-1] @ p["L"].T
        for i, (start, end, stop) in enumerate(layout):
            if np.max(np.abs(x[:, start:stop].sum(axis=1) - 1.)) > residual_limit:
                raise IdentificationError("Observed cell probability mass is not one")
            cell, physical = p["cells"][i], p["physics"][i]
            inverse = [layer.inverse_boundary(physical, value) for value in b[1:, i]]
            inverse_calls += steps
            centers = np.array([item["center"] for item in inverse])
            if np.any(np.abs(centers) > p["center_limit"] + 1e-10):
                raise IdentificationError("Boundary inverse leaves the center domain")
            active, following = x[:-1, start:end], x[1:, start:end]
            queue, next_queue = x[:-1, end:stop], x[1:, end:stop]
            if active.min() <= occupancy_floor:
                raise IdentificationError("Active occupancy is below the identifiable floor")
            h, dt = cell["spacing"], cell["step"]
            base = cell["diffusion_coefficient"] / h ** 2
            width = cell["maximum_speed"] - cell["minimum_speed"]
            if width <= 0:
                raise IdentificationError("Input identification requires a positive speed interval")
            delta = (following - active - queue[:, :1] * cell["reset_distribution"]) / dt
            tails = np.cumsum(delta[:, ::-1], axis=1)[:, ::-1]
            upward = np.zeros_like(active)
            upward[:, 1:] = base * active[:, :-1]
            down = (upward - tails) / active
            node_base = np.full(cell["nodes"], base)
            node_base[-1] += base
            probability = (h * (down - node_base) - cell["minimum_speed"]) / width
            if (not np.isfinite(probability).all() or np.any(probability <= sigmoid_margin)
                    or np.any(probability >= 1 - sigmoid_margin)):
                raise IdentificationError("Recovered rate leaves the logit interior")
            queue_error = max(float(np.max(np.abs(next_queue[:, -1] - dt * down[:, 0] * active[:, 0]))),
                              float(np.max(np.abs(next_queue[:, :-1] - queue[:, 1:]), initial=0.)))
            if queue_error > residual_limit:
                raise IdentificationError("Queue transition is inconsistent")
            argument = np.log(probability) - np.log1p(-probability)
            features = core.features(cell)
            common = np.column_stack((b[:-1], m[:, local[i]]))
            rate_design[i].append(np.column_stack((np.repeat(common, cell["nodes"], axis=0),
                np.tile(-features["call"], steps), np.tile(features["risk"], steps))))
            rate_target[i].append((argument - u[:, i, None]).reshape(-1))
            boundary_design[i].append(np.column_stack((np.ones(steps), m[:, local[i]])))
            boundary_target[i].append(centers)
            diagnostics.append({"cell": i, "steps": steps,
                                "minimum_occupancy": float(active.min()),
                                "minimum_sigmoid_margin": float(np.minimum(probability, 1 - probability).min()),
                                "queue_max_error": queue_error,
                                "inverse_roundtrip_max_error": max(item["roundtrip_error"] for item in inverse),
                                "inverse_max_slope": max(item["boundary_derivative"] for item in inverse)})
    fitted, fits = copy.deepcopy(p), []
    for i in range(count):
        rate, rate_fit = _solve(np.vstack(rate_design[i]), np.concatenate(rate_target[i]), condition_limit, residual_limit)
        boundary, boundary_fit = _solve(np.vstack(boundary_design[i]), np.concatenate(boundary_target[i]), condition_limit, residual_limit)
        if np.any(rate[-2:] < 0):
            raise IdentificationError("Recovered channels violate nonnegativity")
        fitted["W"][i] = rate[:count]
        fitted["Z"][i, local[i]] = rate[count:-2]
        fitted["cells"][i]["weight_call"], fitted["cells"][i]["weight_risk"] = rate[-2:]
        fitted["beta"][i], fitted["H"][i, local[i]] = boundary[0], boundary[1:]
        fits.append({"cell": i, "rate_fit": rate_fit, "boundary_fit": boundary_fit})
    model.checked(fitted)
    return {"config": fitted, "fits": fits, "transition_diagnostics": diagnostics,
            "optimizer_steps": 0, "svd_solves": 2 * count, "boundary_inverse_calls": inverse_calls,
            "observations": ["u", "x", "b"],
            "scope": "Fully observed finite dynamic QVI model with known physics; not label-only learning"}
