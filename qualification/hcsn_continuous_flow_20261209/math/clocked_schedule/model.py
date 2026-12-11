"""The fixed analytic objectives and independent short-switch evaluations."""
from math import acosh, cosh, e, exp, log, pi, sqrt, tanh
from dataclasses import dataclass

import numpy as np
from scipy.integrate import quad

ETA = 1.5/(exp(.5)+.5/e)
D = -log(ETA)
Z = complex(1.9409695228801614, 7.427856749953129)
PROBES = np.array([-1.2, -.9, .1, .35])


def wall(a):
    return 1-acosh(e*cosh(1-a))


def constants(clock):
    low = .254*exp(-1.95)*tanh(.5)
    high = 1.246*exp(-.55)*tanh(.8)
    if clock == 'trigger':
        return ETA*low, high
    if clock == 'release':
        return low, high/ETA
    raise ValueError(clock)


def slow_band(clock, speed):
    _, high = constants(clock)
    obstacle_speed = 8*ETA*speed/(1-ETA)
    radius = high*speed+obstacle_speed
    m0 = .254*exp(-.75)
    if radius >= .1*m0:
        raise ValueError('outside the certified band')
    W = radius/(m0*sqrt(1-exp(-2)))
    if W >= .2 or speed*W >= 1:
        raise ValueError('large strip width')
    occupation = W*W/(2*(1-speed*W))
    bound = ((8+obstacle_speed)*occupation + 4*W*W)/(1-ETA)
    return W, bound


@dataclass(frozen=True)
class Channel:
    label: str
    C: float
    eps: float

    @property
    def fee(self):
        return (1-ETA)*self.C

    def terms(self, x):
        y = -np.log(np.cosh(1-x))
        f = np.exp(y/2)
        g = self.eps*np.exp(Z*y)
        return self.C-f+g.real, -.5*f+(Z*g).real, -.75*f+(Z*(1+Z)*g).real

    def h(self, x):
        u, uy, my = self.terms(x)
        return u+uy-np.tanh(1-x)**2*my

    def frozen(self, x, a):
        b = wall(a)
        q = np.maximum(x, b)
        return self.terms(q)[0]+self.terms(b)[1]*np.cosh(1-q)/cosh(1-b)

    def short_switch(self, clock):
        b = wall(.5)
        M = self.frozen(b, .5)
        immediate = self.fee+ETA*self.frozen(.2, .5)
        T = D/20
        margin = immediate-M-(self.C-M)*(1-exp(-T))
        if clock == 'release':
            return self.frozen(PROBES, .5), None
        if clock != 'trigger' or margin <= 0:
            raise ValueError('short-switch proof not applicable')
        sd = sqrt(2*T)
        def evaluation(x):
            def integral(z):
                y = 1-abs(1-x+sd*z)
                return exp(-z*z/2)*(self.frozen(y, .5)-self.terms(y)[0])/sqrt(2*pi)
            knots = [(x-1+t)/sd for t in (b-1, 0., 1-b)]
            points = [v for v in knots if -11 < v < 11]
            rem = quad(integral, -11., 11., points=points, epsrel=1e-12, epsabs=1e-12)[0]
            return self.terms(x)[0]+exp(-T)*rem
        return np.array([evaluation(x) for x in PROBES]), float(margin)


CHANNELS = (Channel('negative_reward', .25, 0.), Channel('risk', 2., .008))

