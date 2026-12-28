"""Continuous autonomous HX oscillator and linearized discrete-map checks.

This script integrates the closed forms directly, without the encoder's
interpolation table. See HX_DERIVATION.md for the orbit and crossing proofs.
"""
import json
import numpy as np
from scipy.integrate import solve_ivp
from scipy.optimize import minimize_scalar

from hx_reference import HX


MODEL = HX()
D = .32
CALL = .8
EPS = .4
STEP = .38


def forces(x):
    e, _, p = MODEL.channels(x)
    return e / (1 + e), p


C0, P0 = forces(D)


def local_analysis():
    """Evaluate derivatives at the fixed point, in log-margin coordinates."""
    h = MODEL
    e, f, _ = h.channels(D)
    ex, fx, px = h.channels_dx(D)
    cx = ex / (1 + e)**2
    lx = 1 + CALL * cx
    gain = (lx + EPS) / -px
    src = h.delta*h.B*np.exp(D) - (1-h.tax)*h.C + h.bond(D) - h.p
    srcx = h.delta*h.B*np.exp(D) - h.D*fx + h.Q*h._terms(D, h.R)[1]
    exx = 2*(h.r*e - h.sigma**2*h.a*ex - src/h.B) / h.sigma**2
    exxx = 2*(h.r*ex - h.sigma**2*h.a*exx - srcx/h.B) / h.sigma**2
    cxx = exx/(1+e)**2 - 2*ex**2/(1+e)**3
    cxxx = exxx/(1+e)**2 - 6*ex*exx/(1+e)**3 + 6*ex**3/(1+e)**4
    phi = np.exp(-.5*(D/h.s + h.a*h.s)**2) / np.sqrt(2*np.pi)
    fxx = 2*D*phi/h.s**3 - 2*h.a*fx
    fxxx = 2*phi/h.s**3*(1 - D*(h.a + D/h.s**2)) - 2*h.a*fxx
    pxx = 2*(1-f)*fxx - 2*fx**2
    pxxx = 2*(1-f)*fxxx - 6*fx*fxx
    lxx, lxxx = CALL*cxx, CALL*cxxx
    dx, dxx = lxx + gain*pxx, lxxx + gain*pxxx
    lyapunov = (dx*lxx/lx - dxx)/16
    if not (-1.61 < lyapunov < -1.59 and 1.34 < gain < 1.35):
        raise AssertionError("unexpected Hopf coefficients")
    return dict(Lx=lx, Px=px, Damping_x=dx, Damping_xx=dxx,
                continuous_critical_gain=gain, first_lyapunov=lyapunov,
                euler_critical_gain=(lx+EPS-STEP*EPS*lx) / -px)


def crossing_bounds():
    """Constants used in the sufficient crossing argument for the default model."""
    h = MODEL
    z = h._z(h.r)
    src = h.delta*h.B*np.exp(D) - (1-h.tax)*h.C + h.bond(D) - h.p
    c = -src/(h.sigma**2 * h.B)
    slope_bound = h._taylor[0]/h.B * np.exp(-h.a*D)*np.sinh(z*D)/z / (1+c*D**2)**2
    M = 1 + CALL*slope_bound
    phid = np.exp(-.5*(D/h.s+h.a*h.s)**2) / np.sqrt(2*np.pi)
    u = 2*phid/h.s - 2*abs(h.a)
    v = 2*D*phid/h.s**3
    w = 2*D/(np.sqrt(2*np.pi)*h.s)
    pbar = (1-P0)/D
    if not (3*c*D**2 < 1 and u > 0 and u*u > w*v and M < 2.12 and pbar > .90):
        raise AssertionError("crossing bound preconditions")
    return dict(M=M, c=c, negative_Pxx_lower=2*(u*u-w*v), panic_secant_lower=pbar,
                sufficient_gain_strict=(np.sqrt(M)+np.sqrt(EPS))**2/pbar)


def trajectory(gain, horizon, rtol=1.e-9):
    """Continuous, unforced dynamics. RHS evaluations use the exact HX reference."""
    def rhs(t, state):
        x, a = state
        call, panic = forces(x)
        run = gain * (panic-P0)
        return D-x-CALL*(call-C0)-run+a, EPS*(run-a)

    def section(t, state):
        return state[0]-D

    def down(t, state):
        return state[0]

    def up(t, state):
        return state[0]

    section.direction = down.direction = -1
    up.direction = 1
    sol = solve_ivp(rhs, (0, horizon), [D+.03, 0.], method="DOP853",
                    events=(section, down, up), dense_output=True,
                    rtol=rtol, atol=rtol*.01, max_step=.5)
    if not sol.success:
        raise RuntimeError(sol.message)
    sec, fall, rise = sol.t_events
    out = dict(gain=gain, horizon=horizon, n_down=int(fall.size), n_up=int(rise.size),
               terminal_dist=float(np.linalg.norm(sol.y[:, -1] - [D, 0.])))
    if gain == .65:
        if fall.size or out["terminal_dist"] > 1e-7:
            raise AssertionError("expected decay")
        return out
    if len(sec) < 4:
        raise AssertionError("too few returns")
    a, b = sec[-2:]
    period = b-a
    mismatch = abs(sol.y_events[0][-2, 1] - sol.y_events[0][-1, 1])
    times = np.linspace(a, b, 301)
    x = sol.sol(times)[0]

    def extremum(sign):
        j = np.argmin(x*sign)
        result = minimize_scalar(lambda t: sign*sol.sol(t)[0],
                                 bounds=(times[j-1], times[j+1]), method="bounded")
        return sign * result.fun

    lo, hi = extremum(1), extremum(-1)
    out.update(last_period=period, period_change=abs(period - (a - sec[-3])),
               return_error=mismatch, last_min=lo, last_max=hi)
    if mismatch > 1e-5 or out["period_change"] > 1e-5:
        raise AssertionError("last section returns did not agree")
    if gain >= 1.8 and not (lo < 0 < D < hi and fall.size and rise.size):
        raise AssertionError("expected bidirectional boundary crossings")
    if gain == 1.45 and (lo <= 0 or fall.size):
        raise AssertionError("expected subthreshold oscillation")
    return out


def checks():
    return dict(local=local_analysis(), crossing_bounds=crossing_bounds(),
                orbits=[trajectory(g, t) for g, t in [(.65, 45), (1.45, 180), (1.8, 85), (5., 100)]])


if __name__ == "__main__":
    print(json.dumps(checks(), indent=2, sort_keys=True))
