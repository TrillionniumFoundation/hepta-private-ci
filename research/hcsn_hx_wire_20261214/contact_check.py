"""Independent checks of the fixed-coupon, variable-principal static family.

Run python3 contact_check.py > contact_check.json. Scalar sign inequalities use
integer interval arithmetic. The grids and finite differences are diagnostics.
"""
import os
for var in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[var] = "1"

import json

import numpy as np
from scipy.optimize import brentq

from hx_reference import HX
import hx_crossing as ci


LOW, BASE, HIGH = HX(P=.7), HX(), HX(P=1.3)
ETA, REST, WIDTH = .30, .32, .40
BP = (HIGH.B-LOW.B)/.6
RHO = BP/BASE.B
LAMBDA = ETA*RHO


def sign_checks():
    """Recompute the constants from the paper's killed resolvent."""
    I = ci.I
    discount = ci.exp(-ci.R*ci.m)
    den = 1+ci.kappa+ci.alpha*ci.jR/ci.m

    def terms(P):
        D = (P/ci.m-ci.cR)*discount
        K = (1-ci.tax)*ci.coupon+(P/ci.m-ci.cR)*(1-discount)
        B = (K*ci.kappa/ci.r + D*ci.j0 + ci.cR*ci.jR)/den
        Q = ci.alpha*B/ci.m-ci.cR
        f0 = ci.delta*B-K-D+Q
        ci.check(B.lo > 0 and Q.hi < 0 and f0.hi < 0, "barrier and source")
        ci.check((P-ci.alpha*B).lo > 0, "recovery")
        return B, K/B, D/B

    Bm, km, em = terms(I(7, 10))
    Bp, kp, ep = terms(I(13, 10))
    a, b, c = kp-km, ep-em, ci.cR*(1/Bm-1/Bp)
    lam = (Bp-Bm)/(Bp+Bm)
    shape = (c-b-a)/(ci.r*I(8, 10))
    ci.check(a.lo > 0 and b.lo > 0 and c.lo > 0, "source coefficients")
    ci.check((c-b-a).lo > 0 and (b-c*discount).lo > 0, "single crossing")
    ci.check((c-b-a-(a+b-c*discount)).lo > 0, "absolute source maximum")
    ci.check(shape.hi < 624*ci.S//1000, "positive composite derivative")
    ci.check(lam.lo > 0 and lam.hi < 3*ci.S//10, "inverse range")
    scaled = {"B_minus": Bm, "B_plus": Bp, "lambda": lam, "a": a, "b": b, "c": c,
              "source_at_zero": c-b-a, "negative_source_bound": a+b-c*discount,
              "mixing_slope_loss": shape}
    return dict(denominator=str(ci.S),
                enclosures={k: [str(v.lo), str(v.hi)] for k, v in scaled.items()})


def geometry(x, eta=ETA):
    t = np.tanh((x-REST)/WIDTH)
    p = 1+eta*t
    px = eta*(1-t*t)/WIDTH
    barrier = BASE.B + BP*(p-1)
    ell = x + np.log1p(RHO*(p-1))
    slope = 1 + BP*px/barrier
    return ell, p, px, barrier, slope


def invert(ell, eta=ETA):
    """Monotone bisection independent of the training implementation."""
    ell = np.asarray(ell, dtype=float)
    lo = ell-np.log1p(RHO*eta)
    hi = ell-np.log1p(-RHO*eta)
    for _ in range(55):
        mid = .5*(lo+hi)
        left = geometry(mid, eta)[0] < ell
        lo, hi = np.where(left, mid, lo), np.where(left, hi, mid)
    return .5*(lo+hi)


def family(x, eta=ETA):
    ell, p, px, B, slope = geometry(x, eta)
    w = (p-.7)/.6
    em, emx = LOW._equity(x)
    ep, epx = HIGH._equity(x)
    E = em+w*(ep-em)
    Ex = emx+w*(epx-emx)
    Ep = (ep-em)/.6
    call = E/(B+E)
    call_x = B*Ex/(B+E)**2
    call_p = (B*Ep-BP*E)/(B+E)**2
    f, fx, _ = BASE._terms(np.maximum(x, 0.), 0.)
    panic = f*(2-f)
    panic_x = 2*(1-f)*fx
    t = np.tanh((x-REST)/WIDTH)
    # Rows: x, log(B/B0), call, panic. Subscripts hold ell or eta fixed.
    values = np.stack([x, ell-x, call, panic])
    d_ell = np.stack([1/slope, 1-1/slope, (call_x+px*call_p)/slope, panic_x/slope])
    x_eta = -(BP/B)*t/slope
    d_eta = np.stack([x_eta, -x_eta, call_x*x_eta+call_p*t/slope, panic_x*x_eta])
    return values, d_ell, d_eta


def fresh(ell, eta=ETA):
    """Instantiate a new HX contract. Never interpolate E or channel values."""
    def residual(x):
        return x + np.log(HX(P=1+eta*np.tanh((x-REST)/WIDTH)).B/BASE.B)-ell
    x = brentq(residual, ell-1, ell+1, xtol=2.e-15)
    h = HX(P=1+eta*np.tanh((x-REST)/WIDTH))
    e, f, panic = h.channels(x)
    return np.asarray([x, np.log(h.B/BASE.B), e/(1+e), panic, f], dtype=float)


def direct_checks():
    # Off-contact points on both sides including the rest state.
    x = np.r_[-1., -.4, -.02, .01, .08, .19, REST, .45, .68, 1., 1.9, 2.5]
    ell = geometry(x)[0]
    v, d_ell, d_eta = family(x)
    h = 1.e-5
    def evaluate(l, eta):
        return np.array([fresh(t, eta)[:4] for t in l]).T
    central = (evaluate(ell+h, ETA)-evaluate(ell-h, ETA))/(2*h)
    central_eta = (evaluate(ell, ETA+h)-evaluate(ell, ETA-h))/(2*h)
    diffs = [np.max(abs(v-evaluate(ell, ETA)), axis=1),
             np.max(abs(d_ell-central), axis=1), np.max(abs(d_eta-central_eta), axis=1)]
    ci.check(max(diffs[0]) < 1.e-12, "fresh contracts")
    ci.check(max(diffs[1]) < 1.e-7 and max(diffs[2]) < 1.e-7, "finite differences")
    return dict(rows=["x", "log_boundary_ratio", "call", "panic"],
                max_value_error=diffs[0].tolist(), max_ell_fd_error=diffs[1].tolist(),
                max_eta_fd_error=diffs[2].tolist())


def contact_checks():
    ell, p, px, B, slope = geometry(0.)
    contract = HX(P=p)
    frozen = contract._taylor[0]
    moving = frozen/slope**2
    residual = .5*contract.sigma**2*(frozen-moving)
    step = 1.e-4
    weights = np.array([-25., 48., -36., 16., -3.])/(12*step)
    direct = np.stack([fresh(ell+j*step) for j in range(5)])
    slope_right = weights @ direct
    ci.check(max(abs(slope_right[2:4])) < 1.e-7 and slope_right[4] < 0, "pasting")
    ci.check(residual > 0, "physical-coordinate residual")
    return dict(ell=ell, principal=p, barrier=B, d_ell_dx=slope,
                frozen_Exx=frozen, moving_Ell=moving,
                frozen_pde_residual_on_moving_solution_at_contact=residual,
                right_derivative_ell=dict(call=slope_right[2], panic=slope_right[3],
                                          raw_hit=slope_right[4]))


def experiments():
    x = np.linspace(-2., 3., 25001)
    ell, p, _, B, slope = geometry(x)
    values, dl, _ = family(x)
    call, panic = values[2:]
    def compare(delta):
        i = np.argmax(abs(delta))
        return dict(max_abs=float(abs(delta[i])), signed=float(delta[i]), x=float(x[i]),
                    ell=float(ell[i]), rms=float(np.sqrt(np.mean(delta*delta))))
    def c(h, at):
        e = h.equity(at)
        return e/(h.B+e)
    # Matched geometry, but co-scale coupon and principal. Then call = c(BASE,x).
    w = (p-.7)/.6
    linear_call = (1-w)*c(LOW, x)+w*c(HIGH, x)
    inverse_error = float(np.max(abs(invert(ell)-x)))
    ci.check(inverse_error < 1.e-12, "coordinate round trip")
    ci.check(np.all(dl[2, x>0] > 0), "sampled shape derivative")
    ci.check(np.max(abs(call-c(BASE, x))) > 1.e-3, "shape ablation")
    ci.check(np.argmax(abs(c(HIGH, x)-c(LOW, x))) > 0, "endpoint gap")
    # Fresh co-scaled contracts with precisely the same barrier as the new model.
    common_mode = []
    for q in np.linspace(.7, 1.3, 31):
        fixed = HX(P=q)
        scale = fixed.B/BASE.B
        tied = HX(P=scale, C=BASE.C*scale)
        common_mode.append([abs(tied.B-fixed.B), np.max(abs(c(tied, x)-c(BASE, x)))])
    parity = np.max(common_mode, axis=0)
    ci.check(max(parity) < 1.e-12, "scale invariance")
    return dict(grid=dict(points=len(x), x_limits=[-2., 3.]),
                inverse_max_error=inverse_error,
                matched_barrier_max_error=parity[0], homogeneous_call_max_error=parity[1],
                endpoint_high_minus_low=compare(c(HIGH, x)-c(LOW, x)),
                full_minus_same_boundary_homogeneous_call=compare(call-c(BASE, x)),
                full_minus_naive_interpolation_call=compare(call-linear_call),
                full_minus_static_boundary_call=compare(call-c(BASE, ell)),
                full_minus_static_boundary_panic=compare(panic-BASE.channels(ell)[2]),
                rest_call_d_ell=family(REST)[1][2], static_call_d_ell=BASE.channels_dx(REST)[0]/
                (1+BASE.channels(REST)[0])**2)


if __name__ == "__main__":
    max_log_slope = 2*LAMBDA/(WIDTH*(1+np.sqrt(1-LAMBDA**2)))
    print(json.dumps(dict(base_B=BASE.B, B_P=BP, lambda_=LAMBDA, max_log_slope=max_log_slope,
                          min_inverse_slope=1/(1+max_log_slope), signs=sign_checks(),
                          derivatives=direct_checks(), contact=contact_checks(), ablations=experiments()),
                     indent=2, allow_nan=False))
