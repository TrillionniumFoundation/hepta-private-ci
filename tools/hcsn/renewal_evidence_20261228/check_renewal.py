"""Check HCSN event dynamics against an independent augmented matrix exponential.

Run with the checkout root on PYTHONPATH. Pure CPU evaluation of the scan,
excluding weight construction, dense transforms, task scoring and model I/O.
"""
import hashlib
import json
import math
from pathlib import Path

import numpy as np
import scipy
from scipy.linalg import expm
from scipy.optimize import brentq
from scipy.special import expit

from tools.hcsn.renewal_evidence_20261228 import runtime


def reference(drive, clock, previous, reset):
    # Use the expanded Erlang expressions and reduced rational coefficients.
    # No expm1/small-gap series or runtime coefficient helper in this path.
    d = .825 - drive.astype(np.float64)
    u = np.maximum(d, 0)
    z = np.exp(-u)
    call = (469 / 2474 * (2 - 3*z + z**3)
            + 2944 / 11133 * (3 - 4*z + z**4)
            + 640 / 3711 * (u*z**4 + z - 1))
    put = (1 + 3*u) * np.exp(-3*u)
    hit = np.where(d >= 0, (.625+.5*u)*np.exp(-2*u), 1-.375*np.exp(2*d))
    dt = .05 + .95 * expit(clock.astype(np.float64))
    generator = np.zeros((*drive.shape, 3, 3), dtype=np.float64)
    generator[..., 0, 0] = -.75
    generator[..., 0, 1] = .75 * hit / 4
    generator[..., 0, 2] = .75 * (3*call + 9*put) / 16
    generator[..., 1, 1] = -(.5 + hit)
    generator[..., 1, 2] = .5
    maps = expm(generator * dt[..., None, None])
    b, a = previous
    state = np.stack([b, a, np.ones_like(b)], axis=-1).astype(np.float64)
    trace = []
    for t in range(drive.shape[1]):
        if reset:
            state[..., :2] = .5
        state = (maps[:, t] @ state[..., None])[..., 0]
        trace.append(6 * (state[..., 0] - .375))
    return np.stack(trace, axis=1), (state[..., 0], state[..., 1])


def error(actual, expected):
    h, (b, a) = actual
    h0, (b0, a0) = expected
    return {name:float(np.max(np.abs(x.astype(np.float64)-y)))
            for name,x,y in (('boundary_trace',h,h0),('boundary',b,b0),('ready',a,a0))}


def main():
    rng = np.random.default_rng(861097)
    drive = rng.uniform(-8, 8, (6, 37, 13)).astype(np.float32)
    clock = rng.uniform(-20, 20, drive.shape).astype(np.float32)
    # When hit = .25 the two decay exponents coincide.
    repeated = .825 - brentq(lambda u:(.625+.5*u)*math.exp(-2*u)-.25, 0., 8.)
    drive[..., :9] = [repeated-1e-5, repeated, repeated+1e-5, .824999, .825, .825001, -.4, .4, 0.]
    clock[:, ::4, :3] = np.array([-20, 0, 20], np.float32)
    prior = rng.random((2, 6, 13)).astype(np.float32)
    prior[:, :4] = np.array([[0,0,1,1],[0,1,0,1]],np.float32)[:, :, None]
    ledger = {}
    for reset in (False, True):
        observed = runtime.scan(drive, clock, prior, reset)
        oracle = reference(drive, clock, prior, reset)
        ledger['reset' if reset else 'recursive'] = error(observed, oracle)
    all_at_once = runtime.scan(drive, clock, prior)
    state = prior
    tr = []
    for start,end in ((0,1),(1,7),(7,31),(31,37)):
        y,state = runtime.scan(drive[:,start:end], clock[:,start:end], state)
        tr.append(y)
    ledger['split'] = error((np.concatenate(tr, axis=1), state), all_at_once)
    result = {
        'scope':'FP32 scan only vs FP64 scipy.linalg.expm, no model loads or training',
        'runtime_sha256':hashlib.sha256(Path(runtime.__file__).read_bytes()).hexdigest(),
        'checker_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'numpy':np.__version__, 'scipy':scipy.__version__,
        'shape':list(drive.shape), 'seed':861097,
        'scalar_channel_steps_per_condition':int(drive.size),
        'repeated_decay_drive':repeated, 'chunk_lengths':[1,6,24,6],
        'max_absolute_errors':ledger,
        'tolerance':5e-5,
        'passed':all(v <= 5e-5 for group in ledger.values() for v in group.values())
    }
    print(json.dumps(result, indent=2, allow_nan=False))
    if not result['passed']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
