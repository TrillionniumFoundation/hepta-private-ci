"""Causal two-cell probability flow with a designed boundary filter.

This is a finite margin-coordinate model, not an optimal moving QVI boundary.
All right-hand sides at step n use x[n], b[n]. L, B and alpha are fixed.
The filter is explicitly restricted to a moderate preactivation domain.
No training, solver, persistence or automatic retry is implemented here.
"""
import hashlib
import importlib.util
from pathlib import Path
import numpy as np

EXPECTED_CORE_SHA256 = "78d46ef1cf7c2b3aae2e54ff9626fe8b04044c23db1ad6a304a85cf64c84bb9d"
TRACE_SCHEMA = "hcsn.causal-population.trace.v1"
_CELL_CORE = None


class DomainError(ValueError):
    pass


def _core():
    global _CELL_CORE
    if _CELL_CORE is None:
        path = Path(__file__).resolve().with_name("population_flow.py")
        if hashlib.sha256(path.read_bytes()).hexdigest() != EXPECTED_CORE_SHA256:
            raise DomainError("Frozen cell-core SHA256 differs")
        spec = importlib.util.spec_from_file_location("hcsn_causal_cell_core", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _CELL_CORE = module
    return _CELL_CORE


def _finite(*values):
    if not all(np.isfinite(value).all() for value in values):
        raise DomainError("Nonfinite derived quantity")


def _array(value, shape, name, nonnegative=False):
    try:
        result = np.asarray(value, dtype=np.float64)
    except (ValueError, TypeError, OverflowError) as error:
        raise DomainError(name + " must be a float array") from error
    if result.shape != tuple(shape) or not np.isfinite(result).all():
        raise DomainError(name + " has invalid shape or nonfinite values")
    if nonnegative and np.any(result < 0):
        raise DomainError(name + " must be nonnegative")
    return result.copy()


def _layout(cells):
    rows = []
    offset = 0
    for cell in cells:
        end_active = offset + cell["nodes"]
        end_queue = end_active + cell["queue_length"]
        rows.append([offset, end_active, end_active, end_queue])
        offset = end_queue
    return np.asarray(rows, dtype=np.int64), offset


def _segments(layout, cell_index):
    a0, a1, q0, q1 = (int(v) for v in layout[cell_index])
    return slice(a0, a1), slice(q0, q1)


def _checked(config):
    if not isinstance(config, dict) or not isinstance(config.get("cells"), (list, tuple)):
        raise DomainError("config.cells must contain two cell configurations")
    if len(config["cells"]) != 2:
        raise DomainError("Exactly two cells are required")
    core = _core()
    cells = []
    for index, cell in enumerate(config["cells"]):
        try:
            cells.append(core.checked(dict(cell)))
        except (ValueError, TypeError, KeyError, OverflowError) as error:
            raise DomainError("Invalid cell configuration " + str(index) + ": " + str(error)) from error
    if cells[0]["step"] != cells[1]["step"]:
        raise DomainError("The two cells must use the same binary64 time step")
    layout, dimension = _layout(cells)
    try:
        L = np.asarray(config["L"], dtype=np.float64)
    except (ValueError, TypeError, KeyError, OverflowError) as error:
        raise DomainError("L must be a finite matrix") from error
    if L.ndim != 2 or L.shape[0] < 1 or L.shape[1] != dimension or not np.isfinite(L).all():
        raise DomainError("L has an invalid shape or values")
    k = L.shape[0]
    result = {"cells": cells, "L": L.copy()}
    for name, shape in (("W", (2, 2)), ("Z", (2, k)), ("H", (2, k)),
                        ("beta", (2,)), ("B", (2, 2))):
        if name not in config:
            raise DomainError("Missing feedback parameter " + name)
        result[name] = _array(config[name], shape, name)
    try:
        alpha = float(config["alpha"])
        eta_limit = float(config.get("filter_eta_limit", 1.0))
    except (ValueError, TypeError, KeyError, OverflowError) as error:
        raise DomainError("Invalid filter scale or domain") from error
    if not np.isfinite(alpha) or not 0 <= alpha <= 1:
        raise DomainError("alpha must be finite and in [0, 1]")
    if not np.isfinite(eta_limit) or not 0 < eta_limit <= 1:
        raise DomainError("filter_eta_limit must be finite and in (0, 1]")
    result["alpha"] = alpha
    result["filter_eta_limit"] = eta_limit
    return result, layout, dimension


def _order(cell_order):
    if cell_order is None:
        return (0, 1)
    if isinstance(cell_order, np.ndarray) and cell_order.ndim != 1:
        raise DomainError("cell_order must be one-dimensional")
    if not isinstance(cell_order, (list, tuple, np.ndarray)) or len(cell_order) != 2:
        raise DomainError("cell_order must be a permutation of (0, 1)")
    if any(isinstance(v, (bool, np.bool_)) or not isinstance(v, (int, np.integer))
           for v in cell_order):
        raise DomainError("cell_order entries must be integers")
    result = tuple(int(v) for v in cell_order)
    if sorted(result) != [0, 1]:
        raise DomainError("cell_order must be a permutation of (0, 1)")
    return result


def _filter(eta, limit):
    _finite(eta)
    if np.any(np.abs(eta) > limit):
        raise DomainError("Filter preactivation exceeds the declared moderate domain")
    value = np.tanh(eta)
    exponential = np.exp(-2 * np.abs(eta))
    slope = 4 * exponential / (1 + exponential) ** 2
    _finite(value, slope)
    return value, slope


def _forward_failure(trace, completed, pending, error):
    partial = {
        "schema": TRACE_SCHEMA + ".partial",
        "config": trace["config"],
        "layout": trace["layout"],
        "u": trace["u"],
        "cell_order": trace["cell_order"],
        "completed_steps": completed,
        "x": trace["x"][:completed + 1].copy(),
        "b": trace["b"][:completed + 1].copy(),
        "one_step_trace": trace["one_step_trace"][:completed],
        "pending": pending,
    }
    for key in ("m", "I", "eta", "t", "filter_slope", "e", "releases"):
        partial[key] = trace[key][:completed].copy()
    failure = DomainError("Coupled forward failed: " + str(error))
    failure.partial_trace = partial
    return failure


def _tape(trace):
    if not isinstance(trace, dict) or trace.get("schema") != TRACE_SCHEMA:
        raise DomainError("A complete causal-population trace is required")
    if trace.get("core_sha256") != EXPECTED_CORE_SHA256:
        raise DomainError("Trace belongs to a different frozen core")
    config = trace["config"]
    layout, dimension = _layout(config["cells"])
    n = int(trace["u"].shape[0])
    if n < 1 or trace["x"].shape != (n + 1, dimension) or trace["b"].shape != (n + 1, 2):
        raise DomainError("Trace state shapes differ")
    if len(trace["one_step_trace"]) != n or any(len(row) != 2 for row in trace["one_step_trace"]):
        raise DomainError("Trace is missing local cell steps")
    return config, layout, dimension, n


def forward(config, u, x0, b0, cell_order=None):
    """Synchronous trajectory. Runtime failures carry partial_trace for saving."""
    p, layout, dimension = _checked(config)
    order = _order(cell_order)
    try:
        inputs = np.asarray(u, dtype=np.float64)
    except (ValueError, TypeError, OverflowError) as error:
        raise DomainError("u must be a finite (T, 2) array") from error
    if inputs.ndim != 2 or inputs.shape[1] != 2 or inputs.shape[0] < 1 or not np.isfinite(inputs).all():
        raise DomainError("u must be a nonempty finite (T, 2) array")
    inputs = inputs.copy()
    n, k = inputs.shape[0], p["L"].shape[0]
    trace = {
        "schema": TRACE_SCHEMA, "core_sha256": EXPECTED_CORE_SHA256,
        "config": p, "layout": layout,
        "cell_order": np.asarray(order, dtype=np.int64), "u": inputs,
        "x": np.zeros((n + 1, dimension)), "b": np.zeros((n + 1, 2)),
        "m": np.zeros((n, k)), "I": np.zeros((n, 2)),
        "eta": np.zeros((n, 2)), "t": np.zeros((n, 2)),
        "filter_slope": np.zeros((n, 2)), "e": np.zeros((n, 2)),
        "releases": np.zeros((n, 2)), "one_step_trace": [],
    }
    trace["x"][0] = _array(x0, (dimension,), "x0", True)
    trace["b"][0] = _array(b0, (2,), "b0")
    core = _core()
    for index in range(n):
        pending = {"step": index, "one_step_trace": [None, None]}
        try:
            old_x, old_b = trace["x"][index], trace["b"][index]
            trace["m"][index] = p["L"] @ old_x
            trace["I"][index] = inputs[index] + p["W"] @ old_b + p["Z"] @ trace["m"][index]
            trace["eta"][index] = p["beta"] + p["H"] @ trace["m"][index]
            for key in ("m", "I", "eta"):
                pending[key] = trace[key][index].copy()
            _finite(trace["m"][index], trace["I"][index], trace["eta"][index])
            trace["t"][index], trace["filter_slope"][index] = _filter(
                trace["eta"][index], p["filter_eta_limit"])
            pending["t"] = trace["t"][index].copy()
            pending["filter_slope"] = trace["filter_slope"][index].copy()
            next_x = np.empty(dimension)
            for cell_index in order:
                pending["current_cell"] = cell_index
                ps, qs = _segments(layout, cell_index)
                local = core.forward(p["cells"][cell_index],
                                     np.array([trace["I"][index, cell_index]]),
                                     old_x[ps], old_x[qs])
                pending["one_step_trace"][cell_index] = local
                next_x[ps], next_x[qs] = local["active"][1], local["queue"][1]
                trace["e"][index, cell_index] = local["events"][0]
                trace["releases"][index, cell_index] = local["releases"][0]
            next_b = (1 - p["alpha"]) * old_b + p["alpha"] * (p["B"] @ trace["t"][index])
            pending["next_boundary"] = next_b.copy()
            _finite(next_x, next_b, trace["e"][index], trace["releases"][index])
            if np.any(next_x < 0):
                raise DomainError("Negative coupled probability state")
            trace["x"][index + 1], trace["b"][index + 1] = next_x, next_b
            trace["one_step_trace"].append(pending["one_step_trace"])
        except Exception as error:
            raise _forward_failure(trace, index, pending, error) from error
    try:
        mass = np.empty((n + 1, 2))
        absolute_grids = []
        for cell_index in range(2):
            ps, qs = _segments(layout, cell_index)
            mass[:, cell_index] = trace["x"][:, ps].sum(axis=1) + trace["x"][:, qs].sum(axis=1)
            grid = trace["one_step_trace"][0][cell_index]["features"]["grid"]
            absolute_grids.append(trace["b"][:, cell_index, None] + grid[None, :])
        _finite(mass, *absolute_grids)
        trace["mass"] = mass
        trace["mass_change"] = mass - mass[0]
        trace["absolute_grids"] = absolute_grids
        trace["boundary_increments"] = np.diff(trace["b"], axis=0)
        trace["state_times"] = p["cells"][0]["step"] * np.arange(n + 1)
        trace["event_times"] = trace["state_times"][1:].copy()
        trace["counts"] = {"direct_core_checked_calls": 2,
                           "direct_core_forward_calls": 2 * n,
                           "direct_core_reverse_calls": 0}
        _finite(trace["mass_change"], trace["boundary_increments"], trace["state_times"])
    except Exception as error:
        raise _forward_failure(trace, n, {"stage": "finalize"}, error) from error
    return trace


def reverse(trace, xbar_T, bbar_T, ebar, include_feedback=True):
    """VJP for terminal state and event seeds.

    The negative control omits only probability/boundary state feedback.
    Local rate derivatives and direct parameter outer products are retained.
    """
    p, layout, dimension, n = _tape(trace)
    if not isinstance(include_feedback, (bool, np.bool_)):
        raise DomainError("include_feedback must be boolean")
    k = p["L"].shape[0]
    terminal_x = _array(xbar_T, (dimension,), "xbar_T")
    terminal_b = _array(bbar_T, (2,), "bbar_T")
    event_bar = _array(ebar, (n, 2), "ebar")
    result = {
        "channels": np.zeros((2, 2)), "W": np.zeros((2, 2)),
        "Z": np.zeros((2, k)), "H": np.zeros((2, k)), "beta": np.zeros(2),
        "u": np.zeros((n, 2)),
        "x_adjoint": np.zeros((n + 1, dimension)),
        "b_adjoint": np.zeros((n + 1, 2)),
        "I_adjoint": np.zeros((n, 2)), "eta_adjoint": np.zeros((n, 2)),
        "m_adjoint": np.zeros((n, k)), "local_x_adjoint": np.zeros((n, dimension)),
        "channel_contributions": np.zeros((n, 2, 2)),
        "one_step_reverse": [[None, None] for _ in range(n)],
        "event_bar": event_bar, "include_feedback": bool(include_feedback),
    }
    result["x_adjoint"][-1], result["b_adjoint"][-1] = terminal_x, terminal_b
    core = _core()
    calls = 0
    for index in range(n - 1, -1, -1):
        current_cell = None
        try:
            next_x_bar = result["x_adjoint"][index + 1]
            next_b_bar = result["b_adjoint"][index + 1]
            for cell_index in range(2):
                current_cell = cell_index
                ps, qs = _segments(layout, cell_index)
                calls += 1
                local = core.reverse(trace["one_step_trace"][index][cell_index],
                                     next_x_bar[ps], next_x_bar[qs],
                                     np.array([event_bar[index, cell_index]]))
                result["one_step_reverse"][index][cell_index] = local
                result["local_x_adjoint"][index, ps] = local["initial_active_gradient"]
                result["local_x_adjoint"][index, qs] = local["initial_queue_gradient"]
                result["I_adjoint"][index, cell_index] = local["input_gradient"][0]
                result["channel_contributions"][index, cell_index] = local["weight_gradient"]
                result["channels"][cell_index] += local["weight_gradient"]
            ibar = result["I_adjoint"][index]
            etabar = trace["filter_slope"][index] * (p["alpha"] * (p["B"].T @ next_b_bar))
            mbar = p["Z"].T @ ibar + p["H"].T @ etabar
            result["eta_adjoint"][index] = etabar
            result["m_adjoint"][index] = mbar
            result["x_adjoint"][index] = result["local_x_adjoint"][index]
            result["b_adjoint"][index] = (1 - p["alpha"]) * next_b_bar
            if include_feedback:
                result["x_adjoint"][index] += p["L"].T @ mbar
                result["b_adjoint"][index] += p["W"].T @ ibar
            result["W"] += np.outer(ibar, trace["b"][index])
            result["Z"] += np.outer(ibar, trace["m"][index])
            result["H"] += np.outer(etabar, trace["m"][index])
            result["beta"] += etabar
            result["u"][index] = ibar
            _finite(result["x_adjoint"][index], result["b_adjoint"][index],
                    ibar, etabar, mbar, result["channels"], result["W"],
                    result["Z"], result["H"], result["beta"])
        except Exception as error:
            failure = DomainError("Coupled reverse failed: " + str(error))
            failure.partial_trace = {
                "stage": "reverse", "pending_step": index, "pending_cell": current_cell,
                "completed_reverse_steps": n - 1 - index,
                "direct_core_reverse_calls": calls, "partial_result": result,
            }
            raise failure from error
    result["x0"] = result["x_adjoint"][0].copy()
    result["b0"] = result["b_adjoint"][0].copy()
    result["counts"] = {"direct_core_forward_calls": 0, "direct_core_reverse_calls": calls}
    return result


def _directions(directions, config, dimension, n):
    if directions is None:
        directions = {}
    if not isinstance(directions, dict):
        raise DomainError("directions must be a dictionary")
    k = config["L"].shape[0]
    shapes = {
        "channels": (2, 2), "W": (2, 2), "Z": (2, k), "H": (2, k),
        "beta": (2,), "u": (n, 2), "x0": (dimension,), "b0": (2,),
    }
    unknown = set(directions) - set(shapes)
    if unknown:
        raise DomainError("Unsupported tangent keys: " + ", ".join(sorted(str(v) for v in unknown)))
    return {name: _array(directions.get(name, np.zeros(shape)), shape, "direction." + name)
            for name, shape in shapes.items()}


def jvp(trace, directions):
    """Independent tangent stencil of the saved trajectory; no reverse call.

    Saved scaled core derivatives are used directly. In particular the Call
    tangent is not rebuilt as an underflowed input slope times a large feature.
    """
    p, layout, dimension, n = _tape(trace)
    tangent = _directions(directions, p, dimension, n)
    k = p["L"].shape[0]
    result = {
        "dx": np.zeros((n + 1, dimension)), "db": np.zeros((n + 1, 2)),
        "de": np.zeros((n, 2)), "dm": np.zeros((n, k)), "dI": np.zeros((n, 2)),
        "deta": np.zeros((n, 2)), "dtanh": np.zeros((n, 2)),
        "down_rate_tangents": [[None, None] for _ in range(n)],
        "direction_values": tangent,
    }
    result["dx"][0], result["db"][0] = tangent["x0"], tangent["b0"]
    for index in range(n):
        current_cell = None
        try:
            result["dm"][index] = p["L"] @ result["dx"][index]
            result["dI"][index] = (
                tangent["u"][index] + p["W"] @ result["db"][index]
                + p["Z"] @ result["dm"][index]
                + tangent["W"] @ trace["b"][index]
                + tangent["Z"] @ trace["m"][index])
            result["deta"][index] = (
                p["H"] @ result["dm"][index]
                + tangent["H"] @ trace["m"][index] + tangent["beta"])
            result["dtanh"][index] = trace["filter_slope"][index] * result["deta"][index]
            result["db"][index + 1] = (
                (1 - p["alpha"]) * result["db"][index]
                + p["alpha"] * (p["B"] @ result["dtanh"][index]))
            for cell_index in range(2):
                current_cell = cell_index
                ps, qs = _segments(layout, cell_index)
                local = trace["one_step_trace"][index][cell_index]
                old_p = local["active"][0]
                dp, dq = result["dx"][index, ps], result["dx"][index, qs]
                down, up = local["down"][0], local["up"][0]
                dt = local["config"]["step"]
                ddown = (
                    local["down_input_derivative"][0] * result["dI"][index, cell_index]
                    + local["down_weight_jacobian"][0] @ tangent["channels"][cell_index])
                result["down_rate_tangents"][index][cell_index] = ddown.copy()
                next_dp = (1 - dt * (down + up)) * dp
                next_dp[:-1] += dt * down[1:] * dp[1:]
                next_dp[1:] += dt * up[:-1] * dp[:-1]
                next_dp += local["config"]["reset_distribution"] * dq[0]
                next_dp -= dt * ddown * old_p
                next_dp[:-1] += dt * ddown[1:] * old_p[1:]
                event_tangent = float(dt * (down[0] * dp[0] + ddown[0] * old_p[0]))
                next_dq = np.concatenate((dq[1:], [event_tangent]))
                result["dx"][index + 1, ps] = next_dp
                result["dx"][index + 1, qs] = next_dq
                result["de"][index, cell_index] = event_tangent
                _finite(ddown, next_dp, next_dq, event_tangent)
            _finite(result["dm"][index], result["dI"][index],
                    result["deta"][index], result["dtanh"][index],
                    result["dx"][index + 1], result["db"][index + 1])
        except Exception as error:
            failure = DomainError("Coupled jvp failed: " + str(error))
            failure.partial_trace = {
                "stage": "jvp", "pending_step": index, "pending_cell": current_cell,
                "completed_steps": index, "partial_result": result,
            }
            raise failure from error
    mass_tangent = np.empty((n + 1, 2))
    for cell_index in range(2):
        ps, qs = _segments(layout, cell_index)
        mass_tangent[:, cell_index] = result["dx"][:, ps].sum(axis=1) + result["dx"][:, qs].sum(axis=1)
    _finite(mass_tangent)
    result["mass_tangent"] = mass_tangent
    result["counts"] = {"direct_core_forward_calls": 0, "direct_core_reverse_calls": 0,
                       "analytic_tangent_steps": n, "local_tangent_stencil_steps": 2 * n}
    return result
