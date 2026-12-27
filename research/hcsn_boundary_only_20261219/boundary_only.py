"""Boundary-only communication for the existing two-cell finite HCSN map.

Each cell retains its own probability distribution and refractory queue.
Only W may mix cells. Readouts, Z/H feedback and boundary filtering are local.
The boundary is the base model's designed filter, not an optimal QVI solution.
"""

import importlib.util
from pathlib import Path

import numpy as np


COMMUNICATION_SCHEMA = "hcsn.boundary-only.v1"
_BASE = None


class DomainError(ValueError):
    """An input violates the boundary-only communication contract."""


def base_module():
    """Return the unchanged source backend for explicit research comparisons."""
    global _BASE
    if _BASE is None:
        source = (Path(__file__).resolve().parents[1] / "hcsn_audit_20261219"
                  / "causal_population_completion_v1" / "coupled_flow.py")
        spec = importlib.util.spec_from_file_location("hcsn_boundary_only_base", source)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _BASE = module
    return _BASE


def _checked_with_mask(config):
    p, layout, _ = base_module()._checked(config)
    owners = config.get("readout_owners")
    k = p["L"].shape[0]
    if isinstance(owners, np.ndarray) and owners.ndim != 1:
        raise DomainError("readout_owners must be one-dimensional")
    if not isinstance(owners, (list, tuple, np.ndarray)) or len(owners) != k:
        raise DomainError("readout_owners must assign every readout to a cell")
    if any(isinstance(owner, (bool, np.bool_))
           or not isinstance(owner, (int, np.integer)) or owner not in (0, 1)
           for owner in owners):
        raise DomainError("readout_owners entries must be integer cell indices 0 or 1")
    owners = tuple(int(owner) for owner in owners)
    mask = np.zeros((2, k), dtype=bool)
    for row, owner in enumerate(owners):
        start, _, _, stop = (int(v) for v in layout[owner])
        if np.any(p["L"][row, :start] != 0) or np.any(p["L"][row, stop:] != 0):
            raise DomainError("L readout accesses another cell's probability state")
        mask[owner, row] = True
    for name in ("Z", "H"):
        if np.any(p[name][~mask] != 0):
            raise DomainError(name + " contains forbidden cross-cell readout feedback")
    if p["B"][0, 1] != 0 or p["B"][1, 0] != 0:
        raise DomainError("B must be diagonal; W is the only cross-cell channel")
    p["readout_owners"] = owners
    return p, mask


def checked(config):
    """Return an independent validated configuration, retaining readout owners."""
    return _checked_with_mask(config)[0]


def parameter_mask(config):
    """Return allowed entries for both Z and H; all W entries remain allowed."""
    return _checked_with_mask(config)[1]


def describe(config):
    """Return validated config, state layout, dimension and trainable mask."""
    p, mask = _checked_with_mask(config)
    layout, dimension = base_module()._layout(p["cells"])
    return {"config": p, "layout": layout, "dimension": dimension,
            "local_feedback_mask": mask}


def forward(config, u, x0, b0, cell_order=None):
    """Execute the unchanged finite probability flow with local feedback."""
    p, _ = _checked_with_mask(config)
    trace = base_module().forward(p, u, x0, b0, cell_order=cell_order)
    trace["config"]["readout_owners"] = p["readout_owners"]
    trace["communication"] = {
        "schema": COMMUNICATION_SCHEMA,
        "readout_owners": list(p["readout_owners"]),
        "cross_cell_channel": "W_times_boundary",
    }
    return trace


def _trace_mask(trace):
    metadata = trace.get("communication", {}) if isinstance(trace, dict) else {}
    if metadata.get("schema") != COMMUNICATION_SCHEMA:
        raise DomainError("A boundary-only forward trace is required")
    config = dict(trace["config"])
    config["readout_owners"] = metadata.get("readout_owners")
    return _checked_with_mask(config)[1]


def reverse(trace, xbar_T, bbar_T, ebar, include_feedback=True):
    """VJP on the allowed parameter subspace, with complete state feedback.

    Ambient derivatives at forbidden zero entries can be nonzero. Returning
    those entries would let an optimizer create a new communication bypass,
    so Z/H gradients are projected onto the declared local parameter space.
    """
    mask = _trace_mask(trace)
    result = base_module().reverse(trace, xbar_T, bbar_T, ebar,
                             include_feedback=include_feedback)
    for name in ("Z", "H"):
        result[name] = np.where(mask, result[name], 0.0)
    result["communication_schema"] = COMMUNICATION_SCHEMA
    return result


def jvp(trace, directions):
    """Tangent of the same restricted map; forbidden Z/H directions fail."""
    mask = _trace_mask(trace)
    p, _, dimension, steps = base_module()._tape(trace)
    tangent = base_module()._directions(directions, p, dimension, steps)
    for name in ("Z", "H"):
        if np.any(tangent[name][~mask] != 0):
            raise DomainError(name + " tangent leaves the boundary-only parameter space")
    return base_module().jvp(trace, tangent)
