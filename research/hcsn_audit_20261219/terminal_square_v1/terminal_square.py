"""Terminal squared loss in a finite risk-preserving edit subspace.

The supplied M maps first-layer Call increments to fixed terminal logits.
Positive ridge uses every computed A/S singular value, without input/output
rank truncation. Zero ridge uses declared TSVD cutoffs. Guard nullspaces are
always numerical retained-nullspace models; original guard residuals remain
observable. No nonlinear forward, backpropagation, or label generation occurs
inside this solver.
"""
import numpy as np


class DomainError(ValueError):
    pass


def _matrix(value, name, empty_columns=False):
    a = np.asarray(value, dtype=np.float64)
    if (a.ndim != 2 or a.shape[0] == 0
            or (a.shape[1] == 0 and not empty_columns)
            or not np.isfinite(a).all()):
        raise DomainError(name + " must be a finite matrix of the required shape")
    return a


def _compact_svd(a):
    if min(a.shape) == 0:
        return (np.empty((a.shape[0], 0)), np.empty(0),
                np.empty((0, a.shape[1])))
    return np.linalg.svd(a, full_matrices=False)


def solve_terminal_square(X, Y, guard, M, Q=None, ridge=0.25, rcond=1e-12):
    """Solve ||M R X-Y||_F^2+ridge||R||_F^2 subject to A_g R=RQ=0.

    U spans the retained numerical nullspace of guard; V spans ker(Q.T).
    R=U Z V.T. With A=M U and S=V.T X, the reduced normal equation is
    A.T A Z S S.T + ridge Z = A.T Y S.T. Saved diagnostics use the original
    input matrices, including singular values excluded by the TSVD model.
    """
    X = _matrix(X, "X")
    Y = _matrix(Y, "Y")
    guard = _matrix(guard, "guard")
    M = _matrix(M, "M")
    d, n = X.shape
    m = guard.shape[1]
    if M.shape != (Y.shape[0], m) or Y.shape[1] != n:
        raise DomainError("Input, target, guard, and terminal map shapes disagree")
    Q = np.empty((d, 0)) if Q is None else _matrix(Q, "Q", True)
    if Q.shape[0] != d or Q.shape[1] > d:
        raise DomainError("Q has incompatible dimensions")
    if Q.shape[1] and np.linalg.norm(Q.T @ Q - np.eye(Q.shape[1]), 2) > 1e-12:
        raise DomainError("Q must have orthonormal columns")
    ridge, rcond = float(ridge), float(rcond)
    if (not np.isfinite(ridge) or ridge < 0 or not np.isfinite(rcond)
            or not 0 < rcond < 1):
        raise DomainError("Invalid ridge or relative SVD cutoff")

    _, sg, vtg = np.linalg.svd(guard, full_matrices=True)
    cutoff_g = float(rcond * sg[0]) if sg.size else 0.0
    rank_g = int(np.sum(sg > cutoff_g))
    U = vtg[rank_g:].T
    if Q.shape[1]:
        _, sq, vtq = np.linalg.svd(Q.T, full_matrices=True)
        V = vtq[Q.shape[1]:].T
    else:
        sq = np.empty(0)
        V = np.eye(d)
    A, S = M @ U, V.T @ X
    ua, sa, vta = _compact_svd(A)
    us, ss, vts = _compact_svd(S)
    cutoff_a = float(rcond * sa[0]) if sa.size else 0.0
    cutoff_s = float(rcond * ss[0]) if ss.size else 0.0
    keep_a, keep_s = sa > cutoff_a, ss > cutoff_s
    gain = np.zeros((sa.size, ss.size))
    with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
        product = sa[:, None] * ss[None, :]
        if (not np.isfinite(product).all()
                or np.any((product == 0) & (sa[:, None] > 0) & (ss[None, :] > 0))):
            raise DomainError("Singular-value product is outside floating range")
        if ridge > 0:
            # No A or S singular direction is removed by rcond in this branch.
            root_ridge = np.sqrt(ridge)
            low = product <= root_ridge
            gain[low] = (product[low] / ridge) / (1 + (product[low] / root_ridge) ** 2)
            gain[~low] = (1 / product[~low]) / (1 + (root_ridge / product[~low]) ** 2)
        else:
            keep = keep_a[:, None] & keep_s[None, :]
            gain[keep] = 1.0 / product[keep]
        transformed_target = ua.T @ Y @ vts.T
        Z = vta.T @ (gain * transformed_target) @ us.T
        R = U @ Z @ V.T
        predicted = M @ R @ X
        residual = predicted - Y
        reduced_normal = A.T @ (A @ Z @ S - Y) @ S.T + ridge * Z
        original_guard = guard @ R
        protection = R @ Q
        projection = R - U @ (U.T @ R @ V) @ V.T
        objective = float(np.sum(residual * residual) + ridge * np.sum(R * R))
        norm_bound = float(np.linalg.norm(Y) / (2 * np.sqrt(ridge))) if ridge > 0 else None
    arrays = {"R": R, "Z": Z, "U": U, "V": V, "A": A, "S": S,
              "predicted_change": predicted, "target_residual": residual,
              "reduced_normal_residual": reduced_normal,
              "original_guard_residual": original_guard,
              "right_protection_residual": protection,
              "two_sided_projection_residual": projection,
              "guard_singular_values": sg, "Q_singular_values": sq,
              "A_singular_values": sa, "S_singular_values": ss,
              "A_left_singular_vectors": ua, "A_right_singular_vectors_T": vta,
              "S_left_singular_vectors": us, "S_right_singular_vectors_T": vts,
              "spectral_gain": gain, "transformed_target": transformed_target,
              "guard_discarded_nonzero": sg[(sg > 0) & (sg <= cutoff_g)],
              "A_below_diagnostic_cutoff": sa[(sa > 0) & (~keep_a)],
              "S_below_diagnostic_cutoff": ss[(ss > 0) & (~keep_s)]}
    if (not all(np.isfinite(v).all() for v in arrays.values()) or not np.isfinite(objective)
            or (norm_bound is not None and not np.isfinite(norm_bound))):
        raise DomainError("Terminal solution or its diagnostics are nonfinite")
    return {**arrays, "objective": objective, "ridge": ridge, "rcond": rcond,
            "guard_cutoff": cutoff_g, "guard_retained_rank": rank_g,
            "left_nullity": int(U.shape[1]), "right_nullity": int(V.shape[1]),
            "A_cutoff": cutoff_a, "S_cutoff": cutoff_s,
            "A_rank_at_cutoff": int(np.sum(keep_a)),
            "S_rank_at_cutoff": int(np.sum(keep_s)),
            "spectral_truncation_used": bool(ridge == 0), "norm_bound": norm_bound,
            "method": "terminal_spectral_ridge" if ridge > 0 else "terminal_tsvd_minimum_norm",
            "scope": "Original guard residual is retained; rank decisions describe the declared floating TSVD model."}
