"""Rational bounds for the ideal-real six-frame model, with NumPy spot checks.

Use the five pinned sources in old_flow.py. No speech labels or data are used.
"""
import argparse
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from old_flow import FrozenFlow, N, PINS, SEEDS, STEPS, THETA, verify, require


def field_bounds(doc):
    # All stored Chebyshev coefficients denote exact binary64 constants.
    c = [[F(x) for x in column] for column in zip(*doc["chebyshev_coefficients"])]
    ratio = F(1, 2500)/F(doc["liquidity_half"])
    scale = F(doc["state_scale"])
    require(0 < ratio < 1 and scale > F(29, 100), "basis")
    lo = [a[0]-sum(map(abs, a[1:])) for a in c]
    mag = [sum(map(abs, a)) for a in c]
    deriv = [ratio*sum(j*j*abs(x) for j, x in enumerate(a)) for a in c]
    slope_low = ratio*(c[0][1]-sum(j*j*abs(c[0][j]) for j in range(2, 7)))
    slope_high = deriv[0]
    # The j=1 term is linear. For j>=2 use Markov twice.
    curvature = ratio**2*sum(j**4*abs(c[0][j]) for j in range(2, 7))
    require(slope_low >= F(34, 10000) and slope_high <= F(35, 10000)
            and curvature <= F(8, 100000), "transmission derivatives")
    r = F(1, 10)/scale
    sums = {}
    for i, name in ((2, "call"), (33, "loss")):
        value = sum(mag[i+k]*r**k for k in range(31))
        dx = sum((k+2)*mag[i+k]*r**k for k in range(31))
        dz = sum(deriv[i+k]*r**k for k in range(31))
        require(lo[i] > value-mag[i] and 2*lo[i] > dx-2*mag[i], "positive polynomial")
        sums[name] = (value, dx, dz)
    p, px, pz = sums["call"]
    q, qx, qz = sums["loss"]
    require(qx/10 < lo[1] and mag[1] < F(".887"), "risk sign")
    require(1-mag[1]*F("1.1") > F(".02") and
            1-lo[1]+q/100 < F(".2"), "risk range")
    risk_z = F("1.1")*deriv[1]+qz/100
    beta_zz = curvature+2*slope_high
    max_fx = -1+px/800+F("1.62")*mag[1]
    min_fx = -1-p/400-px/800-F("1.4")*slope_high
    max_fz = pz/8000+F("1.62")*risk_z+F(".105")*beta_zz+F(".7")*slope_high
    require(max_fx <= F(".5") and min_fx >= -2 and max_fz <= F(".02"), "margin")
    require(F(".03")*F("1.62")*mag[1] <= F(".045")
            and F(".03")*F("1.62")*risk_z <= F(".002"), "recovery")
    # Identity part of cap, then 6 Newton updates for t=tanh(z).
    require(F("3.4")*F(".025") > F(".001")*7, "cap")
    require(F("3.4")*(1-F(".15")**2) >= F("3.3"), "emission slope")
    factor = F(".08")/(2*F("3.4"))
    err = factor*F(".15")**2
    require(err < F(".001") and F("3.5")/F("3.4") < F("1.05"), "initial guess")
    for _ in range(6):
        require(F("3.5")/F("3.4") + F("3.5")*err*F(".08")*F("1.05")/F("3.4")**2
                <= F("1.05"), "Newton derivative")
        err = factor*err**2
    require(F("1.05")/(1-F(".151")**2) <= F("1.1") and
            F("1.4")*err/(1-F(".151")**2) < F("1e-12"), "received derivative")
    require(max_fz+F("1.1")/8 <= F(".16"), "coupling")
    return dict(beta_t_lower=float(slope_low), beta_t_upper=float(slope_high),
                beta_tt_abs=float(curvature), margin_x_upper=float(max_fx),
                margin_x_lower=float(min_fx), margin_z_abs=float(max_fz),
                newton_t_error_less_than="1e-90" if err < F("1e-90") else "1e-12")


def ssprk(euler, y):
    a = euler(y)
    b = euler(a)
    c = [(3*x+z)/4 for x, z in zip(y, b)]
    d = euler(c)
    e = [(x+2*z)/3 for x, z in zip(y, d)]
    return e, [a, b, c, d, e]


def envelope(n, coefficient, floor):
    a, b, c, d = F(".16"), F(".063"), F(".045"), F(".002")

    def euler(v):
        x, h, z, w = v
        return [x+(coefficient*x+h+a*z+b*w+F(".05"))/128,
                h+(c*x-F(".03")*h+d*z)/128,
                z+(F("1.4")*x-F(".7")*z)/128,
                w+(2*z-F("1.4")*w+floor)/128]

    bound = v = [F(0)]*4
    for _ in range(n):
        v, stages = ssprk(euler, v)
        bound = list(map(max, zip(bound, *stages)))
    return bound


def prove(doc):
    fields = field_bounds(doc)
    state = envelope(96, F(".5"), F("1e-12"))
    require(all(x < F(y) for x, y in zip(state, [".048", ".001", ".021", ".009"])), "box")
    ux, uh, uz, uw = delta = envelope(16, F(2), F(0))
    nonlinear = 2*ux+uh+F(".16")*uz+F(".063")*uw

    def unit(v):
        x, z = v
        return [x+F(1, 128), z+(F("1.4")*x-F(".7")*z)/128]
    u = [F(0)]*2
    for _ in range(16):
        u, _ = ssprk(unit, u)
    gain = u[1]*F("3.4")*F(".05")
    error = u[1]*(F("3.5")*nonlinear+F(".1")*F(".05"))
    require(gain-error > F(".00114") and error/gain < F(".37"), "global contraction")
    return dict(fields=fields, full_stage_deviations=list(map(float, state)),
                comparison_stage_deviations=list(map(float, delta)),
                nonlinear=float(nonlinear), unit_response=float(u[1]), gain=float(gain),
                error=float(error), lower=float(gain-error), contraction=float(error/gain),
                gain_fraction=str(gain))


def spot(seed, gain):
    model = FrozenFlow(seed)
    g = model.flow.graph
    norm = float(abs(g).sum(axis=1).max()*.5)
    residual = float(abs(g.sum(axis=1)).max()*.5)
    require(norm <= .125 and residual < 1e-14, "graph assumptions")
    rng = np.random.default_rng(seed+1)
    drive = rng.uniform(-1, 1, (8, 6, N))
    drive[0] = 1.
    drive[1] = -1.
    drive[2:5] = np.sign(drive[2:5])
    messages, diag = model.transmit(drive)
    require(diag["crossings"] == 0, "numerical crossing")
    # Recover the drive from the messages and known initial state, no teacher states.
    state = np.tile(model.state, (len(drive), 1))
    recovered = []
    for frame in range(6):
        v = np.zeros((len(drive), N))
        for k in range(8):
            s = state
            for _ in range(STEPS):
                s = model.flow.step(s, THETA, drive=.05*v)[0]
            if k != 7:
                v = np.clip(v+(messages[:, frame]-model.emit(s))/gain, -1., 1.)
        state = s
        recovered.append(v)
    err = np.max(abs(drive-np.stack(recovered, axis=1)))
    require(err < 1e-7, "finite inversion")
    return dict(seed=seed, max_abs_row_sum=norm, residual_row_sum=residual,
                max_abs_drive_error=float(err), **diag)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    verify(args.upstream, PINS)
    sys.path.insert(0, str(args.upstream.resolve()))
    table = json.loads((args.upstream/"reference/liquidity_field_table_v1.json").read_text())
    bounds = prove(table)
    results = dict(source_hash=sha256(Path(__file__).read_bytes()).hexdigest(),
                   old_flow_hash=sha256(Path(__file__).with_name("old_flow.py").read_bytes()).hexdigest(),
                   bounds=bounds, probes=[spot(s, bounds["gain"]) for s in SEEDS])
    args.out.write_text(json.dumps(results, indent=2, allow_nan=False)+"\n")
