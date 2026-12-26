"""Post-fit prefix information with initial-state nuisance directions projected out."""

import numpy as np


def project_information(shared_blocks, nuisance_blocks, *, relative_cutoff=1e-9, absolute_cutoff=1e-13, noise_std=None):
    if not isinstance(shared_blocks, (list, tuple)) or len(shared_blocks) != len(nuisance_blocks) or not shared_blocks:
        raise ValueError("Paired nonempty trajectory Jacobian blocks required")
    if not np.isfinite([relative_cutoff, absolute_cutoff]).all() or not 0 < relative_cutoff < 1 or absolute_cutoff <= 0:
        raise ValueError("Explicit positive rank cutoffs required")
    if noise_std is not None and (not np.isfinite(noise_std) or noise_std <= 0):
        raise ValueError("Fisher scaling requires strictly positive measurement noise")
    residual_blocks, shared_arrays, diagnostics = [], [], []
    width = None
    for shared, nuisance in zip(shared_blocks, nuisance_blocks):
        shared, nuisance = np.asarray(shared, dtype=float), np.asarray(nuisance, dtype=float)
        if shared.ndim != 2 or nuisance.ndim != 2 or shared.shape[0] != nuisance.shape[0] or not shared.shape[0]:
            raise ValueError("Jacobian rows must match")
        if shared.shape[1] < 1 or not np.isfinite(shared).all() or not np.isfinite(nuisance).all():
            raise ValueError("Finite Jacobians with a shared parameter dimension required")
        width = shared.shape[1] if width is None else width
        if shared.shape[1] != width:
            raise ValueError("Shared column dimensions differ")
        left, singular, _right = np.linalg.svd(nuisance, full_matrices=False)
        threshold = max(absolute_cutoff, relative_cutoff * singular[0]) if singular.size else absolute_cutoff
        rank = int(np.sum(singular > threshold))
        projected = shared - left[:, :rank] @ (left[:, :rank].T @ shared)
        residual_blocks.append(projected)
        shared_arrays.append(shared)
        diagnostics.append({"rows": len(shared), "nuisance_columns": nuisance.shape[1], "nuisance_rank": rank,
                            "nuisance_singular_values": singular, "nuisance_threshold": threshold})
    shared_matrix, residual_matrix = np.vstack(shared_arrays), np.vstack(residual_blocks)
    known_singular = np.linalg.svd(shared_matrix, compute_uv=False)
    residual_singular = np.linalg.svd(residual_matrix, compute_uv=False)
    threshold = max(absolute_cutoff, relative_cutoff * residual_singular[0])
    known, effective = shared_matrix.T @ shared_matrix, residual_matrix.T @ residual_matrix
    removed = .5 * ((known - effective) + (known - effective).T)
    return {"known_state_gram": known, "effective_gram": effective, "known_state_singular_values": known_singular,
            "effective_singular_values": residual_singular, "effective_numerical_rank": int(np.sum(residual_singular > threshold)),
            "effective_threshold": threshold, "removed_information_eigenvalues": np.linalg.eigvalsh(removed),
            "fisher_information": None if noise_std is None else effective / noise_std ** 2,
            "trajectory_blocks": diagnostics, "relative_cutoff": relative_cutoff, "absolute_cutoff": absolute_cutoff,
            "scope": "Local unscaled mean Jacobians; finite rank cutoffs and parameter units matter. Projection is exact only for retained numerical nuisance subspace. Hard-boundary constraints need tangent-cone analysis, not this unconstrained formula. No global identifiability or optimizer convergence claim."}
