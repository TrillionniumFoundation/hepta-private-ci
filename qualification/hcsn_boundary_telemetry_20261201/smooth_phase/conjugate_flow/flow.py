"""Analytic projective QIF flow and a fixed native-price coordinate map.

This is a newly defined conjugate model, not an exact solver for the old
additive-price phase ODE. Prices and their inverse are numerical FP64 operators.
"""

import math
from pathlib import Path
import sys
from time import perf_counter

import numpy as np
from scipy.optimize import brentq

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import scalar

R, ALPHA, BETA = scalar.R, scalar.ALPHA, scalar.BETA
H_R = ALPHA * scalar.A_R + BETA * (scalar.BASE_LOSS - scalar.L_R)


def price_coordinate(x, gradient=False):
    values = scalar.prices_right(x, gradient)
    value = ALPHA * values[0] + BETA * (scalar.BASE_LOSS - values[1])
    return (value, ALPHA * values[2] - BETA * values[3]) if gradient else value


def entire_coefficients(drive, duration, derivatives=True):
    """C,S for exp(h M)=C I+S M, plus analytic derivatives with respect to D."""
    drive = np.asarray(drive, dtype=float)
    shape = drive.shape
    drive = drive.reshape(-1)
    y = drive * duration**2
    root = np.sqrt(np.abs(drive))
    argument = duration * root
    cosine = np.cos(argument)
    sine = duration * np.sinc(argument / np.pi)
    negative = drive < 0
    cosine[negative] = np.cosh(argument[negative])
    sine[negative] = np.sinh(argument[negative])/root[negative]
    # Entire power series through degree six; avoids a removable singularity.
    small = np.abs(y) < 1e-4
    ys = y[small]
    cosine[small] = np.polynomial.polynomial.polyval(ys, [(-1)**k/math.factorial(2*k) for k in range(7)])
    sine[small] = duration*np.polynomial.polynomial.polyval(ys, [(-1)**k/math.factorial(2*k+1) for k in range(7)])
    if not derivatives:
        return cosine.reshape(shape), sine.reshape(shape), None, None
    derivative_sine = np.divide(duration * cosine - sine, 2 * drive,
                                out=np.zeros_like(drive), where=~small)
    derivative_sine[small] = duration**3*np.polynomial.polynomial.polyval(
        ys, [(-1)**k*k/math.factorial(2*k+1) for k in range(1, 7)])
    derivative_cosine = -duration * sine / 2
    return tuple(value.reshape(shape) for value in (cosine, sine, derivative_cosine, derivative_sine))


def phase_state(phase):
    phase = np.asarray(phase, dtype=float)
    return np.stack((np.sin(phase / 2), np.cos(phase / 2)), axis=-1)


def advance(state, drive, duration=0.2, gradient=False):
    """Positive-norm projective normalization; no atan2/reset/count in the flow."""
    p, q = np.moveaxis(np.asarray(state, dtype=float), -1, 0)
    drive = np.asarray(drive, dtype=float)
    c, s, dc, ds = entire_coefficients(drive, duration, derivatives=gradient)
    raw = np.stack((c*p + drive*s*q, -s*p + c*q), axis=-1)
    norm = np.linalg.norm(raw, axis=-1, keepdims=True)
    if np.any(norm == 0) or np.any(~np.isfinite(norm)):
        raise ArithmeticError("Invalid projective normalization in the evaluated domain.")
    result = raw / norm
    if not gradient:
        return result
    derivative = np.stack((dc*p + (s+drive*ds)*q, -ds*p + dc*q), axis=-1)
    derivative = (derivative - result*np.sum(result*derivative, axis=-1, keepdims=True)) / norm
    return result, derivative


def embedding(state, derivative=None):
    p, q = np.moveaxis(np.asarray(state), -1, 0)
    value = np.stack((q*q-p*p, 2*p*q), axis=-1)
    if derivative is None:
        return value
    dp, dq = np.moveaxis(np.asarray(derivative), -1, 0)
    slope = np.stack((2*(q*dq-p*dp), 2*(q*dp+p*dq)), axis=-1)
    return value, slope


def price_embedding(state, inverse, derivative=None):
    """Complete price-deformed closed curve; the canonical-only readout ignores H."""
    p, q = np.moveaxis(np.asarray(state), -1, 0)
    if derivative is None:
        return np.stack((2*p*q, 2*inverse(q*q)/R-2), axis=-1)
    margin, inverse_slope = inverse(q*q, True)
    dp, dq = np.moveaxis(np.asarray(derivative), -1, 0)
    value = np.stack((2*p*q, 2*margin/R-2), axis=-1)
    slope = np.stack((2*(q*dp+p*dq), 4*q*dq*inverse_slope/R), axis=-1)
    return value, slope


def spike_count(state, drive, duration):
    """Diagnostic exact count for a constant drive, excluding t=0 crossings."""
    p, q = map(float, state)
    if drive > 0:
        rate = np.sqrt(drive)
        angle = np.arctan2(p, rate*q)
        return int(np.floor((angle+rate*duration-np.pi/2)/np.pi)
                   - np.floor((angle-np.pi/2)/np.pi))
    if p == 0:
        return 0
    if drive == 0:
        hit_time = q/p
        return int(0 < hit_time <= duration)
    rate = np.sqrt(-drive)
    argument = rate*q/p
    return int(0 < argument < 1 and np.arctanh(argument)/rate <= duration)


class InversePrice:
    """Fixed 1025-knot C1 inverse; construction costs and numerical error matter."""

    def __init__(self, count=1025):
        begin = perf_counter()
        self.grid = np.linspace(0, 1, count)
        self.step = 1/(count-1)
        self.values = np.empty(count)
        self.values[0], self.values[-1] = 0, R
        for index, target in enumerate(self.grid[1:-1], 1):
            self.values[index] = brentq(lambda x: price_coordinate(x)/H_R-target, 0, R,
                                        xtol=1e-14, rtol=1e-14)
        _, slope = price_coordinate(self.values, True)
        self.slopes = H_R / slope
        delta = np.diff(self.values)
        left, right = self.slopes[:-1]*self.step, self.slopes[1:]*self.step
        self.coeff = np.stack((self.values[:-1], left, 3*delta-2*left-right, -2*delta+left+right), axis=-1)
        self.preparation_seconds = perf_counter()-begin

    def __call__(self, coordinate, gradient=False):
        coordinate = np.asarray(coordinate, dtype=float)
        if np.any(coordinate < 0) or np.any(coordinate > 1):
            raise ValueError("Inverse price coordinate must lie in [0,1].")
        position = coordinate/self.step
        index = np.minimum(position.astype(int), len(self.grid)-2)
        t = position-index
        c = self.coeff[index]
        value = ((c[..., 3]*t+c[..., 2])*t+c[..., 1])*t+c[..., 0]
        value = np.where(coordinate == 0, 0., np.where(coordinate == 1, R, value))
        if not gradient:
            return value
        slope = ((3*c[..., 3]*t+2*c[..., 2])*t+c[..., 1])/self.step
        return value, slope


def canonical_rk4(phase, drive, duration=0.2, steps=4):
    phase = np.array(phase, copy=True, dtype=float)
    h = duration/steps
    def field(p):
        return 2*np.sin(p/2)**2+2*drive*np.cos(p/2)**2
    for _ in range(steps):
        k1=field(phase);k2=field(phase+h*k1/2);k3=field(phase+h*k2/2);k4=field(phase+h*k3)
        phase += h*(k1+2*k2+2*k3+k4)/6
    return phase
