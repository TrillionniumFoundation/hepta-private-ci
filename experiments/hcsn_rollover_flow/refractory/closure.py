"""B11. Positive terminal-time moments for a bounded, finite renewal horizon."""
from math import factorial, log
from fractions import Fraction as Q

import numpy as np

from moving.kernel import Moving
from refractory.renew import OMEGA, THETA, T, WIDTH, inverse

LIMIT = 2.
N = 1200
TAU, AMP, D, BETA, K, H, V = THETA
RATIO = Moving(kappa=K*.001).B/60
U0 = inverse(np.array([0.]), TAU, AMP)[0]
M = 1+H*U0*(1+.5*V*U0)
C = H/(M*log(2))


def bounds(p):
    """Rational error bounds conditional on the B07 rate and parameter checks."""
    assert T == 3 and LIMIT == 2 and D == .271 and WIDTH == .56
    assert (TAU, AMP, OMEGA, H, V, BETA, K) == (.54, .12, 2.4, .44, .15, .67, 1.)
    assert RATIO < 1 and 0 < C < 1.8
    bw, d = Q(".67")*Q(".56"), Q(".271")
    assert Q("1.12")/(1-bw) < Q("1.8")
    q = Q(6, 7)
    eA, eF = q**(p+1), q**p*(1+p*(1-q))
    J = Q("1.8")/Q(".712")
    coeff = 2+bw*J*(1+eF)
    gain = sum((coeff*(3-k*d))**k/factorial(k) for k in range(12))
    birth = 2*eF*gain
    if bw*birth >= Q(".2"):
        return eA, eF, None, None
    active = eA+(1+3*bw*J*(1+eA))*3*birth
    return eA, eF, birth, active


class Moments:
    """M_k is a moment of the current active population transported to T."""
    def __init__(self, p):
        self.k = np.arange(p+1)
        self.m = np.zeros(p+1)

    def add(self, time, rate, mass):
        if not (0 <= time <= T and 0 <= rate <= LIMIT and mass >= 0):
            raise ValueError("Outside the finite horizon or rate/mass range")
        c = 1+rate*(T-time)
        self.m += (mass/c)*(rate/(LIMIT*c))**self.k

    def read(self, t):
        s = (LIMIT*(T-t))**self.k
        return self.m@s, LIMIT*(self.m[1:]*self.k[1:])@s[:-1]


def initial(p):
    m = Moments(p)
    x, w = np.polynomial.legendre.leggauss(48)
    for a, b in zip(x, w, strict=True):
        m.add(0., C/(1.5+.5*a), .5*M*b)
    return m


def trajectory(p, frozen=None):
    """Stream the same trapezoidal release rule, optionally freezing its sources."""
    state = initial(p)
    times = np.linspace(0., T, N+1)
    step = T/N
    u = inverse(times, TAU, AMP)
    slope = 1+AMP*OMEGA*np.cos(OMEGA*u)
    result = np.empty((N+1, 6))
    # f and I are retained for delay interpolation and reporting. Late
    # feedback only queries the last max(tau+|a|, d+width) time units.
    f = result[:, 0] if frozen is None else frozen[:, 0]
    I = np.zeros(N+1)
    def past(t):
        if t <= 0:
            return H*(1+V*t), H*t*(1+.5*V*t)
        j = int(t/step)
        assert j+1 < i
        s = t-j*step
        right = f[j]+(s/step)*(f[j+1]-f[j])
        return right, I[j]+s*.5*(f[j]+right)

    previous = None
    for i, t in enumerate(times):
        z = past(t-D)[1]-past(t-D-WIDTH)[1]
        quote = RATIO*(1+BETA*z+.12)
        birth_lag, primitive = past(u[i])
        rate = quote if frozen is None else frozen[i, 5]
        current = t, rate, .5*step*birth_lag/slope[i]
        if i:
            # Endpoints have half weight. The old right endpoint now also
            # serves as the next interval's left endpoint.
            state.add(*previous)
            state.add(*current)
            active, birth = state.read(t)
            result[i, 0] = birth
            I[i] = I[i-1]+.5*step*(f[i-1]+f[i])
        else:
            active, birth = M, H
        previous = current
        result[i] = birth, active, I[i]-primitive, primitive-(M-1), z, quote
    return result
