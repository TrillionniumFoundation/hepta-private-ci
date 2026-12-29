"""Post-hoc analytic specialization of four HCSN ready states for EWMA.

Supply signed evidence v in [-1,1]. Encoder and readout are explicit.
No dense checkpoint, data fit or gradient. The original dense model has no
direct ready readout, so the results describe a separate control, not a patch.
"""
import argparse
import json
import math
from pathlib import Path
import tempfile

import numpy as np

from stem import Q, law, step, word


def inverse(v):
    """Return the physical drive and clock for the requested equilibrium."""
    ready_star = (25 + 3*v)/64
    rate = .5/ready_star
    hit = rate - .5
    drive = .825 - .5*np.log((1-hit)/.375)
    dt = -math.log(.75)/rate
    clock = np.log((dt-.05)/(1-dt))
    return drive, clock


def compile_coefficients(v):
    drive, clock = inverse(v)
    db, g, rb, da, ra = law(drive, clock)
    # The exact ready coefficients are known before quantization. Avoid
    # exp(log(x)) noise at word boundaries. Round ra once, not after each
    # arithmetic operation of the control inversion.
    goal = (25 + 3*v)/256
    residual = float(max(abs(da - .75).max(), abs(ra - goal).max()))
    if residual > 1e-14:
        raise ValueError("inverse outside the specified double precision law")
    coeff = (word(db), word(g), word(rb), np.full(v.shape, 3*Q//4, np.int64),
             np.floor(Q*goal+.5).astype(np.int64))
    return coeff, residual


def run(evidence, *, native=None, initial=None):
    """Use the same Q24 state step as the dense model with an explicit ready tap."""
    values = np.asarray(evidence)
    if (values.ndim != 3 or min(values.shape) == 0 or values.shape[-1] != 4
            or values.dtype.kind not in "fiu" or not np.all(np.isfinite(values))
            or not np.all((values >= -1) & (values <= 1))):
        raise ValueError("expected finite signed [batch,time,4] evidence")
    values = values.astype(np.float64)
    shape = (values.shape[0], 4)
    if initial is None:
        b = np.full(shape, 3*Q//8, np.int64)
        a = np.full(shape, 25*Q//64, np.int64)
    else:
        b, a = initial
        for state in (b, a):
            if (state.dtype != np.int64 or state.shape != shape or
                    state.min() < 0 or state.max() > Q):
                raise ValueError("invalid initial state")
    result = np.empty_like(values)
    peak = 0.
    for t in range(values.shape[1]):
        coeff, residual = compile_coefficients(values[:, t])
        peak = max(peak, residual)
        b, a = step(coeff, b, a) if native is None else native(coeff, b, a, 0, t)
        result[:, t] = (64*a.astype(np.float64)/Q - 25)/3
    return result, (b, a), peak


def qualify(native):
    from program import episodes, knowledge, reference, measure
    x = episodes(41297, 32, 16)
    m, previous, residual = run(x[:, :, :4], native=native)
    outputs = knowledge(x, m)
    same_panel = measure(x, outputs)
    # Signed endpoints, alternating direction, quiet input and a long random tail.
    v = np.random.default_rng(736701).uniform(-1., 1., (8, 4096, 4))
    v[0] = -1.
    v[1] = 1.
    v[2, ::2], v[2, 1::2] = -1., 1.
    v[3] = 0.
    obs, end, peak = run(v, native=native)
    goal = np.zeros_like(obs)
    prior = 0.
    for t in range(v.shape[1]):
        prior = .75*prior + .25*v[:, t]
        goal[:, t] = prior
    err = float(abs(goal-obs).max())
    limit = 256/(3*Q)
    left, state, _ = run(v[:, :107])
    right, after, _ = run(v[:, 107:], initial=state)
    same = np.array_equal(np.concatenate([left, right], axis=1), obs)
    same &= all(np.array_equal(a, b) for a, b in zip(end, after))
    if not same or err > limit or abs(outputs-reference(x)).max() > limit:
        raise ValueError("inverse-memory check failed")
    return {"scope": "separate post-hoc four-lane control, same signed EWMA objective",
            "dense_matrices": 0, "state_scalars_per_stream": 8,
            "current_panel": same_panel, "long_stream": {"shape": list(v.shape),
            "max_abs": err, "mae": float(np.mean(abs(goal-obs))), "q24_error_limit": limit,
            "integer_split_equal": bool(same)}, "fp64_inverse_max_abs": max(residual, peak),
            "native": None if native is None else native.report}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--native", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        if args.native:
            from native import Native
            executable = Native(Path(tmp))
        else:
            executable = None
        print(json.dumps(qualify(executable), indent=2, allow_nan=False))
