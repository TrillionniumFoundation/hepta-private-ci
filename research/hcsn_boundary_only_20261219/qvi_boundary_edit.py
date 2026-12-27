"""Protected connection edits for an observed stationary QVI boundary target.

The physical parameters and bias remain fixed. This function returns a
candidate; it does not change caller arrays or install a model. A rejected
minimum-L2 candidate does not exclude other edits within a row-sum budget.
"""

import time

import numpy as np

import qvi_boundary_layer as qvi


class EditRejected(ValueError):
    """The requested candidate failed a declared input or numerical gate."""

    def __init__(self, code, message, diagnostics=None):
        super().__init__(message)
        self.code = code
        self.diagnostics = {} if diagnostics is None else diagnostics


def _array(value, shape, label):
    raw = np.asarray(value)
    if raw.dtype.kind not in "fiu":
        raise EditRejected("invalid_array", label + " must contain real numeric values")
    result = np.array(raw, dtype=np.float64, copy=True)
    if (shape is not None and result.shape != shape) or not np.isfinite(result).all():
        raise EditRejected("invalid_array", label + " has an invalid shape or nonfinite values")
    return result


def _maximum(value):
    return float(np.max(np.abs(value), initial=0.))


def _norm(value):
    maximum = _maximum(value)
    return 0. if maximum == 0. else float(maximum * np.linalg.norm(value / maximum))


def edit(physics, weights, bias, keep_inputs, keep_boundaries, new_input,
         target_boundary, *, editable_mask=None, row_sum_budget=.95,
         rank_relative_tolerance=1e-12, rank_absolute_tolerance=1e-12,
         projection_relative_tolerance=1e-10, projection_absolute_tolerance=1e-12,
         constraint_tolerance=1e-9, prediction_tolerance=1e-9,
         solve_tolerance=1e-12, max_iterations=500):
    """Return a qualified minimum-L2 row edit in numerical preservation nullspaces.

    Each preservation row is an observed boundary at the corresponding input.
    Inputs are copied to float64; mask entries must be genuine booleans. No
    arithmetic is applied to forbidden candidate entries, including signed zero.
    Rank and near-null thresholds are explicit. Changes whose required drive
    residual is already within constraint_tolerance use a zero row edit.

    All accepted results pass the original and edited affine constraints and
    independent qvi.solve predictions. The measured wall time includes those
    validations. Acquiring the supplied observations and caller persistence are
    outside this API; their cost is unknown, not zero. This is not label learning.
    """
    started = time.perf_counter()
    diagnostics = {
        "schema": "hcsn.qvi-boundary-edit.v1", "stage": "input_validation",
        "counts": {"svd_calls": 0, "forward_solve_calls": 0, "inverse_boundary_calls": 0},
        "rows": [], "forward_solves": [], "all_feasible_edits_excluded": False,
        "scope": "Observed-boundary editing of a stationary coupled QVI layer only",
    }
    counts = diagnostics["counts"]
    try:
        if not isinstance(physics, (list, tuple)) or not physics:
            raise EditRejected("invalid_physics", "A nonempty list of fixed physical configurations is required")
        n = len(physics)
        fixed_physics = []
        for item in physics:
            canonical, _ = qvi._physics(item)
            fixed_physics.append({k: v for k, v in canonical.items() if k != "reward_center"})
        W = _array(weights, (n, n), "weights")
        beta = np.zeros(n) if bias is None else _array(bias, (n,), "bias")
        kept = _array(keep_boundaries, None, "keep_boundaries")
        if kept.ndim != 2 or kept.shape[1] != n:
            raise EditRejected("invalid_array", "keep_boundaries must have shape (samples, cells)")
        probes = _array(keep_inputs, kept.shape, "keep_inputs")
        new_u = _array(new_input, (n,), "new_input")
        target = _array(target_boundary, (n,), "target_boundary")
        if editable_mask is None:
            mask = np.ones((n, n), dtype=bool)
        else:
            mask = np.asarray(editable_mask)
            if mask.dtype != np.dtype(bool) or mask.shape != (n, n):
                raise EditRejected("invalid_mask", "editable_mask must be a boolean cells-by-cells array")
            mask = mask.copy()
        limits = {
            "row_sum_budget": row_sum_budget, "rank_relative_tolerance": rank_relative_tolerance,
            "rank_absolute_tolerance": rank_absolute_tolerance,
            "projection_relative_tolerance": projection_relative_tolerance,
            "projection_absolute_tolerance": projection_absolute_tolerance,
            "constraint_tolerance": constraint_tolerance, "prediction_tolerance": prediction_tolerance,
            "solve_tolerance": solve_tolerance,
        }
        if any(isinstance(value, (bool, np.bool_)) or not np.isscalar(value)
               or not np.isfinite(value) for value in limits.values()):
            raise EditRejected("invalid_limits", "Numerical limits must be finite real scalars")
        if not 0 <= row_sum_budget < 1:
            raise EditRejected("invalid_limits", "The row-sum budget must lie in [0, 1)")
        if (not 0 <= rank_relative_tolerance < 1 or rank_absolute_tolerance < 0
                or rank_relative_tolerance + rank_absolute_tolerance <= 0
                or not 0 <= projection_relative_tolerance < 1 or projection_absolute_tolerance < 0
                or projection_relative_tolerance + projection_absolute_tolerance <= 0
                or min(constraint_tolerance, prediction_tolerance, solve_tolerance) <= 0
                or solve_tolerance > prediction_tolerance):
            raise EditRejected("invalid_limits", "Rank, projection, residual or solve limits are inconsistent")
        if isinstance(max_iterations, (bool, np.bool_)) or not isinstance(max_iterations, (int, np.integer)) or max_iterations < 1:
            raise EditRejected("invalid_limits", "max_iterations must be a positive integer")
        max_iterations = int(max_iterations)
        diagnostics.update({"physics": fixed_physics, "original_weights": W.copy(), "bias": beta.copy(),
                            "keep_inputs": probes.copy(), "keep_boundaries": kept.copy(),
                            "new_input": new_u.copy(), "target_boundary": target.copy(),
                            "editable_mask": mask.copy(), "limits": {k: float(v) for k, v in limits.items()},
                            "max_iterations": max_iterations})
        original_row_sums = np.sum(np.abs(W), axis=1)
        diagnostics["original_row_sums"] = original_row_sums
        if not np.isfinite(original_row_sums).all() or np.max(original_row_sums) >= 1:
            raise EditRejected("original_not_contractive", "Original weights must satisfy the QVI solver's row-sum contraction")

        def inverse(boundary):
            centers = []
            for p, value in zip(fixed_physics, boundary):
                counts["inverse_boundary_calls"] += 1
                centers.append(qvi.inverse_boundary(p, value)["center"])
            return np.asarray(centers)

        def forward(matrix, inputs, label):
            counts["forward_solve_calls"] += 1
            trace = qvi.solve(fixed_physics, inputs, matrix, beta,
                              tolerance=solve_tolerance, max_iterations=max_iterations)
            diagnostics["forward_solves"].append({
                "label": label, "boundary": trace["boundary"].copy(),
                "iterations": trace["iterations"], "fixed_point_residual": trace["fixed_point_residual"],
                "computed_error_estimate": trace["computed_error_estimate"],
                "estimate_scope": trace["estimate_scope"],
            })
            return trace["boundary"].copy()

        diagnostics["stage"] = "original_observation_validation"
        keep_centers = np.array([inverse(row) for row in kept]).reshape(kept.shape)
        target_center = inverse(target)
        original_keep_residual = keep_centers - probes - beta - kept @ W.T
        diagnostics["original_keep_affine_residual"] = original_keep_residual
        if not np.isfinite(original_keep_residual).all():
            raise EditRejected("nonfinite_residual", "Original preservation constraints contain nonfinite arithmetic")
        if _maximum(original_keep_residual) > constraint_tolerance:
            raise EditRejected("inconsistent_keep_observations", "Preserved boundaries do not satisfy the original affine fixed-point equations")
        before_keep = np.array([forward(W, u, "before_keep_" + str(i))
                                for i, u in enumerate(probes)]).reshape(kept.shape)
        diagnostics["before_keep_predictions"] = before_keep
        before_keep_error = before_keep - kept
        diagnostics["before_keep_prediction_residual"] = before_keep_error
        if not np.isfinite(before_keep_error).all():
            raise EditRejected("nonfinite_residual", "Original forward preservation residual is nonfinite")
        if _maximum(before_keep_error) > prediction_tolerance:
            raise EditRejected("inconsistent_keep_predictions", "Original forward predictions do not match the supplied preserved boundaries")
        before_new = forward(W, new_u, "before_new")
        diagnostics["before_new_prediction"] = before_new
        required = target_center - new_u - beta - W @ target
        if not np.isfinite(required).all():
            raise EditRejected("nonfinite_required_change", "The required drive change is not representable")
        diagnostics["required_drive_change"] = required
        diagnostics["stage"] = "nullspace_edit"
        proposed_delta = np.zeros_like(W)
        decompositions = {}
        for i in range(n):
            columns = np.flatnonzero(mask[i])
            row = {"cell": i, "editable_columns": columns.copy(), "required_drive_change": float(required[i])}
            diagnostics["rows"].append(row)
            if abs(required[i]) <= constraint_tolerance:
                row.update({"status": "already_satisfied_within_constraint_tolerance", "delta": np.zeros(n)})
                continue
            if not len(columns):
                raise EditRejected("no_editable_coordinates", "A nonzero required change has no editable coordinates")
            key = tuple(int(j) for j in columns)
            row["reused_decomposition"] = key in decompositions
            if key not in decompositions:
                A = kept[:, columns]
                if len(kept):
                    counts["svd_calls"] += 1
                    _, singular, right = np.linalg.svd(A, full_matrices=True)
                    cutoff = max(rank_absolute_tolerance, rank_relative_tolerance * float(singular[0]))
                    rank = int(np.count_nonzero(singular > cutoff))
                    null_basis = right[rank:].T
                else:
                    singular, cutoff, rank, null_basis = np.array([]), rank_absolute_tolerance, 0, np.eye(len(columns))
                decompositions[key] = singular, cutoff, rank, null_basis
            singular, cutoff, rank, null_basis = decompositions[key]
            restricted = target[columns]
            projection = null_basis @ (null_basis.T @ restricted)
            size = _norm(projection)
            projection_cutoff = max(projection_absolute_tolerance, projection_relative_tolerance * _norm(restricted))
            row.update({"singular_values": singular.copy(), "rank_cutoff": float(cutoff),
                        "numerical_rank": rank, "nullity": len(columns) - rank,
                        "projection": projection.copy(), "projection_norm": size,
                        "projection_cutoff": float(projection_cutoff)})
            if not np.isfinite([size, projection_cutoff]).all() or size <= projection_cutoff:
                raise EditRejected("projection_too_small", "Target projection is too small in the declared numerical preservation nullspace")
            # Equivalent to d*p/(p*p), avoiding squared-norm underflow.
            update = (required[i] / size) * (projection / size)
            if not np.isfinite(update).all():
                raise EditRejected("nonfinite_edit", "The proposed row update is not representable")
            proposed_delta[i, columns] = update
            row.update({"status": "minimum_l2_row_candidate", "delta": proposed_delta[i].copy()})

        candidate = W.copy()
        changed = mask & (proposed_delta != 0)
        candidate[changed] = W[changed] + proposed_delta[changed]
        if not np.isfinite(candidate).all():
            raise EditRejected("nonfinite_candidate", "The candidate weights are not representable")
        delta = candidate - W
        protected = bool(np.array_equal(candidate[~mask].view(np.uint64), W[~mask].view(np.uint64)))
        preserve_residual = kept @ delta.T
        target_residual = target_center - new_u - beta - candidate @ target
        edited_keep_residual = keep_centers - probes - beta - kept @ candidate.T
        row_sums = np.sum(np.abs(candidate), axis=1)
        diagnostics.update({"candidate_weights": candidate, "proposed_delta": proposed_delta, "delta": delta,
                            "protected_entries_bitwise_unchanged": protected,
                            "preservation_edit_residual": preserve_residual,
                            "target_affine_residual": target_residual,
                            "edited_keep_affine_residual": edited_keep_residual,
                            "candidate_row_sums": row_sums})
        if not protected:
            raise EditRejected("protected_entry_changed", "A forbidden candidate entry changed")
        if not all(np.isfinite(value).all() for value in
                   (preserve_residual, target_residual, edited_keep_residual)):
            raise EditRejected("nonfinite_residual", "Candidate affine constraints contain nonfinite arithmetic")
        if max(_maximum(preserve_residual), _maximum(target_residual), _maximum(edited_keep_residual)) > constraint_tolerance:
            raise EditRejected("constraint_residual", "The numerical candidate does not satisfy all declared affine constraints")
        if not np.isfinite(row_sums).all() or np.max(row_sums) > row_sum_budget:
            raise EditRejected("candidate_exceeds_budget", "This minimum-L2 candidate exceeds the row-sum budget; other feasible edits are not excluded")

        diagnostics["stage"] = "edited_forward_validation"
        after_keep = np.array([forward(candidate, u, "after_keep_" + str(i))
                               for i, u in enumerate(probes)]).reshape(kept.shape)
        after_new = forward(candidate, new_u, "after_new")
        keep_error, keep_change, target_error = after_keep - kept, after_keep - before_keep, after_new - target
        diagnostics.update({"after_keep_predictions": after_keep, "after_new_prediction": after_new,
                            "after_keep_prediction_residual": keep_error,
                            "keep_prediction_change": keep_change, "target_prediction_residual": target_error})
        if not all(np.isfinite(value).all() for value in (keep_error, keep_change, target_error)):
            raise EditRejected("nonfinite_residual", "Edited forward prediction residuals contain nonfinite arithmetic")
        diagnostics.update({"maximum_keep_prediction_error": _maximum(keep_error),
                            "maximum_keep_prediction_change": _maximum(keep_change),
                            "maximum_target_prediction_error": _maximum(target_error)})
        if max(_maximum(keep_error), _maximum(keep_change), _maximum(target_error)) > prediction_tolerance:
            raise EditRejected("forward_prediction_residual", "Independent edited forward predictions fail the declared preservation or target tolerance")
        diagnostics.update({"stage": "accepted", "accepted": True, "candidate_only": True,
                            "no_op": bool(np.all(delta == 0)), "optimizer_steps": 0,
                            "minimum_norm_scope": "Row-wise numerical-nullspace formula; already-satisfied rows use zero. No minimum-L1 or budget-constrained optimum is claimed.",
                            "external_observation_acquisition_cost": None,
                            "wall_time_scope": "This call, including input checks and independent pre/post forward verification; externally supplied observations and caller persistence excluded."})
        diagnostics["wall_seconds"] = time.perf_counter() - started
        return diagnostics
    except (EditRejected, ValueError, TypeError, KeyError, OverflowError, FloatingPointError, np.linalg.LinAlgError) as error:
        diagnostics.update({"accepted": False, "wall_seconds": time.perf_counter() - started})
        if isinstance(error, EditRejected):
            error.diagnostics = diagnostics
            diagnostics["rejection_code"] = error.code
            raise
        failure = EditRejected("numerical_or_input_domain", str(error), diagnostics)
        diagnostics["rejection_code"] = failure.code
        raise failure from error
