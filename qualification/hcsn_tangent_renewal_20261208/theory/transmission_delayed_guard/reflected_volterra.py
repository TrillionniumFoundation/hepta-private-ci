"""Linear moving-absorber flux, with reflection at a fixed upper endpoint.

This module implements the explicit kernel and a small product-integration
check of THEORY.md. It is not a finite-dimensional replacement for the
population, a trained model, or a certified general-purpose PDE integrator.
The numerical example uses a prescribed boundary, a fixed absolute reset
source, and the initial stationary density for that reset source.
"""
from dataclasses import dataclass

import numpy as np
from scipy.special import erfc, ndtr


@dataclass(frozen=True)
class Parameters:
    diffusion: float = 1.
    upper: float = 1.
    reset: float = .9
    refractory: float = 1.755
    initial_boundary: float = -.7

    def validate(self):
        values = [self.diffusion, self.upper, self.reset, self.refractory,
                  self.initial_boundary]
        if not np.all(np.isfinite(values)):
            raise ValueError('Parameters must be finite.')
        if self.diffusion <= 0 or self.refractory <= 0:
            raise ValueError('Diffusion and refractory time must be positive.')
        if not self.initial_boundary < self.reset < self.upper:
            raise ValueError('Require initial boundary < reset < upper endpoint.')

    @property
    def rate(self):
        self.validate()
        Z = self.upper - self.initial_boundary
        A = self.upper - self.reset
        return 1 / (self.refractory + (Z*Z-A*A)/(2*self.diffusion))


def gaussian(time, distance, diffusion):
    time, distance = np.broadcast_arrays(np.asarray(time, dtype=float),
                                         np.asarray(distance, dtype=float))
    if (not np.all(np.isfinite(time)) or not np.all(np.isfinite(distance))
            or np.any(time <= 0) or not np.isfinite(diffusion) or diffusion <= 0):
        raise ValueError('Finite positive time/diffusion and finite distance required.')
    return np.exp(-distance*distance/(4*diffusion*time))/np.sqrt(4*np.pi*diffusion*time)


def weighted_kernel(time, source_time, boundary, source_boundary, diffusion, upper):
    """sqrt(t-s) K(t,s), for strictly past source times; THEORY equation D8."""
    interval = np.asarray(time)-np.asarray(source_time)
    difference = np.asarray(boundary)-np.asarray(source_boundary)
    image = np.asarray(boundary)+np.asarray(source_boundary)-2*upper
    if np.any(np.asarray(boundary) >= upper) or np.any(np.asarray(source_boundary) >= upper):
        raise ValueError('The absorbing boundary must remain below the reflecting endpoint.')
    kernel = ((difference/interval)*gaussian(interval, difference, diffusion)
              +(image/interval)*gaussian(interval, image, diffusion))
    return np.sqrt(interval)*kernel


def stationary_initial_forcing(time, boundary, p):
    """g=2D A_y for a stationary hat-shaped initial law and constant source F.

    The physical source strength is F=p.rate. The prescribed boundary may
    subsequently move. This is the *known* part of the Volterra equation, not
    its complete flux. At time zero the compatible derivative is F.
    """
    p.validate()
    time, boundary = np.broadcast_arrays(np.asarray(time, dtype=float),
                                         np.asarray(boundary, dtype=float))
    if (not np.all(np.isfinite(time)) or not np.all(np.isfinite(boundary))
            or np.any(time < 0) or np.any(boundary >= p.reset)):
        raise ValueError('Admit nonnegative finite times and boundaries below reset.')
    answer = np.empty_like(time)
    zero = time == 0
    if np.any(zero & (boundary != p.initial_boundary)):
        raise ValueError('Time-zero boundary must equal the declared initial boundary.')
    answer[zero] = p.rate
    positive = ~zero
    t = time[positive]; b = boundary[positive]
    sigma = np.sqrt(2*p.diffusion*t)
    initial = 2*p.rate*(
        ndtr((p.reset-b)/sigma)-ndtr((p.initial_boundary-b)/sigma)
        -ndtr((2*p.upper-p.initial_boundary-b)/sigma)
        +ndtr((2*p.upper-p.reset-b)/sigma))
    source = p.rate*(erfc((p.reset-b)/np.sqrt(4*p.diffusion*t))
                     +erfc((2*p.upper-p.reset-b)/np.sqrt(4*p.diffusion*t)))
    answer[positive] = initial+source
    return answer


def solve_prescribed_boundary(times, boundary_function, derivative_function, p):
    """Piecewise-linear product integration of the weak Volterra singularity.

    Interpolate sqrt(t-s)K(t,s)J(s), integrate the remaining 1/sqrt(t-s)
    factor exactly, and solve the scalar collocation equation at each node.
    A nonpositive diagonal is rejected instead of silently changing the mesh.
    """
    p.validate(); times = np.asarray(times, dtype=float)
    if (times.ndim != 1 or len(times) < 2 or times[0] != 0
            or not np.all(np.isfinite(times)) or np.any(np.diff(times) <= 0)):
        raise ValueError('Require an increasing finite time grid starting at zero.')
    boundaries = np.asarray(boundary_function(times), dtype=float)
    derivatives = np.asarray(derivative_function(times), dtype=float)
    if boundaries.shape != times.shape or derivatives.shape != times.shape:
        raise ValueError('Boundary functions must preserve time-array shape.')
    if not np.all(np.isfinite(derivatives)):
        raise ValueError('Boundary derivatives must be finite.')
    known = stationary_initial_forcing(times, boundaries, p)
    flux = np.empty_like(times); flux[0] = p.rate
    minimum_diagonal = 1.
    for i in range(1, len(times)):
        H = weighted_kernel(times[i], times[:i], boundaries[i], boundaries[:i],
                            p.diffusion, p.upper)
        root_left = np.sqrt(times[i]-times[:i])
        root_right = np.sqrt(times[i]-times[1:i+1])
        width = np.diff(times[:i+1]); total_root = root_left+root_right
        root_difference = width/total_root
        weight_left = (2/3)*root_difference*(root_left+2*root_right)/total_root
        weight_right = (2/3)*root_difference*(2*root_left+root_right)/total_root
        diagonal_H = derivatives[i]/np.sqrt(4*np.pi*p.diffusion)
        diagonal = 1-weight_right[-1]*diagonal_H
        minimum_diagonal = min(minimum_diagonal, float(diagonal))
        if not np.isfinite(diagonal) or diagonal <= 0:
            raise ArithmeticError('Collocation diagonal is not positive on this mesh.')
        past = np.sum(weight_left*H*flux[:i])
        past += np.sum(weight_right[:-1]*H[1:]*flux[1:i])
        flux[i] = (known[i]+past)/diagonal
    if not np.all(np.isfinite(flux)):
        raise ArithmeticError('Numerical flux left the finite arithmetic domain.')
    return {'times': times, 'boundaries': boundaries, 'flux': flux,
            'known_forcing': known, 'minimum_collocation_diagonal': minimum_diagonal}


def slab_bounds(diffusion, upper_gap, speed_bound, initial_slope_bound,
                source_bound, duration):
    """Evaluate the finite real-number bounds D9-D11 when float64 can do so."""
    values = [diffusion, upper_gap, speed_bound, initial_slope_bound,
              source_bound, duration]
    if not np.all(np.isfinite(values)):
        raise ValueError('Bound inputs must be finite.')
    if diffusion <= 0 or upper_gap <= 0 or duration < 0:
        raise ValueError('Positive diffusion/gap and nonnegative duration required.')
    if min(speed_bound, initial_slope_bound, source_bound) < 0:
        raise ValueError('Norm bounds must be nonnegative.')
    c = (speed_bound+2*diffusion/(np.e*upper_gap))/np.sqrt(4*np.pi*diffusion)
    argument = c*np.sqrt(np.pi*duration)
    with np.errstate(over='raise', invalid='raise'):
        try:
            multiplier = np.exp(argument*argument)*erfc(-argument)
            flux = (2*diffusion*initial_slope_bound+2*source_bound)*multiplier
            slope = (initial_slope_bound+source_bound/diffusion
                     +flux*np.exp(speed_bound**2*duration/(4*diffusion))
                     *(np.sqrt(2)/diffusion+speed_bound*np.sqrt(duration)
                       /(diffusion*np.sqrt(np.pi*diffusion))))
        except FloatingPointError as exc:
            raise ArithmeticError('The finite analytic bound exceeds float64 arithmetic.') from exc
    return {'kernel_constant': float(c), 'mittag_leffler_argument': float(argument),
            'mittag_leffler_multiplier': float(multiplier), 'flux_bound': float(flux),
            'next_slope_bound': float(slope)}
