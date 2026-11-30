"""Joint event cells for a two-input Brownian dependence mixture."""
import numpy as np
from scipy.special import ndtr, ndtri

def cells(p, q, both):
    return np.stack((1-p-q+both, p-both, q-both, both), axis=-1)

def components(p, q):
    p, q = np.broadcast_arrays(np.asarray(p), np.asarray(q))
    if np.any((p <= 0) | (p >= 1) | (q <= 0) | (q >= 1)):
        raise ValueError("marginal probabilities must be interior")
    a, b = -ndtri(p/2), -ndtri(q/2)
    width = a+b
    k = np.arange(1, 100, 2)
    survival = 4/np.pi*np.sum(np.sin(np.pi*(b/width)[...,None]*k)/k *
                                np.exp(-.5*(np.pi*k/width[...,None])**2), axis=-1)
    reverse = np.maximum(p+q-1, 0)
    reverse = np.clip(p+q-1+survival, reverse, np.minimum(p,q))
    return np.stack((p*q, np.minimum(p,q), reverse), axis=-1)

def gaussian(p, q, rho, nodes=28):
    u, v = ndtri(p), ndtri(q)
    z,w = np.polynomial.legendre.leggauss(nodes)
    r = rho*(1+z)/2
    integrand = np.exp(-(u[...,None]**2 - 2*r*u[...,None]*v[...,None] +
                         v[...,None]**2)/(2*(1-r*r)))/np.sqrt(1-r*r)
    return p*q + rho/(4*np.pi)*(integrand@w)

def hit(a, t):
    return 2*ndtr(-np.asarray(a)/np.sqrt(t))
