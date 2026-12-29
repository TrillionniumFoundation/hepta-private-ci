"""Alternative CPU real-arithmetic reference with a single degree-19 blend.

Only for the renewal evidence profile (durations .05 to 1). Evaluation in F64
is a numerical test, not a proof about rounding. Never edits any checkpoint.
"""
import math
import numpy as np
from scipy.special import expit

Q = math.exp(-.025)
KD, KT, KG = 2/3, .24, 15/16
P = tuple((-1)**j / math.factorial(j+1) for j in range(20))


def blend(v):
    """Polynomial and derivative evaluated together, no small-gap switch."""
    val, slope = P[-1], 0.
    for a in reversed(P[:-1]):
        slope, val = val + v*slope, a + v*val
    return val, slope


def fields(d):
    """Return c,p,h and their derivatives with respect to drive d."""
    x = .825 - np.asarray(d, dtype=np.float64)
    y = np.maximum(x, 0.)
    z, m, neg = np.exp(-y), -np.expm1(-y), np.exp(np.minimum(x, 0.))**2
    yz = y*z
    c = (m*m*((469/2474)*(2+z)+(2944/11133)*(3+2*z+z*z))
         + (640/3711)*(yz*z**3-m))
    p = (z+3*yz)*z**2
    h = np.where(x >= 0, (.625*z+.5*yz)*z, 1-.375*neg)
    cd = -((1407/2474)*z*m*(1+z)+(9856/11133)*z*m*(1+z+z*z)
           - (2560/3711)*yz*z**3)
    pd = 9*yz*z**2
    hd = np.where(x >= 0, (.75*z+yz)*z, .75*neg)
    return c, p, h, cd, pd, hd


def step(d, clock, previous):
    """Single P19 step and partials at fixed previous state. Supports arrays."""
    b, a = previous
    c, p, h, cd, pd, hd = fields(d)
    sig = expit(np.asarray(clock, dtype=np.float64))
    dt = .05 + .95*sig
    lam = .5+h
    aeq = .5/lam
    beq = (3*c+9*p+4*h*aeq)/16
    db, da = np.exp(-.75*dt), np.exp(-lam*dt)
    phi, dphi = blend((lam-.75)*dt)
    g = (3/16)*h*dt*db*phi
    state = db*b + (1-db)*beq + g*(a-aeq), da*a + (1-da)*aeq

    def partial(dd, ds):
        dh = hd*dd
        dv = dh*dt + (lam-.75)*ds
        dA = -aeq*dh/lam
        dB = ((3*cd+9*pd)*dd+4*(dh*aeq+h*dA))/16
        ddb, dda = -.75*db*ds, -da*(lam*ds+dh*dt)
        dg = (3/16)*((dh*dt+h*ds)*db*phi+h*dt*(ddb*phi+db*dphi*dv))
        return (ddb*(b-beq)+(1-db)*dB+dg*(a-aeq)-g*dA, dda*(a-aeq)+(1-da)*dA)
    return state, (db, da, g), partial(1., 0.), partial(0., .95*sig*(1-sig))


def scan(d, clock, initial, dd=None, dc=None, tangent=None):
    """Sequential states and total JVP, time is first axis in this reference."""
    if d.ndim != 2 or d.shape != clock.shape or min(d.shape) < 1:
        raise ValueError('expected time × width')
    if not np.isfinite(d).all() or not np.isfinite(clock).all():
        raise ValueError('finite preactivations required')
    if len(initial) != 2 or any(v.shape != d.shape[1:] or not ((0 <= v) & (v <= 1)).all()
                               for v in initial):
        raise ValueError('initial state')
    state = initial
    db0, da0 = tangent if tangent is not None else (0., 0.)
    states, diffs = [], []
    for i in range(len(d)):
        state, (db, da, g), (bd, ad), (bt, at) = step(d[i], clock[i], state)
        du = 0. if dd is None else dd[i]
        dv = 0. if dc is None else dc[i]
        db0, da0 = db*db0+g*da0+bd*du+bt*dv, da*da0+ad*du+at*dv
        states.append(state)
        diffs.append((db0, da0))
    return np.asarray(states), np.asarray(diffs)


def normalize(x, dx, eps=1.e-6):
    rms = np.sqrt((x*x).mean(axis=-1, keepdims=True)+eps)
    z = x/rms
    return z, (dx - z*(z*dx).mean(axis=-1, keepdims=True))/rms


def gain(drive, clock, gate, out, rho, eps=1.e-6):
    """Arguments are upper bounds on induced Euclidean operator norms."""
    beta = (KD*drive+KT*clock)/math.sqrt(eps)
    mu = 1+rho*out*KG*gate/math.sqrt(eps)
    nu = 6*rho*out
    return beta, mu, nu


def triangle(gains):
    """B and (I-B)^-1 for the state comparison recurrence."""
    L = len(gains)
    B = np.zeros((L, L))
    for l, (beta, _, _) in enumerate(gains):
        carry = beta
        for j in reversed(range(l)):
            B[l, j] = carry*gains[j][2]
            carry *= gains[j][1]
    H = np.eye(L)
    for i in range(1, L):
        H[i] += B[i, :i] @ H[:i]
    return B, H
