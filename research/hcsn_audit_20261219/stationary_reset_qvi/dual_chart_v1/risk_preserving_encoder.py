"""Structured QVI encoder with an exactly risk-preserving edit subspace.

B is the log-dimensionless-margin encoder; D is the log-decay encoder.
Risk is evaluated from B @ X directly, never by recombining two updated weights.
All theoretical guarantees are conditional on the normalized active QVI family.
The canonical state is (q=B@X, v=D@X). It is not a round-trip contract for
the separate (u,v) API when deriving u=q-v loses floating-point information.
"""
import numpy as np
import log_chart

ORTHOGONALITY_TOLERANCE = 1e-12
PINV_RCOND = 1e-12
EXACT_FIT_ATOL = 1e-10
EXACT_FIT_RTOL = 1e-10

class DomainError(ValueError):
    pass

def _matrix(value, name, allow_zero_columns=False):
    a = np.asarray(value, dtype=np.float64)
    if (a.ndim != 2 or a.shape[0] == 0
        or (a.shape[1] == 0 and not allow_zero_columns)
        or not np.isfinite(a).all()):
        raise DomainError(name + " must be a finite nonempty matrix")
    return a

def forward(B, D, X):
    B, D, X = _matrix(B, "B"), _matrix(D, "D"), _matrix(X, "X")
    if D.shape != B.shape or B.shape[1] != X.shape[0]:
        raise DomainError("B, D and X have incompatible shapes")
    with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
        q, v = B @ X, D @ X
        p = log_chart._primitives(q)
        xi, eta = p["log_f"] - v, p["risk_logit"]
        uv = np.stack((q-v, v), axis=-1)
        channels = np.stack((xi, eta), axis=-1)
        jac = np.empty(q.shape+(2,2))
        jac[...,0,0] = p["alpha"]
        jac[...,0,1] = -1.
        jac[...,1,0] = -1./p["omega"]
        jac[...,1,1] = 0.
    if not np.isfinite(uv).all() or not np.isfinite(channels).all() or not np.isfinite(jac).all():
        raise DomainError("Derived structured coordinates are outside floating range")
    return {"log_z":q, "log_decay":v, "derived_log_margin":uv[...,0], "log_channels":channels,
            "local_jacobian_wrt_q_v":jac}

def solve_log_call_edit(X, target_increment, Q=None, ridge=0.0):
    """Solve a protected squared-error subproblem, not a classification problem.

    Positive ridge solves the regularized problem numerically. Zero ridge uses
    a declared truncated SVD, solving the retained singular model; this need
    not minimize the untruncated problem. Exact_fit_within_tolerance checks
    actual target realization separately and is not a proof of infeasibility.
    """
    X, T = _matrix(X, "X"), _matrix(target_increment, "target_increment")
    d, n = X.shape
    if T.shape[1] != n:
        raise DomainError("Target and input sample counts differ")
    Q = np.empty((d,0)) if Q is None else _matrix(Q,"Q",allow_zero_columns=True)
    if Q.shape[0] != d or Q.shape[1] > d:
        raise DomainError("Q has incompatible dimensions")
    if Q.shape[1] and np.linalg.norm(Q.T @ Q - np.eye(Q.shape[1]), ord=2) > ORTHOGONALITY_TOLERANCE:
        raise DomainError("Q columns must be orthonormal")
    ridge = float(ridge)
    if not np.isfinite(ridge) or ridge < 0:
        raise DomainError("ridge must be finite and nonnegative")
    P = np.eye(d)-Q@Q.T
    S = P@X
    singular_values = None
    retained_rank = None
    singular_cutoff = None
    with np.errstate(over="ignore", invalid="ignore"):
        if ridge == 0:
            left, singular_values, right = np.linalg.svd(S, full_matrices=False)
            singular_cutoff = float(PINV_RCOND*singular_values[0])
            retained = singular_values > singular_cutoff
            retained_rank = int(np.sum(retained))
            inverse_values = np.zeros_like(singular_values)
            inverse_values[retained] = 1./singular_values[retained]
            R = T @ (right.T*inverse_values) @ left.T
            method = "truncated_svd"
        elif n <= d:
            gram = S.T@S + ridge*np.eye(n)
            R = np.linalg.solve(gram, T.T).T@S.T
            method = "ridge_dual"
        else:
            gram = S@S.T + ridge*np.eye(d)
            R = np.linalg.solve(gram, S@T.T).T
            method = "ridge_primal"
        residual = R@X-T
        gradient = (residual@X.T+ridge*R)@P
        protection = R@Q
        objective = np.sum(residual*residual)+ridge*np.sum(R*R)
    if not all(np.isfinite(a).all() for a in (R,residual,gradient,protection)) or not np.isfinite(objective):
        raise DomainError("Edit or objective is outside floating range")
    threshold = EXACT_FIT_ATOL+EXACT_FIT_RTOL*np.max(np.abs(T))
    return {"R":R, "projector":P, "projected_inputs":S,
            "target_residual":residual, "projected_normal_residual":gradient,
            "protection_residual":protection, "objective":float(objective),
            "exact_fit_within_tolerance":bool(np.max(np.abs(residual)) <= threshold),
            "exact_fit_threshold":float(threshold), "ridge":ridge,
            "method":method, "pinv_rcond":PINV_RCOND if ridge==0 else None,
            "retained_rank":retained_rank,"singular_cutoff":singular_cutoff,
            "singular_values":singular_values}

def vjp(B, D, X, output_cotangent):
    """Analytic reverse derivative for the two internal log-output channels."""
    B, D, X = _matrix(B,"B"), _matrix(D,"D"), _matrix(X,"X")
    cached = forward(B,D,X)
    g = np.asarray(output_cotangent,dtype=np.float64)
    if g.shape != cached["log_channels"].shape or not np.isfinite(g).all():
        raise DomainError("Output cotangent has incompatible shape or values")
    with np.errstate(over="ignore",invalid="ignore"):
        qv = np.einsum("mnab,mna->mnb",cached["local_jacobian_wrt_q_v"],g)
        qgrad,vgrad = qv[...,0],qv[...,1]
        result = {"B":qgrad@X.T,"D":vgrad@X.T,
                  "X":B.T@qgrad+D.T@vgrad}
    if not all(np.isfinite(value).all() for value in result.values()):
        raise DomainError("Reverse derivative is outside floating range")
    return result

def apply_edit(D, R, scale=1.0):
    D, R = _matrix(D,"D"), _matrix(R,"R")
    if D.shape != R.shape:
        raise DomainError("D and R shapes differ")
    scale = float(scale)
    if not np.isfinite(scale) or not 0 <= scale <= 1:
        raise DomainError("scale must lie in [0,1]")
    with np.errstate(over="ignore", invalid="ignore"):
        out = D-scale*R
    if not np.isfinite(out).all():
        raise DomainError("Updated D is outside floating range")
    return out

