"""Independent NumPy/SciPy reference for the fixed two-cell closed-loop map.

No Torch or core implementation is imported.  The shared financial table ``c``
is frozen input data: its columns are Call and Put, and its rows are near, far,
and recovery.  This reference does not differentiate that table or its financial
parameters.  All cells use the same old probability and memory state at a step.

``trajectory`` differentiates the fixed discrete exponential-Euler map, using
SciPy's matrix-exponential Frechet derivative and the complete feedback chain.
``continuous_rhs`` instead defines the continuous probability-plus-memory ODE;
an ODE solution is a different reference object, not the discrete BP oracle.
Neither function supplies an outward-rounded state or derivative enclosure.
"""

import math

import numpy as np
from scipy.linalg import expm, expm_frechet
from scipy.linalg import expm as flux_expm


MEMORY_DECAY = (0.25, 1.0, 4.0)
MEMORY_WEIGHTS = (0.25, 0.5, 0.25)
FIXED_BIAS = (0.0625, -0.0625)
STATE_SIZE = 18  # Six probabilities followed by twelve memory coordinates.


def _array(value, shape, name):
    """Take an independent FP64 copy; do not clip or normalize input data."""
    result = np.array(value, dtype=np.float64, copy=True)
    if result.shape != shape or not np.isfinite(result).all():
        raise ValueError(f"{name} must have finite shape {shape}")
    return result


def _sigmoid(z):
    """Evaluate the scalar logistic function without an overflowing branch."""
    result = np.empty_like(z)
    nonnegative = z >= 0.0
    result[nonnegative] = 1.0 / (1.0 + np.exp(-z[nonnegative]))
    exponential = np.exp(z[~nonnegative])
    result[~nonnegative] = exponential / (1.0 + exponential)
    return result


def _field(p, q, W, H, c, external_input):
    """Build every cell's field from the same old p and q."""
    y = p @ c
    memory = np.sum(q * np.asarray(MEMORY_WEIGHTS)[None, None, :], axis=-1)
    z = (external_input / 4.0 + np.asarray(FIXED_BIAS)
         + np.einsum("ijc,jc->i", W, y)
         + np.einsum("ijc,jc->i", H, memory))
    sigmoid = _sigmoid(z)
    upward = 1.0 + sigmoid / 4.0
    default = 1.0 + (1.0 - sigmoid) / 4.0
    backward = default
    generators = np.zeros((2, 3, 3), dtype=np.float64)
    generators[:, 0, 0] = -upward - default
    generators[:, 0, 1] = upward
    generators[:, 0, 2] = default
    generators[:, 1, 0] = backward
    generators[:, 1, 1] = -backward
    generators[:, 2, 1] = 1.0
    generators[:, 2, 2] = -1.0
    return y, memory, sigmoid, generators


def _field_tangent(sp, sq, W, H, c, dW, dH, y, memory, sigmoid):
    """Include state feedback and direct W/H directions at the old state."""
    dy = sp @ c
    dm = np.sum(sq * np.asarray(MEMORY_WEIGHTS)[None, None, :], axis=-1)
    dz = (np.einsum("ijc,jc->i", dW, y)
          + np.einsum("ijc,jc->i", W, dy)
          + np.einsum("ijc,jc->i", dH, memory)
          + np.einsum("ijc,jc->i", H, dm))
    du = 0.25 * sigmoid * (1.0 - sigmoid) * dz
    # d(default) = d(backward) = -du; recovery rate and u+d are constant.
    tangent = np.zeros((2, 3, 3), dtype=np.float64)
    tangent[:, 0, 1] = du
    tangent[:, 0, 2] = -du
    tangent[:, 1, 0] = -du
    tangent[:, 1, 1] = du
    return dy, tangent


def trajectory(p0, q0, W, H, c, inputs, *, duration, steps, direction=None):
    """Return a synchronous fixed-N trajectory and optional directional tangent.

    Shapes: p0=(2,3), q0=(2,2,3), W=H=(2,2,2), c=(3,2), inputs=(N,2).
    The state order is near/far/recovery, and the memory channel order is
    Call/Put.  ``inputs[k]`` is the fixed external input for step k.  W[i,j,c]
    and H[i,j,c] couple source cell j/channel c into receiving cell i.

    ``direction`` is either None or exactly a dict with dp, dq, dW, dH having
    the corresponding initial-state/parameter shapes.  Duration, steps,
    external inputs, c, bias, memory rates and memory weights are fixed.
    Tangents are ambient derivatives; physical admissibility of the proposed
    parameter line is a separate caller/qualification obligation.

    p_history and q_history include the initial state.  Q_history records the
    generators evaluated at each old state.  When requested, sp_history and
    sq_history likewise include the initial direction.  The returned counts
    are actual Python entries/completions in this successful reference call;
    any numerical exception propagates to the qualification runner.
    """
    if type(steps) is not int or steps < 1:
        raise ValueError("steps must be a positive Python integer")
    if type(duration) is not float or not math.isfinite(duration) or duration <= 0:
        raise ValueError("duration must be a positive finite Python float")
    p = _array(p0, (2, 3), "p0")
    q = _array(q0, (2, 2, 3), "q0")
    W = _array(W, (2, 2, 2), "W")
    H = _array(H, (2, 2, 2), "H")
    c = _array(c, (3, 2), "c")
    inputs = _array(inputs, (steps, 2), "inputs")
    with_tangent = direction is not None
    if with_tangent:
        if not isinstance(direction, dict) or set(direction) != {"dp", "dq", "dW", "dH"}:
            raise ValueError("direction must contain exactly dp, dq, dW, dH")
        sp = _array(direction["dp"], (2, 3), "dp")
        sq = _array(direction["dq"], (2, 2, 3), "dq")
        dW = _array(direction["dW"], (2, 2, 2), "dW")
        dH = _array(direction["dH"], (2, 2, 2), "dH")

    h = duration / steps
    rates = np.asarray(MEMORY_DECAY)
    decay = np.exp(-rates * h)[None, None, :]
    hold_integral = (-np.expm1(-rates * h) / rates)[None, None, :]
    p_history = np.empty((steps + 1, 2, 3), dtype=np.float64)
    q_history = np.empty((steps + 1, 2, 2, 3), dtype=np.float64)
    Q_history = np.empty((steps, 2, 3, 3), dtype=np.float64)
    p_history[0], q_history[0] = p, q
    if with_tangent:
        sp_history = np.empty_like(p_history)
        sq_history = np.empty_like(q_history)
        sp_history[0], sq_history[0] = sp, sq
    counts = {"expm_calls": 0, "expm_completed": 0,
              "expm_frechet_calls": 0, "expm_frechet_completed": 0}

    for k in range(steps):
        # These snapshots remain untouched until BOTH cells and memories finish.
        old_p, old_q = p, q
        y, memory, sigmoid, generators = _field(old_p, old_q, W, H, c, inputs[k])
        Q_history[k] = generators
        next_p = np.empty_like(old_p)
        next_q = decay * old_q + hold_integral * y[:, :, None]
        if with_tangent:
            old_sp, old_sq = sp, sq
            dy, dQ = _field_tangent(old_sp, old_sq, W, H, c,
                                    dW, dH, y, memory, sigmoid)
            next_sp = np.empty_like(old_sp)
            next_sq = decay * old_sq + hold_integral * dy[:, :, None]
        for cell in range(2):
            argument = h * generators[cell]
            counts["expm_calls"] += 1
            transition = expm(argument)
            counts["expm_completed"] += 1
            next_p[cell] = old_p[cell] @ transition
            if with_tangent:
                counts["expm_frechet_calls"] += 1
                frechet = expm_frechet(argument, h * dQ[cell], compute_expm=False)
                counts["expm_frechet_completed"] += 1
                next_sp[cell] = old_sp[cell] @ transition + old_p[cell] @ frechet
        p, q = next_p, next_q
        p_history[k + 1], q_history[k + 1] = p, q
        if with_tangent:
            sp, sq = next_sp, next_sq
            sp_history[k + 1], sq_history[k + 1] = sp, sq

    result = {"p": p, "q": q, "p_history": p_history, "q_history": q_history,
              "Q_history": Q_history, "counts": counts}
    if with_tangent:
        result.update(sp=sp, sq=sq, sp_history=sp_history, sq_history=sq_history)
    return result


def flux_audit(p_history, Q_history, *, duration, steps):
    """Audit expected recovery entries/exits for each frozen-generator step.

    A separate 5-by-5 block exponential uses A=[[Q,C],[0,0]], where C[near,0]
    is the near-to-recovery rate and C[recovery,1]=1 is the recovery exit rate.
    A row [old_p,0,0] times exp(h*A) contains the propagated probability and
    the two integrated expected counts.  Counts can exceed a final occupancy;
    they are not instantaneous rates or simulated integer event counts.

    This function consumes the supplied old-state Q history without rebuilding
    feedback.  It compares the independent propagated probability with the
    supplied next p and reports delta(p_recovery)-in+out.  No tolerance or
    pass/fail decision is imposed, and no input history is modified.
    """
    if type(steps) is not int or steps < 1:
        raise ValueError("steps must be a positive Python integer")
    if type(duration) is not float or not math.isfinite(duration) or duration <= 0:
        raise ValueError("duration must be a positive finite Python float")
    p_history = _array(p_history, (steps + 1, 2, 3), "flux p_history")
    Q_history = _array(Q_history, (steps, 2, 3, 3), "flux Q_history")
    h = duration / steps
    totals_in, totals_out = np.zeros(2), np.zeros(2)
    records = []
    counts = {"flux_expm_calls": 0, "flux_expm_completed": 0}
    for k in range(steps):
        for cell in range(2):
            block = np.zeros((5, 5), dtype=np.float64)
            block[:3, :3] = Q_history[k, cell]
            block[0, 3] = Q_history[k, cell, 0, 2]
            block[2, 4] = 1.0
            initial = np.concatenate((p_history[k, cell], np.zeros(2)))
            counts["flux_expm_calls"] += 1
            propagated = initial @ flux_expm(h * block)
            counts["flux_expm_completed"] += 1
            entered, exited = float(propagated[3]), float(propagated[4])
            change = float(p_history[k + 1, cell, 2] - p_history[k, cell, 2])
            totals_in[cell] += entered
            totals_out[cell] += exited
            records.append({
                "step": k, "cell": cell, "expected_in": entered,
                "expected_out": exited,
                "p_l1_difference": float(np.sum(np.abs(
                    propagated[:3] - p_history[k + 1, cell]))),
                "recovery_balance_residual": change - entered + exited,
            })
    per_cell = []
    for cell in range(2):
        change = float(p_history[-1, cell, 2] - p_history[0, cell, 2])
        per_cell.append({
            "cell": cell, "total_in": float(totals_in[cell]),
            "total_out": float(totals_out[cell]), "recovery_mass_change": change,
            "recovery_balance_residual": float(change - totals_in[cell] + totals_out[cell]),
        })
    return {"records": records, "per_cell": per_cell, "counts": counts,
            "scope": "Integrated expected entries/exits of each frozen step; no pass/fail gate."}


def continuous_rhs(t, state, W, H, c, input_function):
    """Continuous closed-loop RHS for a separately labelled DOP853 comparison.

    ``state`` is the length-18 concatenation p.ravel(), q.ravel().  At each RHS
    evaluation all feedback uses that current state and input_function(t).
    This is an ODE for probability PLUS memory, not a directional sensitivity
    ODE and not the piecewise old-state-frozen map returned by trajectory.
    No simplex clipping is applied to intermediate integrator stage values.
    """
    state = _array(state, (STATE_SIZE,), "continuous state")
    W = _array(W, (2, 2, 2), "W")
    H = _array(H, (2, 2, 2), "H")
    c = _array(c, (3, 2), "c")
    external_input = _array(input_function(t), (2,), "continuous external input")
    p, q = state[:6].reshape(2, 3), state[6:].reshape(2, 2, 3)
    y, _, _, generators = _field(p, q, W, H, c, external_input)
    dp = np.einsum("ci,cij->cj", p, generators)
    dq = -np.asarray(MEMORY_DECAY)[None, None, :] * q + y[:, :, None]
    return np.concatenate((dp.ravel(), dq.ravel()))
