#!/usr/bin/env python3
"""Independent 80-digit HX margin map and Cauchy-contour derivatives.

This source imports neither the candidate nor the prior HX numerical kernel.
It computes Gaussian moments directly, uses an independently reconstructed
boundary numerator, and differentiates the full complex function by Cauchy
coefficients. It is a numerical oracle, not an interval proof.
"""
from functools import lru_cache
import mpmath as mp


def exact_float(x):
    """Treat the API's actual binary float as the exact reference input."""
    return mp.mpf(float(x))


def _phi(z):
    return mp.exp(-z*z/2) / mp.sqrt(2*mp.pi)


def _Phi(z):
    return mp.erfc(-z/mp.sqrt(2))/2


def _gaussian_integral(k, c, h):
    if k == 0:
        return c * _Phi(c/h) + h * _phi(c/h)
    return (_Phi(c/h) - mp.exp(-k*c+(k*h)**2/2)*_Phi(c/h-k*h))/k


@lru_cache(maxsize=8)
def _contour_units(dps, nodes):
    with mp.workdps(dps):
        return tuple(mp.exp(2*mp.pi*mp.j*j/nodes) for j in range(nodes))


class Oracle:
    def __init__(self, shape, epsilon, dps=80):
        self.dps = int(dps)
        with mp.workdps(self.dps):
            s = {k: exact_float(v) for k, v in shape.items() if k != "name"}
            r, delta, sigma = s["r"], s["delta"], s["sigma"]
            m, tax, ell = s["maturity"], s["tax"], s["liquidity"]
            q = r + ell
            nu = r-delta-sigma*sigma/2
            dr = mp.sqrt(nu*nu+2*r*sigma*sigma)
            dq = mp.sqrt(nu*nu+2*q*sigma*sigma)
            eta, gamma = (dr-nu)/(sigma*sigma), (dr+nu)/(sigma*sigma)
            hh = sigma*mp.sqrt(m)
            fi = (_gaussian_integral(eta, -nu*m, hh)
                  + _gaussian_integral(gamma, nu*m, hh))
            # dq is the unnormalized square root, not dq/sigma^2.
            gi = (_gaussian_integral(-2*ell/(dr+dq), -dq*m, hh)
                  + _gaussian_integral((dr+dq)/(sigma*sigma), dq*m, hh))
            j = (1-mp.exp(-q*m))/eta + mp.exp(-q*m)*fi
            a0 = delta/(eta-1)
            nc = (1-tax)/eta + (gi-j)/(m*q)
            eps = exact_float(epsilon)
            t = mp.sqrt(nc*nc+eps*eps)
            # Deliberately use the original unsimplified pair at 80 digits.
            u, v = (t-nc)/2, (t+nc)/2
            chi, beta = mp.sqrt(1+nc*nc)/1024, mp.mpf(1023)/1024
            self.f = dict(m=m, q=q, eta=eta, gamma=gamma, I_F=fi, I_G=gi,
                          J=j, A0=a0, n_C=nc, epsilon=eps, chi=chi, beta=beta, u=u, v=v)

    def _evaluate(self, coords, internal=False):
        C, zeta, z_alpha = coords
        f = self.f
        P = f["m"] * (zeta+C*(f["u"]+f["chi"])) / f["J"]
        # Reconstruct through the original financially parameterized numerator.
        N = (P/f["m"])*f["J"] + C*f["n_C"]
        p, g = P/f["m"], C/(f["m"]*f["q"])
        mh = p*g/(p+g)
        K = f["m"]*f["A0"]
        H = K*mh
        lam = 1/(1+mp.exp(-z_alpha))
        alpha = f["beta"]*lam*H/(N+H)
        b = N/(f["A0"]+alpha*f["I_G"]/f["m"])
        R = alpha*b/f["m"]
        vals = (P, alpha, b, R)
        if internal:
            return vals, dict(N=N, p=p, g=g, M_h=mh, H=H, sigmoid=lam,
                              chain=(R, alpha*N/K, f["beta"]*mh*N/(N+H),
                                     f["beta"]*mh, f["beta"]*min(p, g), min(p, g)))
        return vals

    def values(self, coords):
        with mp.workdps(self.dps):
            return self._evaluate(tuple(exact_float(x) for x in coords), internal=True)

    def derivative(self, coords, direction, radius, nodes):
        """All four directional derivatives using a discrete Cauchy integral."""
        with mp.workdps(self.dps):
            x = tuple(exact_float(a) for a in coords)
            v = tuple(exact_float(a) for a in direction)
            rr = mp.mpf(radius)
            sums = [[], [], [], []]
            for unit in _contour_units(self.dps, int(nodes)):
                xx = tuple(a + rr*unit*d for a, d in zip(x, v))
                outputs = self._evaluate(xx)
                for i, value in enumerate(outputs):
                    sums[i].append(value/unit)
            return tuple(mp.fsum(row)/(nodes*rr) for row in sums)
