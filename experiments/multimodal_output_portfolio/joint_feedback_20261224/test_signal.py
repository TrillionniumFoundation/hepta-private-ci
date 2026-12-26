"""Independent checks for physical Gaussian integration, derivatives, tangents, and the driver."""
import numpy as np
from scipy.integrate import quad
from scipy.special import ndtr
from merton_signal import (D, NOISE, RATES, R, SIGMA, committed, condition, density, local, payoff,
                           quadrature, second)
from resource_opt import require
from signal_bounds import enclosed


def manual(x, u, b):
    y = payoff(x, u, b)
    v = np.sum((b*SIGMA)**2)
    def f(z):
        return density(z)*sum(ndtr(sign*(x+z)/NOISE)*np.exp(-a*(y+z*(R @ b))+.5*a*a*v)/a
                              for sign, a in zip((-1., 1.), RATES))
    return quad(f, -13., 13., epsabs=1.e-12, epsrel=1.e-12)[0]


def driver(rng):
    # Under this physical law dX = dW_0. A fixed terminal amount has zero driver at z=0.
    err = np.zeros(3)
    for i in range(50):
        t, x, y = rng.uniform(.05, 1.99), rng.uniform(-2., 2.), rng.uniform(-1., 2.)
        z = rng.uniform(-1., 1., 5)
        r = np.array(RATES)
        def value(t, x, y):
            p = ndtr(x/np.sqrt(2.-t+NOISE**2))
            return np.array([1.-p, p]) @ (np.exp(-r*y)/r)
        h = 2.e-4
        dt = (value(t+h, x, y)-value(t-h, x, y))/(2.*h)
        dx = (value(t, x+h, y)+value(t, x-h, y)-2.*value(t, x, y))/h**2
        dy = (value(t, x, y+h)-value(t, x, y-h))/(2.*h)
        dyy = (value(t, x, y+h)+value(t, x, y-h)-2.*value(t, x, y))/h**2
        cross = (value(t, x+h, y+h)-value(t, x+h, y-h)
                 -value(t, x-h, y+h)+value(t, x-h, y-h))/(4.*h**2)
        true = local(y, x, t)
        f = -.5*true["risk"]*(z @ z)+true["cross"]*z[0]
        err = np.maximum(err, abs(np.array([dt+.5*dx, .5*dyy*(z @ z)+cross*z[0]-dy*f,
                                           cross/dy-true["cross"]])))
    require(err.max() < 3.e-6, "diffusion driver")
    return err


def run():
    rng = np.random.default_rng(85203)
    err = np.zeros(6)
    for trial in range(20):
        u, v = rng.dirichlet(np.ones(4), 2)
        x = rng.uniform(-4., 4., 27)
        b = rng.dirichlet(np.ones(4), len(x))
        out, gu, gb = condition(x, x, u, b)
        err[0] = max(err[0], abs(out[0]-manual(x[0], u, b[0])))
        trial_b = rng.dirichlet(np.ones(4), len(x))
        new = condition(x, x, v, trial_b)[0]
        plane = out+gu @ (v-u)+np.sum(gb*(trial_b-b), 1)
        require((plane-new).max() < 1.e-10, "convexity")
        for corr in (1., 0.):
            sig = x if corr else rng.standard_normal(len(x))
            a, du, db = condition(x, sig, u, b, corr)
            gu0, gb0 = rng.standard_normal(4), rng.standard_normal(b.shape)
            h = 1.e-5
            def func(t):
                return condition(x, sig, u+t*gu0, b+t*gb0, corr)[0]
            err[1] = max(err[1], abs((func(h)-func(-h))/(2.*h)-du @ gu0-(db*gb0).sum(1)).max())
            opt, value, *_ = second(x, sig, u, corr)
            require((value-a).max() <= 1.e-10, "allocation")
        w = rng.uniform(.0001, .4)
        bounds = enclosed(x, w, u, b)
        for delta in (-w, -.2*w, .6*w, w):
            for i, (data, limits) in enumerate(zip(condition(x+delta, x+delta, u, b), bounds)):
                err[2+i] = max(err[2+i], (limits[0]-data).max(), (data-limits[1]).max())
        z, _, weight = quadrature(60, 1.)
        m = weight @ condition(z, z, u, np.tile(v, (len(z), 1)))[0]
        err[5] = max(err[5], abs(committed(u, v)["loss"]-m))
    require(err.max() < 5.e-8, "conditional formulas")
    print(err, driver(rng))


if __name__ == "__main__":
    run()
