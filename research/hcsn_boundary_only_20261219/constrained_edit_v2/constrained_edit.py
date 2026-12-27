"""Observed-boundary editing with an enforced convex contraction budget.

Returns an independently replayed candidate; never installs or mutates weights.
No BP is used. LP/QP iterations and all input/forward verification costs count.
"""

from pathlib import Path
import sys
import time

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import qvi_boundary_layer as qvi
import qvi_boundary_edit as previous
if __package__:
    from .row_projection import ProjectionRejected, maximum, project
else:
    from row_projection import ProjectionRejected, maximum, project


class EditRejected(ValueError):
    def __init__(self, code, message, diagnostics=None):
        super().__init__(message)
        self.code = code
        self.diagnostics = {} if diagnostics is None else diagnostics


def edit(physics, weights, bias, keep_inputs, keep_boundaries, new_input,
         target_boundary, *, editable_mask=None, row_sum_budget=.95,
         rank_relative_tolerance=1e-12, rank_absolute_tolerance=1e-12,
         constraint_tolerance=1e-9, prediction_tolerance=1e-9,
         objective_tolerance=1e-9, budget_guard=1e-11,
         solve_tolerance=1e-12, max_iterations=500, qp_max_iterations=300):
    """Project editable rows while keeping old fixed points and a target point.

Observations must already fit the original fixed-physics QVI model. Noisy data
are not silently fitted. Numerical rank truncation, residuals, solver statuses,
    and convex objective gaps are retained. Failed LP/QP execution cannot establish
    mathematical infeasibility. Arrays are copied to float64; forbidden entries
    and genuine no-ops preserve the converted float64 bits, including signed zero.
"""
    started = time.perf_counter()
    d = {"schema": "hcsn.qvi-constrained-edit.v2", "stage": "input_validation",
         "all_feasible_edits_excluded": False, "rows": [], "forward_solves": [],
         "counts": {"svd_calls": 0, "forward_solve_calls": 0, "inverse_boundary_calls": 0,
                    "minimum_l1_lp_calls": 0, "qp_calls": 0, "dual_lp_calls": 0,
                    "optimizer_iterations": 0},
         "scope": "Protected observed stationary QVI boundaries; no trajectory or semantic guarantee"}
    counts = d["counts"]
    try:
        if not isinstance(physics, (list, tuple)) or not physics:
            raise EditRejected("invalid_physics", "A nonempty list of fixed physical configurations is required")
        n, fixed = len(physics), []
        for p in physics:
            canonical, _ = qvi._physics(p)
            fixed.append({key: value for key, value in canonical.items() if key != "reward_center"})
        W = previous._array(weights, (n, n), "weights")
        beta = np.zeros(n) if bias is None else previous._array(bias, (n,), "bias")
        kept = previous._array(keep_boundaries, None, "keep_boundaries")
        if kept.ndim != 2 or kept.shape[1] != n:
            raise EditRejected("invalid_array", "keep_boundaries must have sample-by-cell shape")
        probes = previous._array(keep_inputs, kept.shape, "keep_inputs")
        new_u = previous._array(new_input, (n,), "new_input")
        target = previous._array(target_boundary, (n,), "target_boundary")
        mask = np.ones(W.shape, dtype=bool) if editable_mask is None else np.asarray(editable_mask)
        if mask.dtype != np.dtype(bool) or mask.shape != W.shape:
            raise EditRejected("invalid_mask", "editable_mask must be a boolean cell-by-cell array")
        mask = mask.copy()
        limits = {"row_sum_budget": row_sum_budget, "rank_relative_tolerance": rank_relative_tolerance,
                  "rank_absolute_tolerance": rank_absolute_tolerance,
                  "constraint_tolerance": constraint_tolerance, "prediction_tolerance": prediction_tolerance,
                  "objective_tolerance": objective_tolerance, "budget_guard": budget_guard,
                  "solve_tolerance": solve_tolerance}
        if any(isinstance(v, (bool, np.bool_)) or not np.isscalar(v) or not np.isfinite(v)
               for v in limits.values()):
            raise EditRejected("invalid_limits", "Limits must be finite real scalars")
        if (not 0 <= row_sum_budget < 1 or not 0 <= rank_relative_tolerance < 1
                or rank_absolute_tolerance < 0 or rank_absolute_tolerance + rank_relative_tolerance <= 0
                or min(constraint_tolerance, prediction_tolerance, objective_tolerance, solve_tolerance) <= 0
                or budget_guard < 0 or solve_tolerance > prediction_tolerance):
            raise EditRejected("invalid_limits", "Contraction, rank, objective or numerical limits are inconsistent")
        if any(isinstance(v, (bool, np.bool_)) or not isinstance(v, (int, np.integer)) or v < 1
               for v in (max_iterations, qp_max_iterations)):
            raise EditRejected("invalid_limits", "Solver iteration budgets must be positive integers")
        max_iterations, qp_max_iterations = int(max_iterations), int(qp_max_iterations)
        d.update({"physics": fixed, "original_weights": W.copy(), "bias": beta.copy(),
                  "keep_inputs": probes, "keep_boundaries": kept, "new_input": new_u,
                  "target_boundary": target, "editable_mask": mask,
                  "limits": {k: float(v) for k, v in limits.items()},
                  "max_iterations": max_iterations, "qp_max_iterations": qp_max_iterations})
        old_rows = np.sum(np.abs(W), axis=1)
        if not np.isfinite(old_rows).all() or np.max(old_rows) >= 1:
            raise EditRejected("original_not_contractive", "Original absolute row sums must be below one")
        d["original_row_sums"] = old_rows

        def inverse(boundary):
            values = []
            for p, value in zip(fixed, boundary):
                counts["inverse_boundary_calls"] += 1
                values.append(qvi.inverse_boundary(p, value)["center"])
            return np.asarray(values)

        def forward(matrix, inputs, label):
            counts["forward_solve_calls"] += 1
            trace = qvi.solve(fixed, inputs, matrix, beta, tolerance=solve_tolerance,
                              max_iterations=max_iterations)
            d["forward_solves"].append({"label": label, "boundary": trace["boundary"].copy(),
                                       "iterations": trace["iterations"],
                                       "fixed_point_residual": trace["fixed_point_residual"],
                                       "computed_error_estimate": trace["computed_error_estimate"],
                                       "estimate_scope": trace["estimate_scope"]})
            return trace["boundary"].copy()

        def residual_gate(values, code, message, tolerance):
            if not all(np.isfinite(v).all() for v in values):
                raise EditRejected("nonfinite_residual", "A derived residual is nonfinite")
            if max((maximum(v) for v in values), default=0.) > tolerance:
                raise EditRejected(code, message)

        d["stage"] = "original_observation_validation"
        keep_centers = np.array([inverse(row) for row in kept]).reshape(kept.shape)
        target_center = inverse(target)
        original_residual = keep_centers - probes - beta - kept @ W.T
        d["original_keep_affine_residual"] = original_residual
        residual_gate([original_residual], "inconsistent_keep_observations",
                      "Supplied retained observations do not fit the original model", constraint_tolerance)
        before_keep = np.array([forward(W, u, "before_keep_" + str(i))
                                for i, u in enumerate(probes)]).reshape(kept.shape)
        d["before_keep_predictions"] = before_keep
        residual_gate([before_keep - kept], "inconsistent_keep_predictions",
                      "Original QVI replay does not reproduce retained observations", prediction_tolerance)
        d["before_new_prediction"] = forward(W, new_u, "before_new")
        required = target_center - new_u - beta - W @ target
        if not np.isfinite(required).all():
            raise EditRejected("nonfinite_required_change", "The required drive change is not finite")
        d["required_drive_change"] = required
        d["stage"] = "convex_row_projection"
        candidate = W.copy()
        for i in range(n):
            columns = np.flatnonzero(mask[i])
            locked_cost = float(np.sum(np.abs(W[i, ~mask[i]])))
            row = {"cell": i, "editable_columns": columns, "locked_l1": locked_cost,
                   "required_drive_change": float(required[i])}
            d["rows"].append(row)
            if abs(required[i]) <= constraint_tolerance and old_rows[i] <= row_sum_budget:
                row.update({"status": "verified_zero_row_edit", "candidate": W[i, columns].copy()})
                continue
            A = np.vstack((kept[:, columns], target[columns]))
            rhs = A @ W[i, columns] + np.r_[np.zeros(len(kept)), required[i]]
            if not np.isfinite(A).all() or not np.isfinite(rhs).all():
                raise EditRejected("nonfinite_equalities", "Editable affine equations overflowed")
            try:
                projected = project(W[i, columns], A, rhs, row_sum_budget - locked_cost,
                                    rank_relative_tolerance=rank_relative_tolerance,
                                    rank_absolute_tolerance=rank_absolute_tolerance,
                                    constraint_tolerance=constraint_tolerance,
                                    objective_tolerance=objective_tolerance, budget_guard=budget_guard,
                                    max_iterations=qp_max_iterations)
            except ProjectionRejected as error:
                row.update(error.diagnostics)
                for key, value in error.diagnostics["counts"].items():
                    counts[key] += value
                raise EditRejected(error.code, str(error)) from error
            row.update(projected)
            for key, value in projected["counts"].items():
                counts[key] += value
            values = projected["candidate"]
            changed = values != W[i, columns]
            candidate[i, columns[changed]] = values[changed]

        delta = candidate - W
        row_sums = np.sum(np.abs(candidate), axis=1)
        protected = bool(np.array_equal(candidate[~mask].view(np.uint64), W[~mask].view(np.uint64)))
        preserved = kept @ delta.T
        target_residual = target_center - new_u - beta - candidate @ target
        edited_residual = keep_centers - probes - beta - kept @ candidate.T
        d.update({"candidate_weights": candidate, "delta": delta, "candidate_row_sums": row_sums,
                  "protected_entries_bitwise_unchanged": protected,
                  "preservation_edit_residual": preserved, "target_affine_residual": target_residual,
                  "edited_keep_affine_residual": edited_residual})
        if not protected:
            raise EditRejected("protected_entry_changed", "A locked entry changed")
        residual_gate([preserved, target_residual, edited_residual], "constraint_residual",
                      "Candidate violates an original affine equation", constraint_tolerance)
        if not np.isfinite(row_sums).all() or np.max(row_sums) > row_sum_budget:
            raise EditRejected("candidate_exceeds_budget", "Candidate exceeds the exact requested floating-point row budget")
        d["stage"] = "edited_forward_validation"
        after_keep = np.array([forward(candidate, u, "after_keep_" + str(i))
                               for i, u in enumerate(probes)]).reshape(kept.shape)
        after_new = forward(candidate, new_u, "after_new")
        keep_error, change, target_error = after_keep - kept, after_keep - before_keep, after_new - target
        d.update({"after_keep_predictions": after_keep, "after_new_prediction": after_new,
                  "after_keep_prediction_residual": keep_error, "keep_prediction_change": change,
                  "target_prediction_residual": target_error})
        residual_gate([keep_error, change, target_error], "forward_prediction_residual",
                      "Independent QVI replay fails the target or retention tolerance", prediction_tolerance)
        d.update({"maximum_keep_prediction_error": maximum(keep_error),
                  "maximum_keep_prediction_change": maximum(change),
                  "maximum_target_prediction_error": maximum(target_error),
                  "stage": "accepted", "accepted": True, "candidate_only": True,
                  "no_op": bool(np.array_equal(candidate.view(np.uint64), W.view(np.uint64))),
                  "bp_steps": 0, "external_observation_acquisition_cost": None,
                  "wall_time_scope": "Whole API call including inverse maps, optimization and independent original/edited QVI solves; externally acquired observations and persistence excluded",
                  "optimality_scope": "Computed convex projection diagnostics for numerical rank-reduced row constraints; unchanged-within-tolerance rows and floating-point arithmetic are explicit"})
        d["wall_seconds"] = time.perf_counter() - started
        return d
    except (EditRejected, previous.EditRejected, ValueError, TypeError, KeyError,
            OverflowError, FloatingPointError, np.linalg.LinAlgError) as error:
        d.update({"accepted": False, "wall_seconds": time.perf_counter() - started})
        code = getattr(error, "code", "numerical_or_input_domain")
        d["rejection_code"] = code
        failure = error if isinstance(error, EditRejected) else EditRejected(code, str(error))
        failure.diagnostics = d
        if failure is error:
            raise
        raise failure from error
