"""Event-observed W editing for the exact frozen finite QVI dynamic network.

All other parameters and the initial x0,b0 are known. Events mean continuous
per-cell probability mass at every step, not binary individual spikes. No
teacher weights/states are used to reconstruct targets. Candidate forward
replays use the unchanged qvi_dynamic_v1 implementation.
"""

import copy
import hashlib
import importlib.util
from pathlib import Path
import time

import numpy as np


PINS = {
    "qvi_dynamic_v1/qvi_dynamic.py": "3c1a1508e3208f8674158e578ee50d86975548ea8abeea117daf9a1ab84cd463",
    "constrained_edit_v2/row_projection.py": "954b81d436a4e757939832e0d3270c1b2f96fb858883a48e8485b9331dbd83e3",
}
_MODULES = None


class EditRejected(ValueError):
    def __init__(self, code, message, diagnostics=None):
        super().__init__(message)
        self.code, self.diagnostics = code, {} if diagnostics is None else diagnostics


def modules():
    global _MODULES
    if _MODULES is None:
        root = Path(__file__).resolve().parent.parent
        loaded = []
        for relative, expected in PINS.items():
            path = root / relative
            if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
                raise EditRejected("source_changed", "Frozen dependency changed: " + relative)
            spec = importlib.util.spec_from_file_location("_dynamic_edit_" + path.stem, path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            loaded.append(module)
        _MODULES = tuple(loaded)
    return _MODULES


def maximum(values):
    return float(np.max(np.abs(values), initial=0.))


def reconstruct(known, record, *, occupancy_floor=1e-8, sigmoid_margin=1e-7,
                consistency_tolerance=1e-9):
    """Reconstruct x,b,I from dense event masses with W erased before checking."""
    model, _ = modules()
    if (not isinstance(record, dict) or set(record) - {"u", "e", "x0", "b0", "label"}
            or not {"u", "e", "x0", "b0"} <= record.keys()):
        raise EditRejected("invalid_event_record", "Only u,e,x0,b0 and an optional label are accepted")
    if (not np.isfinite([occupancy_floor, sigmoid_margin, consistency_tolerance]).all()
            or min(occupancy_floor, sigmoid_margin, consistency_tolerance) <= 0 or sigmoid_margin >= .5):
        raise EditRejected("invalid_limits", "Invalid event reconstruction limits")
    geometry = copy.deepcopy(known)
    count = len(geometry["cells"])
    geometry["W"] = np.zeros((count, count))
    p, layout, _, physical_geometry = model.checked(geometry)
    if not 1 <= count <= 16:
        raise EditRejected("resource_limit", "One to sixteen cells are supported")
    u = np.asarray(record["u"], dtype=float)
    if u.ndim != 2 or u.shape[1] != count or not 1 <= len(u) <= 256 or not np.isfinite(u).all():
        raise EditRejected("invalid_input", "Expected one to 256 finite input rows")
    steps, dimension = len(u), layout[-1][2]
    events = model.array(record["e"], (steps, count), "events", True)
    x, b = np.empty((steps + 1, dimension)), np.empty((steps + 1, count))
    x[0], b[0] = model.array(record["x0"], (dimension,), "x0", True), model.array(record["b0"], (count,), "b0")
    for start, _, stop in layout:
        if abs(x[0, start:stop].sum() - 1) > 1e-12:
            raise EditRejected("initial_mass", "Every initial cell must have unit mass")
    layer, core = model.modules()
    features = [core.features(cell) for cell in p["cells"]]
    drives, m = np.empty_like(events), np.empty((steps, len(p["L"])))
    replay_events = np.empty_like(events)
    trace = {"u": u.copy(), "e": events, "x0": x[0].copy(), "b0": b[0].copy(),
             "x": x, "b": b, "I": drives, "m": m, "decoded_events": replay_events,
             "step_diagnostics": [], "completed_steps": 0,
             "counts": {"scalar_qvi_solves": 0, "scalar_root_iterations": 0, "finite_cell_steps": 0}}
    try:
        for step in range(steps):
            m[step] = p["L"] @ x[step]
            centers = p["beta"] + p["H"] @ m[step]
            if not np.isfinite(centers).all() or np.any(np.abs(centers) > p["center_limit"]):
                raise EditRejected("center_domain", "Reconstructed center leaves the declared domain")
            for i, (start, end, stop) in enumerate(layout):
                cell, first = p["cells"][i], x[step, start]
                width = cell["maximum_speed"] - cell["minimum_speed"]
                if first <= occupancy_floor or width <= 0:
                    raise EditRejected("event_not_invertible", "Positive first-node occupancy and speed width are required")
                down0 = events[step, i] / (cell["step"] * first)
                base = cell["diffusion_coefficient"] / cell["spacing"] ** 2
                probability = (cell["spacing"] * (down0 - base) - cell["minimum_speed"]) / width
                if not np.isfinite(probability) or not sigmoid_margin < probability < 1 - sigmoid_margin:
                    raise EditRejected("event_outside_logit_domain", "Observed event does not imply an interior sigmoid rate")
                drives[step, i] = (np.log(probability) - np.log1p(-probability)
                    - cell["weight_risk"] * features[i]["risk"][0]
                    + cell["weight_call"] * features[i]["call"][0])
                trace["counts"]["scalar_qvi_solves"] += 1
                root = layer.boundary_map(p["physics"][i], centers[i])
                trace["counts"]["scalar_root_iterations"] += root["qvi"]["iterations"]
                slope = root["center_derivative"]
                if (not np.isfinite([root["boundary"], slope]).all()
                        or not physical_geometry[i]["epsilon"] - 1e-12 <= slope <= 1 + 1e-12):
                    raise EditRejected("qvi_root_admission", "QVI root fails frozen forward admission")
                b[step + 1, i] = root["boundary"]
                rates = core.coefficients(cell, drives[step, i], features[i])
                active, queue, event, _ = core.step(cell, x[step, start:end], x[step, end:stop], rates)
                trace["counts"]["finite_cell_steps"] += 1
                x[step + 1, start:end], x[step + 1, end:stop] = active, queue
                replay_events[step, i] = event
                trace["step_diagnostics"].append({"step": step, "cell": i, "first_occupancy": float(first),
                    "sigmoid_probability": float(probability), "event_roundtrip_error": abs(event - events[step, i]),
                    "boundary_regime": root["regime"]})
            trace["completed_steps"] = step + 1
        trace["rhs"] = drives - u - m @ p["Z"].T
        trace["mass"] = np.column_stack([x[:, start:stop].sum(axis=1) for start, _, stop in layout])
        if (not np.isfinite(trace["rhs"]).all() or maximum(replay_events - events) > consistency_tolerance
                or maximum(trace["mass"] - 1) > consistency_tolerance):
            raise EditRejected("reconstruction_residual", "Reconstructed event or probability mass is inconsistent")
        return trace
    except Exception as error:
        # Unwritten array tails are not exposed as fabricated observations.
        complete = trace["completed_steps"]
        trace["x"], trace["b"] = x[:complete + 1].copy(), b[:complete + 1].copy()
        trace["I"], trace["m"] = drives[:complete].copy(), m[:complete].copy()
        trace["decoded_events"] = replay_events[:complete].copy()
        failure = EditRejected(getattr(error, "code", "reconstruction_failed"), str(error), trace)
        raise failure from error


def edit(original, keep, targets, *, editable_mask=None, row_l1_budget=2.,
         occupancy_floor=1e-8, sigmoid_margin=1e-7, constraint_tolerance=1e-9,
         replay_tolerance=1e-9, objective_tolerance=1e-9,
         rank_relative_tolerance=1e-12, rank_absolute_tolerance=1e-12,
         qp_max_iterations=300):
    """Minimum Euclidean W edit; preserve all supplied retained event segments.

H,beta,Z,channels,physics,L,grid and each segment's known initial state are fixed.
Each candidate segment is replayed exactly once, never inside optimization.
The row QP has a computed floating-point dual gap, not a roundoff certificate.
"""
    started = time.perf_counter()
    model, projection = modules()
    d = {"schema": "hcsn.dynamic-qvi.event-edit.v1", "accepted": False, "rows": [],
         "reconstructions": [], "original_replays": [], "candidate_replays": [],
         "all_feasible_edits_excluded": False,
         "counts": {"reconstruction_scalar_solves": 0, "reconstruction_root_iterations": 0,
                    "reconstruction_cell_steps": 0, "original_forward_calls": 0,
                    "candidate_forward_calls": 0, "forward_scalar_solves": 0,
                    "forward_root_iterations": 0, "svd_calls": 0, "minimum_l1_lp_calls": 0,
                    "qp_calls": 0, "dual_lp_calls": 0, "optimizer_iterations": 0, "bp_steps": 0}}
    d["counts"].update({"incomplete_reconstruction_segments": 0, "incomplete_forward_calls": 0})
    d["counts_scope"] = (
        "Scalar reconstruction attempts are counted before calls; root iterations are returned completed values. "
        "Completed forward calls expose exact internal counts. A failed frozen forward exposes only partial "
        "state and pending roots, so its unavailable internal counts are not estimated; incomplete_forward_calls "
        "and wall time remain explicit. Observation generation and external collection are separate costs.")
    counts = d["counts"]
    try:
        p, layout, _, _ = model.checked(original)
        count = len(layout)
        if (not isinstance(keep, (list, tuple)) or not isinstance(targets, (list, tuple))
                or not targets or len(keep) + len(targets) > 16 or count > 16):
            raise EditRejected("invalid_segments", "At least one target and at most sixteen total segments are required")
        mask = np.ones((count, count), dtype=bool) if editable_mask is None else np.asarray(editable_mask)
        if mask.shape != (count, count) or mask.dtype != np.dtype(bool):
            raise EditRejected("invalid_mask", "W edit mask must be a boolean matrix")
        mask = mask.copy()
        budgets = np.full(count, row_l1_budget) if np.isscalar(row_l1_budget) else np.asarray(row_l1_budget, dtype=float)
        if budgets.shape != (count,) or not np.isfinite(budgets).all() or np.any(budgets < 0):
            raise EditRejected("invalid_budget", "Finite nonnegative per-row absolute-sum budgets are required")
        limits = [occupancy_floor, sigmoid_margin, constraint_tolerance, replay_tolerance,
                  objective_tolerance, rank_relative_tolerance, rank_absolute_tolerance]
        if (not np.isfinite(limits).all() or min(limits[:5]) <= 0 or sigmoid_margin >= .5
                or not 0 <= rank_relative_tolerance < 1 or rank_absolute_tolerance < 0
                or rank_relative_tolerance + rank_absolute_tolerance == 0
                or isinstance(qp_max_iterations, bool) or not isinstance(qp_max_iterations, int)
                or not 1 <= qp_max_iterations <= 4096):
            raise EditRejected("invalid_limits", "Numerical limits are invalid")
        d.update({"original": copy.deepcopy(p), "editable_mask": mask, "row_l1_budget": budgets.copy(),
                  "keep_count": len(keep), "target_count": len(targets), "limits": {
                    "occupancy_floor": occupancy_floor, "sigmoid_margin": sigmoid_margin,
                    "constraint_tolerance": constraint_tolerance, "replay_tolerance": replay_tolerance,
                    "objective_tolerance": objective_tolerance, "rank_relative_tolerance": rank_relative_tolerance,
                    "rank_absolute_tolerance": rank_absolute_tolerance, "qp_max_iterations": qp_max_iterations}})
        records = list(keep) + list(targets)
        if sum(len(record["u"]) for record in records) > 256:
            raise EditRejected("resource_limit", "At most 256 total observed steps are supported")
        total_steps = 0
        for index, record in enumerate(records):
            try:
                decoded = reconstruct(p, record, occupancy_floor=occupancy_floor,
                    sigmoid_margin=sigmoid_margin, consistency_tolerance=constraint_tolerance)
            except EditRejected as error:
                d["partial_reconstruction"] = error.diagnostics
                partial = error.diagnostics.get("counts", {})
                counts["reconstruction_scalar_solves"] += partial.get("scalar_qvi_solves", 0)
                counts["reconstruction_root_iterations"] += partial.get("scalar_root_iterations", 0)
                counts["reconstruction_cell_steps"] += partial.get("finite_cell_steps", 0)
                counts["incomplete_reconstruction_segments"] += 1
                raise
            d["reconstructions"].append(decoded)
            counts["reconstruction_scalar_solves"] += decoded["counts"]["scalar_qvi_solves"]
            counts["reconstruction_root_iterations"] += decoded["counts"]["scalar_root_iterations"]
            counts["reconstruction_cell_steps"] += decoded["counts"]["finite_cell_steps"]
            total_steps += len(decoded["u"])
            if total_steps > 256:
                raise EditRejected("resource_limit", "At most 256 total observed steps are supported")
            if index < len(keep):
                residual = decoded["b"][:-1] @ p["W"].T - decoded["rhs"]
                if not np.isfinite(residual).all() or maximum(residual) > constraint_tolerance:
                    raise EditRejected("inconsistent_retained_events", "Retained event observations do not fit original W")

        def replay(config, record, decoded, destination, counter):
            counts[counter] += 1
            try:
                trace = model.forward(config, record["u"], record["x0"], record["b0"])
            except Exception as error:
                d["partial_forward"] = getattr(error, "partial_trace", {"reason": str(error)})
                counts["incomplete_forward_calls"] += 1
                raise
            counts["forward_scalar_solves"] += trace["counts"]["scalar_qvi_solves"]
            counts["forward_root_iterations"] += trace["counts"]["scalar_root_iterations"]
            errors = {key: maximum(trace[key] - decoded[key]) for key in ("e", "x", "b")}
            destination.append({"trace": {key: trace[key] for key in ("x", "b", "e", "mass", "counts")},
                                "errors": errors})
            if max(errors.values()) > replay_tolerance:
                raise EditRejected("forward_replay_failed", "A full trajectory replay exceeds the declared tolerance")

        for index, record in enumerate(keep):
            replay(p, record, d["reconstructions"][index], d["original_replays"], "original_forward_calls")
        A = np.vstack([r["b"][:-1] for r in d["reconstructions"]])
        rhs = np.vstack([r["rhs"] for r in d["reconstructions"]])
        candidate = p["W"].copy()
        d["design"], d["rhs"] = A, rhs
        for i in range(count):
            allowed = mask[i]
            remaining = float(budgets[i] - np.sum(np.abs(candidate[i, ~allowed])))
            target = rhs[:, i] - A[:, ~allowed] @ candidate[i, ~allowed]
            if (maximum(A @ candidate[i] - rhs[:, i]) <= constraint_tolerance
                    and np.sum(np.abs(candidate[i])) <= budgets[i]):
                d["rows"].append({"cell": i, "result": {"status": "unchanged_within_declared_tolerance",
                    "candidate": candidate[i, allowed].copy(), "primal_objective": 0.,
                    "scope": "Exact original bits retained because its computed residual meets the requested tolerance"}})
                continue
            try:
                result = projection.project(candidate[i, allowed], A[:, allowed], target, remaining,
                    rank_relative_tolerance=rank_relative_tolerance, rank_absolute_tolerance=rank_absolute_tolerance,
                    constraint_tolerance=constraint_tolerance, objective_tolerance=objective_tolerance,
                    max_iterations=qp_max_iterations)
            except projection.ProjectionRejected as error:
                result = error.diagnostics
                d["rows"].append({"cell": i, "result": result})
                for key, value in result["counts"].items():
                    counts[key] += value
                raise EditRejected(error.code, str(error)) from error
            d["rows"].append({"cell": i, "result": result})
            for key, value in result["counts"].items():
                counts[key] += value
            candidate[i, allowed] = result["candidate"]
        d["candidate_weights"] = candidate.copy()
        residual = A @ candidate.T - rhs
        d["unscaled_affine_residual"] = residual
        if (not np.isfinite(residual).all() or maximum(residual) > constraint_tolerance
                or np.any(np.sum(np.abs(candidate), axis=1) > budgets)
                or not np.array_equal(candidate[~mask].view(np.uint64), p["W"][~mask].view(np.uint64))):
            raise EditRejected("candidate_constraint_failure", "Candidate violates an original equality, budget or frozen entry")
        edited = copy.deepcopy(p)
        edited["W"] = candidate
        model.checked(edited)
        d["candidate_config"] = edited
        for record, decoded in zip(records, d["reconstructions"]):
            replay(edited, record, decoded, d["candidate_replays"], "candidate_forward_calls")
        d["retained_old_new_errors"] = [
            {key: maximum(new["trace"][key] - old["trace"][key]) for key in ("x", "b", "e")}
            for old, new in zip(d["original_replays"], d["candidate_replays"])]
        if any(max(errors.values()) > replay_tolerance for errors in d["retained_old_new_errors"]):
            raise EditRejected("retained_replay_failed", "Old and edited retained trajectories differ beyond tolerance")
        d.update({"accepted": True, "candidate_only": True,
            "no_op": bool(np.array_equal(candidate.view(np.uint64), p["W"].view(np.uint64))),
            "external_observation_cost": None,
            "scope": "Known-initial-state, fixed-non-W finite population event editing; no arbitrary label, unseen-input or continuum guarantee",
            "optimality_scope": "Computed convex projection for numerical-rank equations, with original equality and full-forward checks; not an all-roundoff optimality certificate"})
    except Exception as error:
        d.update({"accepted": False, "wall_seconds": time.perf_counter() - started,
                  "rejection_code": getattr(error, "code", "input_or_numeric_failure"), "reason": str(error)})
        failure = EditRejected(d["rejection_code"], str(error), d)
        raise failure from error
    d["wall_seconds"] = time.perf_counter() - started
    return d
