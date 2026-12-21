"""Small real-matrix nuisance profiling; no model, optimizer, RNG or bounds solver.

Blocks have exactly residual (rows,), shared (rows, shared_width), and nuisance
(rows, local_width). Widths may be zero; residual blocks must be nonempty.
Penalties are PSD matrices, not their square-root factors. Rank truncation is a
declared numerical approximation. Diagnostics expose spectral cutoffs and the
roundoff correction used to factor an otherwise admissible PSD penalty.
"""

import numpy as np


__all__ = ["profile"]
ROUNDING_FACTOR = 64. * np.finfo(float).eps


def _array(value, shape, label):
    result = np.asarray(value)
    if result.dtype.kind not in "fiu" or not np.isfinite(result).all():
        raise ValueError(label + " must be finite and real numeric")
    if shape is not None and result.shape != shape:
        raise ValueError(label + " has incompatible shape")
    return result.astype(float, copy=True)


def _scalar(value, label):
    result = float(value)
    if not np.isfinite(result):
        raise ValueError(label + " is nonfinite")
    return result


def _penalty(value, width, label):
    matrix = np.zeros((width, width)) if value is None else _array(value, (width, width), label)
    scale = float(np.max(np.abs(matrix), initial=0.))
    tolerance = ROUNDING_FACTOR * max(1, width) * scale
    symmetry_error = float(np.max(np.abs(matrix - matrix.T), initial=0.))
    if symmetry_error > tolerance:
        raise ValueError(label + " must be symmetric")
    symmetric = matrix / 2. + matrix.T / 2.
    if width:
        eigenvalues, eigenvectors = np.linalg.eigh(symmetric)
        if not np.isfinite(eigenvalues).all() or np.min(eigenvalues) < -tolerance:
            raise ValueError(label + " must be positive semidefinite")
        factor = np.sqrt(np.maximum(eigenvalues, 0.))[:, None] * eigenvectors.T
    else:
        eigenvalues, factor = np.empty(0), np.empty((0, 0))
    error = float(np.max(np.abs(factor.T @ factor - symmetric), initial=0.))
    diagnostics = {"minimum_eigenvalue": float(np.min(eigenvalues)) if width else 0.,
                   "roundoff_tolerance": tolerance, "symmetry_error": symmetry_error,
                   "factorization_maximum_error": error, "negative_eigenvalues_clipped": int(np.sum(eigenvalues < 0))}
    return symmetric, factor, diagnostics


def _svd(matrix, rank_rtol, floor=0., protected=None):
    if matrix.shape[1]:
        left, singular, right = np.linalg.svd(matrix, full_matrices=False)
    else:
        left, singular, right = np.empty((matrix.shape[0], 0)), np.empty(0), np.empty((0, 0))
    if not np.isfinite(singular).all():
        raise ValueError("Nonfinite singular values")
    cutoff = max(rank_rtol * float(singular[0]) if singular.size else 0., floor)
    rank = int(np.sum(singular > cutoff))
    if protected is not None and right.shape[0] > rank:
        discarded = right[rank:].T
        image = protected @ discarded
        rounding = ROUNDING_FACTOR * max(1, matrix.shape[1]) * (np.abs(protected) @ np.abs(discarded))
        if np.any(np.linalg.norm(image, axis=0) > np.linalg.norm(rounding, axis=0)):
            raise ValueError("Rank cutoff would discard supplied penalty curvature; reduce rank_rtol or rescale")
    diagnostics = {"rank": rank, "cutoff": cutoff, "projection_roundoff_floor": floor,
                   "singular_values": singular.copy(), "discarded_singular_values": singular[rank:].copy()}
    return left[:, :rank], singular[:rank], right[:rank], diagnostics


def _solve(factors, target):
    left, singular, right, diagnostics = factors
    result = -(right.T @ ((left.T @ target) / singular)) if singular.size else np.zeros(right.shape[1])
    if not np.isfinite(result).all():
        raise ValueError("Nonfinite pseudoinverse step")
    return result


def profile(blocks, shared_penalty=None, nuisance_penalties=None, rank_rtol=1e-12):
    """Eliminate nuisance variables from a fixed quadratic residual model.

    The objective is half the residual squared norm plus half each step's
    quadratic penalty. None means zero penalty; nuisance_penalties otherwise
    has one matrix-or-None entry per block. Inputs are never modified.

    projected_shared_rank is the undamped geometric projection rank, whereas
    reduced_model_rank includes supplied penalties. shared_width=0 is supported.
    The minimum-norm shared solution is followed by minimum-norm local recovery;
    with deficient shared rank this need not be the joint minimum-norm step.

    Rank cutoffs use rank_rtol times the largest singular value. Projected
    matrices also have a reported input-scale roundoff floor, preventing
    projection noise alone from being interpreted as identifiable directions.
    Tiny negative penalty eigenvalues within the reported roundoff tolerance
    are clipped only for the square-root factor; returned model values use the
    original symmetric quadratic form. No jitter or ridge is introduced.
    """
    tolerance = _array(rank_rtol, (), "rank_rtol").item()
    if not 0. <= tolerance < 1.:
        raise ValueError("rank_rtol must be in [0, 1)")
    try:
        supplied = list(blocks)
    except TypeError as error:
        raise ValueError("blocks must be a nonempty iterable of named blocks") from error
    if not supplied:
        raise ValueError("At least one residual block is required")
    rows, shared_width = [], None
    for block in supplied:
        if not isinstance(block, dict) or set(block) != {"residual", "shared", "nuisance"}:
            raise ValueError("Each block must have exactly residual, shared, nuisance")
        residual = _array(block["residual"], None, "residual")
        shared = _array(block["shared"], None, "shared")
        nuisance = _array(block["nuisance"], None, "nuisance")
        if residual.ndim != 1 or not residual.size or shared.ndim != 2 or nuisance.ndim != 2:
            raise ValueError("Expected nonempty vector residual and matrix Jacobian blocks")
        if shared.shape[0] != residual.size or nuisance.shape[0] != residual.size:
            raise ValueError("Residual and Jacobian row counts differ")
        shared_width = shared.shape[1] if shared_width is None else shared_width
        if shared.shape[1] != shared_width:
            raise ValueError("Shared column counts differ between blocks")
        rows.append((residual, shared, nuisance))
    if nuisance_penalties is None:
        penalties = [None] * len(rows)
    else:
        try:
            penalties = list(nuisance_penalties)
        except TypeError as error:
            raise ValueError("nuisance_penalties must be a per-block sequence") from error
        if len(penalties) != len(rows):
            raise ValueError("Nuisance penalty count differs from block count")
    shared_matrix, shared_factor, shared_diagnostics = _penalty(shared_penalty, shared_width, "shared_penalty")
    projected_blocks, geometric_blocks, protected_blocks, retained = [], [], [shared_factor], []
    reduced_targets, local_diagnostics, penalty_diagnostics = [], [], []
    input_scale_squared = 0.
    for row_index, ((residual, shared, nuisance), penalty) in enumerate(zip(rows, penalties)):
        local_width = nuisance.shape[1]
        matrix, factor, penalty_info = _penalty(penalty, local_width, "nuisance_penalties[" + str(row_index) + "]")
        original = _svd(nuisance, tolerance)
        geometric_blocks.append(shared - original[0] @ (original[0].T @ shared))
        augmented = np.vstack((nuisance, factor))
        augmented_target = np.r_[residual, np.zeros(local_width)]
        augmented_shared = np.vstack((shared, np.zeros((local_width, shared_width))))
        factors = _svd(augmented, tolerance, protected=factor)
        coefficients = np.column_stack((augmented_target, augmented_shared))
        projected = coefficients - factors[0] @ (factors[0].T @ coefficients)
        reduced_targets.append(projected[:, 0])
        projected_blocks.append(projected[:, 1:])
        protected_blocks.append(projected[residual.size:, 1:])
        retained.append((matrix, factors, augmented_target, augmented_shared))
        local_diagnostics.append({"original": original[3], "augmented": factors[3]})
        penalty_diagnostics.append(penalty_info)
        input_scale_squared += float(np.sum(shared * shared))
    input_scale = np.sqrt(_scalar(input_scale_squared, "shared input scale"))
    reduced = np.vstack((*projected_blocks, shared_factor))
    target = np.concatenate((*reduced_targets, np.zeros(shared_width)))
    floor = ROUNDING_FACTOR * max(1, *reduced.shape) * input_scale
    reduced_factors = _svd(reduced, tolerance, floor, np.vstack(protected_blocks))
    shared_step = _solve(reduced_factors, target)
    geometric = np.vstack(geometric_blocks)
    geometric_floor = ROUNDING_FACTOR * max(1, *geometric.shape) * input_scale
    geometric_factors = _svd(geometric, tolerance, geometric_floor)
    nuisance_steps = [_solve(factors, augmented_target + augmented_shared @ shared_step)
                      for matrix, factors, augmented_target, augmented_shared in retained]
    initial_loss = residual_loss = original_slope = 0.
    penalty_value = .5 * float(shared_step @ shared_matrix @ shared_step)
    gradient_shared = shared_matrix @ shared_step
    gradient_local, linear_residuals = [], []
    for (residual, shared, nuisance), local_step, (matrix, factors, augmented_target, augmented_shared) in zip(rows, nuisance_steps, retained):
        change = shared @ shared_step + nuisance @ local_step
        endpoint = residual + change
        linear_residuals.append(endpoint)
        initial_loss += .5 * float(residual @ residual)
        residual_loss += .5 * float(endpoint @ endpoint)
        original_slope += float(residual @ change)
        penalty_value += .5 * float(local_step @ matrix @ local_step)
        gradient_shared += shared.T @ endpoint
        gradient_local.append(nuisance.T @ endpoint + matrix @ local_step)
    gradient = np.concatenate((gradient_shared, *gradient_local))
    model_value = residual_loss + penalty_value
    reduced_value = .5 * float(np.sum((target + reduced @ shared_step) ** 2))
    result = {"shared_step": shared_step, "nuisance_steps": nuisance_steps,
              "nuisance_ranks": [item["original"]["rank"] for item in local_diagnostics],
              "projected_shared_rank": geometric_factors[3]["rank"], "reduced_model_rank": reduced_factors[3]["rank"],
              "initial_residual_loss": _scalar(initial_loss, "initial residual loss"),
              "predicted_residual_loss": _scalar(residual_loss, "predicted residual loss"),
              "penalized_model_value": _scalar(model_value, "penalized model value"),
              "gradient_dot_step": _scalar(original_slope, "original slope"),
              "linearized_residuals": linear_residuals,
              "normal_equation_residual": _scalar(np.linalg.norm(gradient), "normal equation residual"),
              "reduced_model_value": _scalar(reduced_value, "reduced model value"),
              "model_reconstruction_error": _scalar(abs(model_value - reduced_value), "model reconstruction error"),
              "rank_rtol": tolerance,
              "rank_diagnostics": {"nuisance": local_diagnostics, "geometric_shared": geometric_factors[3],
                                   "reduced_model": reduced_factors[3]},
              "penalty_diagnostics": {"shared": shared_diagnostics, "nuisance": penalty_diagnostics}}
    if not all(np.isfinite(value).all() for value in linear_residuals):
        raise ValueError("Nonfinite linearized residuals")
    return result
