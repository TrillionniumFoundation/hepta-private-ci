"""Endpoint-conditioned two-cell survival and its five interior derivatives.

Endpoints are logarithmic safety margins divided by sigma_i sqrt(delta_t).
This FP64 reference covers moderate geometry. bridge() returns S and the
derivatives in the order left[0], left[1], right[0], right[1], correlation.
"""

import math
import numpy as np
from scipy.special import digamma, gammaln, iv

BASIS = np.eye(5)


def _polar(margins, rho, offset):
    a, b = margins
    denom = math.sqrt(1-rho*rho)
    x = (a-rho*b)/denom
    y = b
    dx = (BASIS[offset]-rho*BASIS[offset+1])/denom
    dx = dx + ((rho*a-b)/denom**3)*BASIS[4]
    dy = BASIS[offset+1]
    radius = math.hypot(x, y)
    return (radius, math.atan2(y, x), (x*dx+y*dy)/radius,
            (x*dy-y*dx)/radius**2)


def _order_derivative(orders, z, n_terms):
    # Termwise differentiation in the order of the defining Bessel series.
    j = np.arange(n_terms, dtype=float)
    order = orders[:, None]
    loghalf = math.log(z/2)
    powers = (2*j+order)*loghalf-gammaln(j+1)-gammaln(j+order+1)
    return np.sum(np.exp(powers)*(loghalf-digamma(j+order+1)), axis=1)


def _evaluate(left, right, rho, modes, radial_terms):
    r, t, dr, dt = _polar(left, rho, 0)
    s, u, ds, du = _polar(right, rho, 2)
    angle = math.acos(-rho)
    da = BASIS[4]/math.sqrt(1-rho*rho)
    z = r*s
    if not 1e-10 <= z <= 15:
        raise ValueError("FP64 reference supports normalized radius product [1e-10,15]")
    dz = r*ds+s*dr
    v = np.arange(1, modes+1)*math.pi/angle
    dv = -v[:, None]*da/angle
    sin_t, sin_u = np.sin(v*t), np.sin(v*u)
    cos_t, cos_u = np.cos(v*t), np.cos(v*u)
    f = iv(v, z)
    fz = (iv(v-1, z)+iv(v+1, z))/2
    fv = _order_derivative(v, z, radial_terms)
    delta = t-u
    factor = 4*math.pi/angle*math.exp(-z*math.cos(delta))
    value = factor*np.sum(f*sin_t*sin_u)
    gains_z = factor*np.sum(fz*sin_t*sin_u)
    gains_t = factor*np.sum(f*v*cos_t*sin_u)
    gains_u = factor*np.sum(f*v*sin_t*cos_u)
    order_gain = (fv*sin_t*sin_u+f*(t*cos_t*sin_u+u*sin_t*cos_u))
    derivative = (value*(-da/angle-math.cos(delta)*dz
                         + z*math.sin(delta)*(dt-du))
                  + gains_z*dz + gains_t*dt + gains_u*du + factor*(order_gain @ dv))
    return value, derivative


def bridge(left, right, rho):
    left = np.asarray(left, dtype=float)
    right = np.asarray(right, dtype=float)
    if left.shape != (2,) or right.shape != (2,):
        raise ValueError("Expected two endpoint margins on both ends")
    if not np.all(np.isfinite(np.r_[left, right, rho])) or abs(rho) >= 1:
        raise ValueError("Finite inputs and abs(correlation) < 1 are required")
    endpoints = np.r_[left, right]
    if any(endpoints < 0):
        return 0.0, np.zeros(5)
    if any(endpoints == 0):
        raise ValueError("Endpoint exactly on a face: survival is zero; interior derivative only")
    value, grad = _evaluate(left, right, rho, 48, 48)
    finer, grad_finer = _evaluate(left, right, rho, 80, 80)
    if not (abs(value-finer) < 1e-10 and np.max(abs(grad-grad_finer)) < 2e-9):
        raise ArithmeticError("Series refinement failed")
    if not -1e-10 <= finer <= 1+1e-10:
        raise ArithmeticError("Probability outside its admissible range")
    return float(finer), grad_finer


def marginals(left, right):
    left, right = np.array(left), np.array(right)
    return -np.expm1(-2*np.maximum(left, 0)*np.maximum(right, 0))
