"""Finite HIA channel and normalization checks independent of checkpoint replay."""
import ctypes as ct
from hashlib import sha256
import json
import math
from pathlib import Path
import tempfile

import numpy as np

from tools.hcsn.renewal_evidence_20261228.qualify_hia import require, Q
from tools.hcsn.renewal_evidence_20261228 import runtime
if __package__:
    from .native_fields import Fields, H, F
else:
    from native_fields import Fields, H, F


def reference(d, clock, gate):
    # Recompute explicit field definitions with real exp/expm1, not a polynomial.
    r = .825-d
    y = np.maximum(0., r)
    z = np.exp(-y)
    gap = -np.expm1(-y)
    call = np.clip(gap**2*((469/2474)*(2+z)+(2944/11133)*(3+2*z+z*z))
                   + (640/3711)*(y*z**4-gap), 0., 1.)
    put = (1+3*y)*np.exp(-3*y)
    hit = np.where(r >= 0, (.625+.5*y)*np.exp(-2*y), 1-.375*np.exp(2*r))
    dt = .05+.95/(1+np.exp(-clock))
    v = (hit-.25)*dt
    phi = np.divide(-np.expm1(-v), v, out=np.ones_like(v), where=v != 0)
    return np.column_stack((*runtime.coefficients(d, clock), 1/(1+np.exp(-gate)),
                            call, put, hit, np.exp(-abs(r)), dt, phi))


def check(core):
    rng = np.random.default_rng(2829)
    # Locate Hit=1/4 (equal decay rates) using an independent real-valued bracket.
    left, right = -4., .825
    for _ in range(70):
        mid = (left+right)/2
        y = .825-mid
        if (.625+.5*y)*math.exp(-2*y) < .25:
            left = mid
        else:
            right = mid
    special = np.array([-4., 4., left, right, .825, .825-1/F, .825+1/F, 0.])
    d = np.concatenate((np.linspace(-4, 4, 4097), rng.uniform(-4, 4, 4096),
                        np.repeat(special, 5)))
    c = np.concatenate((np.linspace(16, -16, 4097), rng.uniform(-16, 16, 4096),
                        np.tile([-16., -1/F, 0., 1/F, 16.], len(special))))
    g = np.concatenate((np.linspace(-16, 16, 4097), rng.uniform(-16, 16, 4096), -c[-40:]))
    raw = core.channels(d, c, g)
    errors = np.max(abs(raw / np.array([Q]*5+[F]*7)-reference(d, c, g)), axis=0)
    require(errors.max() < 3e-7, "channel accuracy")
    require(np.max(raw[:, 0]+raw[:, 1]+raw[:, 2]) <= Q
            and np.max(raw[:, 3]+raw[:, 4]) <= Q
            and np.max(raw[:, 0]+raw[:, 1]) <= 122*Q//125
            and np.max(raw[:, 3]) <= 122*Q//125, "renewal bounds")
    coefficient_names = "db cross rb da ra sigmoid call put hit decay dt phi".split()
    exp_fn = core.fields.expneg29
    exp_fn.argtypes, exp_fn.restype = [ct.c_int64], ct.c_int64
    args = np.linspace(0, 16, 4097)
    exp_error = max(abs(exp_fn(round(F*t))/F-math.exp(-t)) for t in args)
    require(exp_error < 1e-7, "exp(-x)")
    phi_fn = core.fields.phi29
    phi_fn.argtypes, phi_fn.restype = [ct.c_int64], ct.c_int64
    require(phi_fn(0) == F, "phi contact limit")
    root_fn = core.layers.isqrt54
    root_fn.argtypes, root_fn.restype = [ct.c_int64], ct.c_int64
    roots = [0, 1, 2, 3, H*H-1, H*H, H*H+1, (16*H)**2 + 18014398509]
    roots += rng.integers(0, (16*H)**2, 1024).tolist()
    require(all(root_fn(v) == math.isqrt(v) for v in roots), "integer root")
    cases = [np.zeros(32), np.full(4096, 16.), np.full(4096, -16.),
             np.linspace(-16, 16, 2560), np.array([1e-11, -1e-9, 1e-5])]
    for k in (64, 1024, 2048, 2560, 4096):
        for scale in (1., 1e-3, 1e-5):
            cases.append(rng.uniform(-scale, scale, k))
        sparse = np.zeros(k)
        sparse[-1] = .04
        cases.append(sparse)
    rms_max = rms_ratio = 0.
    for a in cases:
        expected = a/np.sqrt(np.mean(a*a)+1e-6)
        rms_error = np.abs(core.rms(a)-expected)
        rms_max = max(rms_max, float(np.max(rms_error)))
        rms_ratio = max(rms_ratio, float(np.max(rms_error / (1+np.abs(expected)))))
    require(rms_ratio < 1e-5, "scaled RMS accuracy")
    b = rng.integers(0, Q+1, 4096)
    s = rng.integers(0, F+1, 4096)
    b[:3], s[:3] = [0, Q, 0], [0, F, F]
    mixed = core.mix(b, s)
    mix_error = float(np.max(abs(mixed - 6*(b/Q-.375)*(s/F))))
    require(mix_error <= 1/F, "gate accuracy")
    a, delta = rng.uniform(-16, 16, (2, 4096))
    res_error = max(float(np.max(abs(core.residual(a, delta, k)-a-k*delta)))
                    for k in (1., 1/math.sqrt(24), 1/math.sqrt(30), 1/math.sqrt(38)))
    require(res_error < 1e-7, "residual accuracy")
    z = np.zeros(1)
    tests = [(core.channels, (z+4.1, z, z)), (core.channels, (z, z-17, z)),
             (core.channels, (z, z, z+17)), (core.channels, (z, z, z*np.nan)),
             (core.channels, (z, z[:0], z)), (core.channels, (d.repeat(2), c.repeat(2), g.repeat(2))),
             (core.rms, (z[:0],)), (core.rms, (z+17,)), (core.rms, (np.zeros(4097),)),
             (core.mix, (b*0-1, s)), (core.mix, (b, s*0+F+1)),
             (core.residual, (z, z, 0.)), (core.residual, (z, z+17, .5))]
    for fn, values in tests:
        try:
            fn(*values)
        except ValueError:
            continue
        raise ValueError("negative case admitted")
    return dict(channels=len(d), repeated_decay_drive=left, phi_zero_exact=True,
                channel_max_abs=dict(zip(coefficient_names, errors.tolist())),
                exp_grid=len(args), exp_max_abs=exp_error, exact_integer_roots=len(roots),
                rms_vectors=len(cases), rms_max_abs=rms_max, rms_max_abs_over_one_plus_abs=rms_ratio,
                mixing_lanes=len(b), mixing_max_abs=mix_error, residual_lanes=4*len(a),
                residual_max_abs=res_error, host_negative_cases=len(tests))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        fields = Fields(tmp)
        print(json.dumps(dict(scope="CPU finite numerical domains, no checkpoints",
            checker_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
            numpy=np.__version__, builds=fields.reports, results=check(fields)), indent=2, allow_nan=False))
