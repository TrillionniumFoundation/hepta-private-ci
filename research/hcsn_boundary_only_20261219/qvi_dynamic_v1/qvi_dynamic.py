"""Causal finite population network emitting actual local stationary QVI roots.

Only W mixes cells. Every new boundary is B_QVI(beta + H L x), without a
tanh replacement or boundary interpolation. The margin-grid Markov rates and
fixed margin reset are designed dynamics: this is not a discretization of the
fixed-absolute-reset Brownian control problem defining B_QVI.
"""

import hashlib
import importlib.util
from pathlib import Path

import numpy as np


SCHEMA = "hcsn.qvi-dynamic.finite-flow.v1"
_MODULES = None
DEPENDENCIES = {
    "qvi_boundary_layer.py": "5b5305d000ced35988733901c4f42bf2aa0e2198377fe12eee3d29d768d5eed8",
    "population_flow.py": "78d46ef1cf7c2b3aae2e54ff9626fe8b04044c23db1ad6a304a85cf64c84bb9d",
}


class DomainError(ValueError):
    """Invalid finite-model inputs or an unaccepted scalar QVI solve."""


def modules():
    global _MODULES
    if _MODULES is None:
        directory = Path(__file__).resolve().parent.parent
        paths = [directory / "qvi_boundary_layer.py",
                 directory.parent / "hcsn_audit_20261219" /
                 "causal_population_completion_v1" / "population_flow.py"]
        loaded = []
        for path in paths:
            if hashlib.sha256(path.read_bytes()).hexdigest() != DEPENDENCIES[path.name]:
                raise DomainError("Frozen dependency changed: " + path.name)
            spec = importlib.util.spec_from_file_location("_qvi_dynamic_" + path.stem, path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            loaded.append(module)
        _MODULES = tuple(loaded)
    return _MODULES


def array(value, shape, name, nonnegative=False):
    result = np.asarray(value, dtype=float)
    if result.shape != shape or not np.isfinite(result).all():
        raise DomainError(name + " has invalid shape or nonfinite values")
    if nonnegative and np.any(result < 0):
        raise DomainError(name + " must be nonnegative")
    return result.copy()


def checked(config):
    layer, core = modules()
    if not isinstance(config, dict) or not isinstance(config.get("cells"), (list, tuple)):
        raise DomainError("A cells list is required")
    count = len(config["cells"])
    if count < 1 or len(config.get("physics", [])) != count:
        raise DomainError("Each cell requires fixed QVI physics")
    cells, physics, geometry, layout = [], [], [], []
    offset = 0
    for cell, physical in zip(config["cells"], config["physics"]):
        p, g = layer._physics(physical)
        c = core.checked(cell)
        for name, expected in (("feature_decay", g["lambda"]),
                               ("feature_gain", p["reward_slope"] / p["discount"]),
                               ("diffusion", p["diffusion"]),
                               ("refractory", c["queue_length"] * c["step"])):
            actual = p["refractory"] if name == "refractory" else c[name]
            if abs(actual - expected) > 8 * np.finfo(float).eps * max(1., abs(expected)):
                raise DomainError("QVI and finite-cell " + name + " differ")
        end = offset + c["nodes"]
        stop = end + c["queue_length"]
        layout.append((offset, end, stop))
        offset = stop
        cells.append(c)
        physics.append(p)
        geometry.append(g)
    if any(cell["step"] != cells[0]["step"] for cell in cells):
        raise DomainError("All cells require the same binary64 time step")
    L = np.asarray(config["L"], dtype=float)
    if L.ndim != 2 or L.shape[0] < count or L.shape[1] != offset or not np.isfinite(L).all():
        raise DomainError("Invalid local readout matrix")
    owners = config.get("readout_owners", [])
    if len(owners) != len(L) or any(isinstance(v, (bool, np.bool_)) or
            not isinstance(v, (int, np.integer)) or not 0 <= v < count for v in owners):
        raise DomainError("Readout owners must be integer cell indices")
    mask = np.zeros((count, len(L)), dtype=bool)
    for row, owner in enumerate(owners):
        start, _, stop = layout[owner]
        if np.any(L[row, :start] != 0) or np.any(L[row, stop:] != 0):
            raise DomainError("A readout accesses a different cell")
        mask[owner, row] = True
    p = {"cells": cells, "physics": physics, "L": L.copy(),
         "readout_owners": tuple(int(v) for v in owners)}
    for name, shape in (("W", (count, count)), ("Z", mask.shape),
                        ("H", mask.shape), ("beta", (count,))):
        p[name] = array(config[name], shape, name)
    if any(np.any(p[name][~mask] != 0) for name in ("Z", "H")):
        raise DomainError("Z and H must be local; W is the only cross-cell channel")
    p["center_limit"] = float(config.get("center_limit", 20.))
    if not np.isfinite(p["center_limit"]) or not 0 < p["center_limit"] <= 20.:
        raise DomainError("center_limit must be positive and at most 20")
    return p, layout, mask, geometry


def forward(config, inputs, x0, b0, cell_order=None):
    """Synchronous finite flow with one QVI root per cell and time step."""
    layer, core = modules()
    p, layout, mask, geometry = checked(config)
    count, dimension = len(layout), layout[-1][2]
    u = np.asarray(inputs, dtype=float)
    if u.ndim != 2 or u.shape[1] != count or len(u) < 1 or not np.isfinite(u).all():
        raise DomainError("inputs must be a nonempty finite time-by-cell array")
    order = tuple(range(count)) if cell_order is None else tuple(cell_order)
    if (any(isinstance(i, (bool, np.bool_)) or not isinstance(i, (int, np.integer)) for i in order)
            or sorted(order) != list(range(count))):
        raise DomainError("cell_order must permute all cell indices")
    steps, readouts = len(u), len(p["L"])
    trace = {"schema": SCHEMA, "config": p, "layout": layout, "mask": mask,
             "u": u.copy(), "x": np.zeros((steps + 1, dimension)),
             "b": np.zeros((steps + 1, count)), "m": np.zeros((steps, readouts)),
             "I": np.zeros((steps, count)), "centers": np.zeros((steps, count)),
             "boundary_slopes": np.zeros((steps, count)), "e": np.zeros((steps, count)),
             "releases": np.zeros((steps, count)), "rates": [], "qvi": [],
             "features": [core.features(cell) for cell in p["cells"]]}
    trace["x"][0] = array(x0, (dimension,), "x0", True)
    trace["b"][0] = array(b0, (count,), "b0")
    for start, _, stop in layout:
        if abs(trace["x"][0, start:stop].sum() - 1.) > 1e-12:
            raise DomainError("Each initial cell must have unit total probability mass")
    scalar_iterations = 0
    for step in range(steps):
        rates, roots = [None] * count, [None] * count
        try:
            x, b = trace["x"][step], trace["b"][step]
            m = trace["m"][step] = p["L"] @ x
            drive = trace["I"][step] = u[step] + p["W"] @ b + p["Z"] @ m
            centers = trace["centers"][step] = p["beta"] + p["H"] @ m
            if not np.isfinite([drive, centers]).all() or np.any(np.abs(centers) > p["center_limit"]):
                raise DomainError("Nonfinite drive or center outside the declared domain")
            for i in order:
                start, end, stop = layout[i]
                root = layer.boundary_map(p["physics"][i], centers[i])
                slope = root["center_derivative"]
                if (not np.isfinite([root["boundary"], slope]).all() or
                        not geometry[i]["epsilon"] - 1e-12 <= slope <= 1. + 1e-12):
                    raise DomainError("QVI root or derivative failed admission")
                roots[i] = {"boundary": root["boundary"], "center_derivative": slope,
                            "regime": root["regime"], "iterations": root["qvi"]["iterations"],
                            "scaled_root_residual": root["qvi"]["scaled_root_residual"]}
                scalar_iterations += root["qvi"]["iterations"]
                trace["b"][step + 1, i] = root["boundary"]
                trace["boundary_slopes"][step, i] = slope
                rates[i] = core.coefficients(p["cells"][i], drive[i], trace["features"][i])
                active, queue, event, released = core.step(
                    p["cells"][i], x[start:end], x[end:stop], rates[i])
                trace["x"][step + 1, start:end] = active
                trace["x"][step + 1, end:stop] = queue
                trace["e"][step, i], trace["releases"][step, i] = event, released
            trace["rates"].append(rates)
            trace["qvi"].append(roots)
        except Exception as error:
            failure = DomainError("Dynamic QVI step failed: " + str(error))
            failure.partial_trace = {"completed_steps": step, "config": p,
                                     "x": trace["x"][:step + 1].copy(),
                                     "b": trace["b"][:step + 1].copy(),
                                     "pending_centers": trace["centers"][step].copy(),
                                     "pending_qvi": roots, "pending_rates": rates}
            raise failure from error
    trace["mass"] = np.column_stack([trace["x"][:, start:stop].sum(axis=1)
                                    for start, _, stop in layout])
    trace["state_times"] = p["cells"][0]["step"] * np.arange(steps + 1)
    trace["event_times"] = trace["state_times"][1:].copy()
    trace["counts"] = {"scalar_qvi_solves": count * steps,
                       "scalar_root_iterations": scalar_iterations,
                       "finite_cell_steps": count * steps}
    return trace


def _tape(trace):
    if not isinstance(trace, dict) or trace.get("schema") != SCHEMA:
        raise DomainError("A complete dynamic QVI forward trace is required")
    p, layout = trace["config"], trace["layout"]
    return p, layout, len(layout), layout[-1][2], len(trace["u"])


def reverse(trace, xbar_T, bbar_T, ebar, include_feedback=True):
    """Analytic VJP of the finite map; physical QVI parameters are fixed."""
    p, layout, count, dimension, steps = _tape(trace)
    if not isinstance(include_feedback, (bool, np.bool_)):
        raise DomainError("include_feedback must be boolean")
    result = {name: np.zeros_like(p[name]) for name in ("W", "Z", "H", "beta")}
    result.update({"channels": np.zeros((count, 2)), "u": np.zeros_like(trace["u"]),
                   "x_adjoint": np.zeros_like(trace["x"]),
                   "b_adjoint": np.zeros_like(trace["b"])})
    result["x_adjoint"][-1] = array(xbar_T, (dimension,), "xbar_T")
    result["b_adjoint"][-1] = array(bbar_T, (count,), "bbar_T")
    event_bar = array(ebar, (steps, count), "ebar")
    for step in range(steps - 1, -1, -1):
        ibar, local_xbar = np.empty(count), np.zeros(dimension)
        for i, (start, end, stop) in enumerate(layout):
            active = trace["x"][step, start:end]
            abar = result["x_adjoint"][step + 1, start:end]
            qbar = result["x_adjoint"][step + 1, end:stop]
            rates, cell = trace["rates"][step][i], p["cells"][i]
            dt, down, up = cell["step"], rates["down"], rates["up"]
            left = np.concatenate(([qbar[-1] + event_bar[step, i]], abar[:-1]))
            downbar = dt * active * (left - abar)
            result["channels"][i] += downbar @ rates["down_weight_jacobian"]
            ibar[i] = downbar @ rates["down_input_derivative"]
            previous = (1 - dt * (down + up)) * abar + dt * down * left
            previous[:-1] += dt * up[:-1] * abar[1:]
            local_xbar[start:end] = previous
            local_xbar[end] = cell["reset_distribution"] @ abar
            local_xbar[end + 1:stop] = qbar[:-1]
        cbar = trace["boundary_slopes"][step] * result["b_adjoint"][step + 1]
        result["x_adjoint"][step] = local_xbar
        if include_feedback:
            result["x_adjoint"][step] += p["L"].T @ (p["Z"].T @ ibar + p["H"].T @ cbar)
            result["b_adjoint"][step] = p["W"].T @ ibar
        result["u"][step] = ibar
        result["W"] += np.outer(ibar, trace["b"][step])
        result["Z"] += np.outer(ibar, trace["m"][step])
        result["H"] += np.outer(cbar, trace["m"][step])
        result["beta"] += cbar
    for name in ("Z", "H"):
        result[name][~trace["mask"]] = 0.
    if not all(np.isfinite(v).all() for v in result.values()):
        raise DomainError("Nonfinite reverse derivative")
    result["x0"], result["b0"] = result["x_adjoint"][0].copy(), result["b_adjoint"][0].copy()
    result["counts"] = {"scalar_qvi_solves": 0, "local_adjoint_steps": count * steps}
    return result


def jvp(trace, directions):
    """Independent tangent stencil, including local QVI root derivatives."""
    p, layout, count, dimension, steps = _tape(trace)
    shapes = {name: p[name].shape for name in ("W", "Z", "H", "beta")}
    shapes.update({"channels": (count, 2), "u": trace["u"].shape,
                   "x0": (dimension,), "b0": (count,)})
    if not isinstance(directions, dict) or set(directions) - set(shapes):
        raise DomainError("Unknown tangent parameter")
    d = {name: array(directions.get(name, np.zeros(shape)), shape, name)
         for name, shape in shapes.items()}
    if any(np.any(d[name][~trace["mask"]] != 0) for name in ("Z", "H")):
        raise DomainError("Tangent leaves the local feedback parameter space")
    dx, db, de = np.zeros_like(trace["x"]), np.zeros_like(trace["b"]), np.zeros_like(trace["e"])
    dx[0], db[0] = d["x0"], d["b0"]
    for step in range(steps):
        dm = p["L"] @ dx[step]
        dI = (d["u"][step] + p["W"] @ db[step] + d["W"] @ trace["b"][step]
              + p["Z"] @ dm + d["Z"] @ trace["m"][step])
        dc = p["H"] @ dm + d["H"] @ trace["m"][step] + d["beta"]
        db[step + 1] = trace["boundary_slopes"][step] * dc
        for i, (start, end, stop) in enumerate(layout):
            rates, cell = trace["rates"][step][i], p["cells"][i]
            dt, down, up = cell["step"], rates["down"], rates["up"]
            active, dp, dq = trace["x"][step, start:end], dx[step, start:end], dx[step, end:stop]
            dd = rates["down_input_derivative"] * dI[i] + rates["down_weight_jacobian"] @ d["channels"][i]
            following = (1 - dt * (down + up)) * dp - dt * dd * active
            following[:-1] += dt * (down[1:] * dp[1:] + dd[1:] * active[1:])
            following[1:] += dt * up[:-1] * dp[:-1]
            following += cell["reset_distribution"] * dq[0]
            event = dt * (down[0] * dp[0] + dd[0] * active[0])
            dx[step + 1, start:end] = following
            dx[step + 1, end:stop] = np.concatenate((dq[1:], [event]))
            de[step, i] = event
    if not np.isfinite(dx).all() or not np.isfinite(db).all() or not np.isfinite(de).all():
        raise DomainError("Nonfinite tangent")
    return {"dx": dx, "db": db, "de": de,
            "counts": {"scalar_qvi_solves": 0, "local_tangent_steps": count * steps}}
