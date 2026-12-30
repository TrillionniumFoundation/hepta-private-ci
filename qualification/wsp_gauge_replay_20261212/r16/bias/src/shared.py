"""How closely can one shared PRICE row implement constant logit contrasts?"""
import os
for _var in ('OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'OMP_NUM_THREADS'):
    os.environ[_var] = '1'
import numpy as np


def analyze(H, Z):
    """Accept NumPy arrays or CPU/GPU torch tensors. Return no private rows."""
    def array(x):
        if hasattr(x, 'detach'):
            x = x.detach().double().cpu().numpy()
        return np.asarray(x, dtype=np.float64)

    h, z = array(H), array(Z)
    if h.ndim != 3 or h.shape[1:] != (7, 768) or z.shape != h.shape[:2] or len(h) < 4:
        raise ValueError('expected n x 7 x 768 hidden tensor and n x 7 score tensor')
    if not np.isfinite(h).all() or not np.isfinite(z).all():
        raise ValueError('nonfinite values')
    X = (h - h.mean(axis=1, keepdims=True)).reshape(-1, 768)
    I = np.eye(7)
    Y = np.tile(I - I.mean(axis=0), (len(h), 1))
    dirs = [(str(i), I[i]) for i in range(7)]
    dirs += [(f'{i}-{j}', I[i] - I[j]) for i in range(7) for j in range(i + 1, 7)]
    D = np.stack([d for _, d in dirs], axis=1)
    y = Y @ D
    Z0 = (z - z.mean(axis=1, keepdims=True)).ravel()
    T = np.column_stack((Y, Z0))
    norm = lambda a: np.linalg.norm(a, axis=0)
    stack = lambda a: np.asarray(a, dtype=float).round(8).tolist()
    U, s, Vh = np.linalg.svd(X, full_matrices=False)
    if s[0] == 0.:
        return dict(n=len(h), rank=0, all_relative_errors=1., identifiable=False)
    def solve(cut):
        good = s > s[0] * cut
        fit = Vh[good].T @ ((U[:, good].T @ T) / s[good, None])
        return fit, int(good.sum())
    fit, rank = solve(1.e-12)
    stable, rank6 = solve(1.e-6)
    delta = fit[:, :7] @ D
    residual = y - X @ delta
    errors = norm(residual) / norm(y)
    peak = np.abs(residual).max(0)
    errs6 = norm(y - X @ (stable[:, :7] @ D)) / norm(y)
    slopes = X.T @ residual
    # Out-of-block diagnostic in supplied order. Never use it to select a row.
    n = 7 * (len(h) * 2 // 3)
    row = np.linalg.lstsq(X[:n], Y[:n], rcond=1.e-6)[0]
    tail = norm(y[n:] - X[n:] @ (row @ D)) / norm(y[n:])
    # The centered original logits should lie near the same column space.
    rms = float(np.linalg.norm(X @ fit[:, -1] - Z0) / np.sqrt(len(Z0)))
    return dict(n=len(h), rank12=rank, rank6=rank6, max_singular=float(s[0]),
                effective_min=float(s[rank - 1]), centered_z_rmse=rms,
                centered_z_rms=float(np.sqrt(np.mean(Z0**2))),
                residual_normality=float((norm(slopes)/(norm(y)*s[0])).max()),
                rows=[name for name, _ in dirs], rel12=stack(errors), rel6=stack(errs6),
                row_norm12=stack(norm(delta)), peak_abs12=stack(peak), tail_rel6=stack(tail))
