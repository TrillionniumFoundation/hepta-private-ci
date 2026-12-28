"""Continuous renewal and weak full-history tangent, on a release-time grid."""
from math import log
import numpy as np

from moving.kernel import Moving

T, OMEGA, WIDTH = 3., 2.4, .56
PARAMS = "tau amplitude delay feedback kappa_x1000 birth_level birth_slope".split()
THETA = np.array([.54, .12, .271, .67, 1., .44, .15])
OBS = "birth active waiting released feedback_mass quote_over_60".split()


def inverse(t, tau, a):
    if not (tau > abs(a) and abs(a*OMEGA) < 1):
        raise ValueError("Release requires strictly positive wait and a positive slope floor")
    lo, hi = t-tau-abs(a), t-tau+abs(a)
    for _ in range(55):
        s = (lo+hi)/2
        left = s+tau+a*np.sin(OMEGA*s) < t
        lo, hi = np.where(left, s, lo), np.where(left, hi, s)
    return (lo+hi)/2


def solve(p=THETA, n=600, tangent=True, omit=None):
    """Return observables at all times and their partials in PARAMS order.

    The tangent uses integration by parts in continuous time. It does not
    differentiate the sampled interpolation weights of the primal solver.
    """
    tau, a, delay, beta, k, h, v = p
    t = np.linspace(0, T, n+1)
    dt = T/n
    u = inverse(t, tau, a)
    slope = 1+a*OMEGA*np.cos(OMEGA*u)
    if not (min(delay, tau-abs(a)) > dt and delay+WIDTH < 1 and u[0] > -1
            and h > 0 and abs(v) < 1 and beta >= 0):
        raise ValueError("Invalid history, feedback or resolution for the positive lags")
    dim = len(p) if tangent else 0
    et, ea, ed, eb, ek, eh, ev = np.eye(len(p), dim)
    du = -(et+np.sin(OMEGA*u[:, None])*ea)/slope[:, None]
    if omit == "limits":
        du[:] = 0.
    k *= .001
    kernel = Moving(kappa=k)
    B, dB = kernel.B, kernel.dB*.001*ek
    # The primitive I(s) = integral from 0 to s is signed for s < 0.
    f, I, j, lam, lt = np.zeros((5, n+1))
    df, dI, dc, dl = np.zeros((4, n+1, dim))
    out = np.zeros((n+1, len(OBS)))
    grad = np.zeros((*out.shape, dim))

    def history(s):
        if s <= 0:
            primitive = h*s*(1+.5*v*s)
            return h*(1+v*s), primitive, eh*s*(1+.5*v*s)+ev*(.5*h*s*s)
        # Integrate the piecewise linear interpolant, not a delayed nearest bin.
        q = int(s/dt)
        assert q+1 <= i-1
        r = (s-q*dt)/dt
        return ((1-r)*f[q]+r*f[q+1],
                I[q]+(s-q*dt)*((1-.5*r)*f[q]+.5*r*f[q+1]),
                dI[q]+(s-q*dt)*((1-.5*r)*df[q]+.5*r*df[q+1]))

    fu, iu, diu = history(u[0])
    m = 1+iu
    if m <= 0:
        raise ValueError("Initial waiting mass exhausts the population")
    dm = diu+fu*du[0]
    # Uniform pre-existing active exposure in [0,1]. Conditional survival
    # (1+x)/(1+x+lambda0*t) matches the prescribed initial birth rate.
    r = h/(m*log(2))
    dr = r*(eh/h-dm/m)
    z = r*t
    l = np.log1p(1/(1+z))
    b = 1/((1+z)*(2+z))
    w = l-z*b
    wp = -2*b+z*(3+2*z)*b*b
    a0, f0 = m*(1-z*l), m*r*w
    da0 = (1-z*l)[:, None]*dm-(m*t*w)[:, None]*dr
    df0 = (r*w)[:, None]*dm+(m*(w+z*wp))[:, None]*dr

    for i, now in enumerate(t):
        f1, i1, di1 = history(now-delay)
        f2, i2, di2 = history(now-delay-WIDTH)
        Z, speed = i1-i2, f1-f2
        dZ = di1-di2-speed*ed
        if omit == "delay":
            dZ = di1-di2
        if omit == "feedback":
            dZ = -speed*ed
        y = 1+beta*Z+k*120
        lam[i] = B*y/60
        dl[i] = (dB*y+B*(eb*Z+beta*dZ+.12*ek))/60
        lt[i] = B*beta*speed/60
        fs, Is, dIs = history(u[i])
        j[i] = fs/slope[i]
        dc[i] = dIs+fs*du[i]-dm
        if i:
            sl = slice(None, i+1)
            age, rate = now-t[sl], lam[sl]
            S = 1/(1+age*rate)
            K = rate*S*S
            weight = np.full(i+1, dt)
            weight[[0, -1]] *= .5
            mass = weight*j[sl]
            f[i], active = f0[i]+mass@K, a0[i]+mass@S
            if tangent:
                # d/d(release time) includes the time dependence of the quote.
                Ks = (1-age*rate)*S**3
                Ss = -age*S*S
                Kr = 2*rate**2*S**3+Ks*lt[sl]
                Sr = K+Ss*lt[sl]
                df[i] = df0[i]+dc[i]*rate[-1]+(mass*Ks)@dl[sl]
                da = da0[i]+dc[i]+(mass*Ss)@dl[sl]
                if omit != "history":
                    df[i] -= (weight*Kr)@dc[sl]
                    da -= (weight*Sr)@dc[sl]
            I[i] = I[i-1]+dt*.5*(f[i-1]+f[i])
            dI[i] = dI[i-1]+dt*.5*(df[i-1]+df[i])
        else:
            f[0], df[0], active, da = f0[0], df0[0], a0[0], da0[0]
        out[i] = f[i], active, I[i]-Is, Is-iu, Z, lam[i]
        if tangent:
            grad[i] = df[i], da, dI[i]-dIs-fs*du[i], dc[i], dZ, dl[i]
    return out, grad
