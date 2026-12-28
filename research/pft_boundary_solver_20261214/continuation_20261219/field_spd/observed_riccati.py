"""Observed-state, time-varying extension of the frozen field SPD bridge.

Dynamics: y[k+1] = F[k] y[k] + c[k] + D[k] u[k] + zero-mean noise.
Stage cost: h[k] * ||E[k] y[k] - target[k]||**2 / 2
            + h[k] * lambda[k] * ||u[k]||**2 / 2.
Terminal cost: ||E[n] y[n] - target[n]||**2 / 2.

The new adapter preserves the original field_spd.py bytes and uses its
original-equation acceptance checks. This is a NumPy reference; numerical
tests of supplied matrices are separate from nonlinear model validation.
"""

import numpy as np

from field_spd import NumericalRejection, _array as _finite_array, _symmetric, field_actions


def _array(value, name, ndim):
    # A complex ndarray otherwise loses its imaginary part during float casting.
    # This API specifies a real quadratic problem, so reject that changed input.
    if np.iscomplexobj(value):
        raise NumericalRejection(f"{name}: expected real values")
    return _finite_array(value, name, ndim)


def _positive_steps(value, count, name):
    if np.iscomplexobj(value):
        raise NumericalRejection(f"{name}: expected real values")
    values = np.asarray(value, dtype=np.float64)
    if values.ndim == 0:
        values = np.full(count, values.item())
    if values.shape != (count,) or not np.isfinite(values).all() or np.any(values <= 0):
        raise NumericalRejection(f"{name}: expected positive scalar or per-step values")
    return values


def observed_riccati(transitions, blocks_by_step, noise_covariances,
                     step, effort_weight, observations, targets, drifts=None):
    """Return complete policy/value arrays for a supplied finite LQ problem.

observations has shape (n+1, p, r); targets has shape (n+1, p).
Rectangular and singular observation maps are permitted. For a four-state
loss/momentum field, E=[I,0] charges only the loss coordinates while keeping
the optimizer-state dynamics in F. Time-varying targets are explicit.
    """
    fs = _array(transitions, "transitions", 3)
    covariances = _array(noise_covariances, "noise_covariances", 3)
    es = _array(observations, "observations", 3)
    ts = _array(targets, "targets", 2)
    n, r, r2 = fs.shape
    if n == 0 or r == 0 or r != r2 or covariances.shape != fs.shape:
        raise NumericalRejection("incompatible transition or covariance shapes")
    if es.shape[0] != n + 1 or es.shape[1] == 0 or es.shape[2] != r or ts.shape != es.shape[:2]:
        raise NumericalRejection("incompatible observation or target shapes")
    if len(blocks_by_step) != n:
        raise NumericalRejection("incompatible owner stage count")
    blocks = [[_array(d, "owner block", 2) for d in parts] for parts in blocks_by_step]
    if any(not parts or any(d.shape[0] != r or d.shape[1] == 0 for d in parts) for parts in blocks):
        raise NumericalRejection("incompatible or empty owner blocks")
    action_sizes = [sum(d.shape[1] for d in parts) for parts in blocks]
    if len(set(action_sizes)) != 1:
        raise NumericalRejection("action dimension must remain fixed across the horizon")
    hs = _positive_steps(step, n, "step")
    weights = _positive_steps(effort_weight, n, "effort_weight")
    effort = hs * weights
    if not np.isfinite(effort).all() or np.any(effort <= 0):
        raise NumericalRejection("nonfinite or underflowed effort product")
    cs = np.zeros((n, r)) if drifts is None else _array(drifts, "drifts", 2)
    if cs.shape != (n, r):
        raise NumericalRejection("incompatible drift shape")
    p = np.zeros((n + 1, r, r))
    ell = np.zeros((n + 1, r))
    constant = np.zeros(n + 1)
    p[n] = es[n].T @ es[n]
    ell[n] = -es[n].T @ ts[n]
    constant[n] = ts[n] @ ts[n] / 2
    if not all(np.isfinite(x).all() for x in [p[n], ell[n], constant[n]]):
        raise NumericalRejection("nonfinite observed terminal value")
    gains, offsets, diagnostics = [None] * n, [None] * n, [None] * n
    for k in reversed(range(n)):
        covariance, _, tolerance = _symmetric(covariances[k], "noise covariance")
        if np.linalg.eigvalsh(covariance)[0] < -tolerance:
            raise NumericalRejection("noise covariance is not positive semidefinite")
        f, c, pn, ln = fs[k], cs[k], p[k + 1], ell[k + 1]
        rhs = np.column_stack((pn @ f, pn @ c + ln))
        parts, diagnostics[k] = field_actions(blocks[k], pn, rhs, effort[k])
        full = np.vstack(parts)
        gain, offset = -full[:, :r], full[:, r]
        gains[k], offsets[k] = gain, offset
        d = np.hstack(blocks[k])
        closed, intercept = f - d @ gain, c + d @ offset
        pk = (hs[k] * (es[k].T @ es[k]) + closed.T @ pn @ closed
              + effort[k] * gain.T @ gain)
        p[k] = (pk + pk.T) / 2
        ell[k] = (-hs[k] * es[k].T @ ts[k] + closed.T @ (pn @ intercept + ln)
                  - effort[k] * gain.T @ offset)
        constant[k] = (constant[k + 1] + hs[k] * float(ts[k] @ ts[k]) / 2
                       + float(intercept @ pn @ intercept) / 2 + float(ln @ intercept)
                       + float(np.trace(pn @ covariance)) / 2
                       + effort[k] * float(offset @ offset) / 2)
        if not all(np.isfinite(x).all() for x in [p[k], ell[k], constant[k], gain, offset]):
            raise NumericalRejection(f"nonfinite observed backward value at step {k}")
    return {"P": p, "ell": ell, "constant": constant,
            "K": np.array(gains), "v": np.array(offsets), "diagnostics": diagnostics}
