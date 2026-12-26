"""Independent NumPy implementation of Kim et al. arXiv:2612.41035v1, Eq. 1-2.

This is a local linear projection fit. Inputs must share a latent state, token
position and ordering across clean and perturbed views. No I/O or model mutation.
"""
import numpy as np


def protected_delta(weight, perturbed, clean, *, scene=None, wrist=None,
                    protection=2.0, precision="paper"):
    """Return a [m,d] update to add to weight, not the updated weight itself.

    weight [m,d], clean [n,d], perturbed [n,d] or [q,n,d].
    scene [s,d] and wrist [r,d] contain additional protected features.
    scene also enters the lower-median estimator (q copies of each row).
    Pass each distinct protected row once. Bias is unchanged.
    precision="paper" uses FP32 and stores FP16. "reference" uses FP64.
    Changing protection from 2 is an ablation.
    """
    if precision not in ("paper", "reference"):
        raise ValueError("precision must be paper or reference")
    dtype = np.float32 if precision == "paper" else np.float64
    if not np.isfinite(protection) or protection < 0:
        raise ValueError("invalid protection weight")

    def array(a, ndim):
        v = np.asarray(a)
        if v.ndim not in ndim or v.dtype.kind not in "iuf" or not v.size:
            raise ValueError("expected a nonempty real matrix or stack")
        v = v.astype(dtype, copy=False)
        if not np.isfinite(v).all():
            raise ValueError("nonfinite features or weights")
        return v

    w = array(weight, (2,))
    c = array(clean, (2,))
    p = array(perturbed, (2, 3))
    p = p[None, ...] if p.ndim == 2 else p
    q, n, d = p.shape
    if c.shape != (n, d) or w.shape[1] != d:
        raise ValueError("unmatched calibration pairs or input dimensions")
    x = p.reshape(-1, d)
    anchors = [c]
    norms = [np.linalg.norm(x, axis=1)]
    for i, extra in enumerate((scene, wrist)):
        if extra is not None:
            a = array(extra, (2,))
            if a.shape[1] != d:
                raise ValueError("reference dimension mismatch")
            anchors.append(a)
            if i == 0:
                norms.append(np.repeat(np.linalg.norm(a, axis=1), q))
    k = np.concatenate(anchors)
    norms = np.concatenate(norms)
    mid = (norms.size - 1) // 2
    scale = np.partition(norms, mid)[mid]
    ridge = scale * scale
    if not np.isfinite(ridge) or ridge <= 0:
        raise ValueError("degenerate ridge scale")
    with np.errstate(over="raise", invalid="raise", divide="raise"):
        residual = (c[None, ...] - p).reshape(-1, d) @ w.T
        h = (x.T @ x) / q + dtype(protection) * (k.T @ k)
        h.flat[::d + 1] += ridge
        rhs = (x.T @ residual) / q
        chol = np.linalg.cholesky(h)
        delta = np.linalg.solve(chol.T, np.linalg.solve(chol, rhs)).T
        if precision == "paper":
            delta = delta.astype(np.float16)
    if not np.isfinite(delta).all():
        raise ValueError("nonfinite update")
    return delta
