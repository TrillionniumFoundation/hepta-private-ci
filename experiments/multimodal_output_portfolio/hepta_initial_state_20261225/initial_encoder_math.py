"""Independent constrained-initial-state contract, reusing qualified QVI B3.

No phase, transport, reset, FIFO or first-passage operator is replaced here.
Layout matches the native adapter: 8x6 boundary rows, then 8x49x6 mass rows;
each affine row ends in its bias. Full simplex is a warm population profile.
"""

import numpy as np
import qvi_batch as q


def _inputs(parameters, inputs, adapter, mode):
    p, x, a = (np.asarray(v, dtype=np.float64) for v in (parameters, inputs, adapter))
    if (p.shape != (166,) or x.ndim != 2 or x.shape[1] != 5 or len(x) == 0
            or a.shape != (2400,) or mode not in ("ResetDeposit", "FullSimplex")
            or any(not np.all(np.isfinite(v)) for v in (p, x, a))):
        raise ValueError("invalid native initial-encoder contract")
    return p, x, a, np.column_stack((x, np.ones(len(x))))


def initial_map(parameters, inputs, adapter, mode="ResetDeposit"):
    p, x, a, homogeneous = _inputs(parameters, inputs, adapter, mode)
    raw = p[68:76] + homogeneous @ a[:48].reshape(8, 6).T
    boundary = q.LOW + q.SPAN * q.sigmoid(raw)
    if mode == "ResetDeposit":
        active = q.deposition(boundary)[0]
        state = q.State(boundary, active, np.zeros((len(x), 8, 8)), np.zeros((len(x), 8)))
    else:
        logits = np.einsum("ikj,nj->nik", a[48:].reshape(8, 49, 6), homogeneous)
        weights = np.exp(logits - logits.max(axis=2, keepdims=True))
        mass = weights / weights.sum(axis=2, keepdims=True)
        state = q.State(boundary, mass[:, :, :40].copy(), mass[:, :, 40:48].copy(),
                        mass[:, :, 48].copy())
    state.validate()
    return state


def initial_vjp(parameters, inputs, adapter, cotangent, mode="ResetDeposit"):
    p, x, a, homogeneous = _inputs(parameters, inputs, adapter, mode)
    state = initial_map(p, x, a, mode)
    for bar, primal in zip(cotangent.arrays(), state.arrays()):
        if bar.shape != primal.shape or not np.all(np.isfinite(bar)):
            raise ValueError("invalid initial-state cotangent")
    bbar = cotangent.boundary.copy()
    abar = np.zeros_like(a)
    xbar = np.zeros_like(x)
    if mode == "ResetDeposit":
        bbar += np.sum(cotangent.active * q.deposition(state.boundary)[1], axis=2)
    else:
        mass = np.concatenate((state.active, state.age, state.escape[:, :, None]), axis=2)
        mbar = np.concatenate((cotangent.active, cotangent.age,
                               cotangent.escape[:, :, None]), axis=2)
        h = mass * (mbar - np.sum(mass * mbar, axis=2, keepdims=True))
        abar[48:] = np.einsum("nik,nj->ikj", h, homogeneous).ravel()
        xbar += np.einsum("nik,ikj->nj", h, a[48:].reshape(8, 49, 6)[:, :, :5])
    raw = p[68:76] + homogeneous @ a[:48].reshape(8, 6).T
    e = np.exp(-np.abs(raw))
    g = bbar * q.SPAN * e / (1 + e)**2
    abar[:48] = (g.T @ homogeneous).ravel()
    xbar += g @ a[:48].reshape(8, 6)[:, :5]
    pbar = np.zeros_like(p)
    pbar[68:76] = g.sum(axis=0)
    if any(not np.all(np.isfinite(v)) for v in (pbar, xbar, abar)):
        raise FloatingPointError("nonfinite initial-encoder VJP")
    return pbar, xbar, abar
