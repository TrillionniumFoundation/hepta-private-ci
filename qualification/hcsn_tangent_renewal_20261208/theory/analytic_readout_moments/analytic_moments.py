"""Same-generator analytic channels with exact conditional moment evolution.

The finite moment vector represents observables, not the population state.
Absorption flux must still be supplied by the full first-passage/history law.
The implementation admits an explicit finite float64 domain; it is not an
unrestricted extreme-parameter special-function library.
"""
from dataclasses import dataclass
from functools import wraps

import numpy as np


def _finite_output(value):
    if isinstance(value, dict):
        for item in value.values():
            _finite_output(item)
    elif isinstance(value, (tuple, list)):
        for item in value:
            _finite_output(item)
    elif value is not None and not np.all(np.isfinite(value)):
        raise ArithmeticError('The requested observable exceeds the finite arithmetic domain.')


def _checked(function):
    @wraps(function)
    def invoke(*args, **kwargs):
        try:
            with np.errstate(over='raise', divide='raise', invalid='raise'):
                result = function(*args, **kwargs)
        except (FloatingPointError, OverflowError, ZeroDivisionError) as error:
            raise ArithmeticError('The requested observable exceeds the arithmetic domain.') from error
        _finite_output(result)
        return result
    return invoke


@dataclass(frozen=True)
class Parameters:
    diffusion: float = 1.
    discount: float = .3
    reward_frequency: float = .2
    reward_level: float = 1.
    reward_amplitude: float = 1.
    upper: float = 1.
    reset: float = .9
    refractory: float = 1.755
    lower: float = -2.

    def validate(self):
        values = list(self.__dict__.values())
        if not np.all(np.isfinite(values)):
            raise ValueError('All physical parameters must be finite.')
        if min(self.diffusion, self.discount, self.reward_frequency,
               self.reward_amplitude, self.refractory) <= 0:
            raise ValueError('Positive D, discount, frequency, amplitude and delay required.')
        if not self.lower < self.reset < self.upper:
            raise ValueError('Require lower < reset < upper.')
        try:
            with np.errstate(over='raise', divide='raise', invalid='raise', under='ignore'):
                squared = np.multiply(self.reward_frequency, self.reward_frequency)
                eigenvalue = np.multiply(self.diffusion, squared)
                frequency = np.sqrt(np.divide(self.discount, self.diffusion))
                if squared == 0 or eigenvalue == 0:
                    raise ArithmeticError('Positive frequency/eigenvalue underflowed in float64.')
                if eigenvalue < self.discount:
                    coefficients = [np.divide(self.reward_amplitude, self.discount-eigenvalue),
                                    np.divide(self.reward_level, self.discount),
                                    np.multiply(self.discount, self.refractory),
                                    np.multiply(frequency, self.upper-self.lower)]
                    _finite_output(coefficients)
        except (FloatingPointError, OverflowError, ZeroDivisionError) as error:
            raise ArithmeticError('Derived physical coefficients are not representable.') from error
        if eigenvalue >= self.discount:
            raise ValueError('Require D*kappa^2 < discount.')
        if self.k*(self.upper-self.lower) > 40:
            raise ArithmeticError('This float64 implementation requires k*(L-lower) <= 40.')

    @property
    def k(self):
        return np.sqrt(self.discount/self.diffusion)

    @property
    def survival_discount(self):
        return np.exp(-self.discount*self.refractory)

    @property
    def lambda1(self):
        return self.diffusion*self.reward_frequency**2


@_checked
def geometry(boundary, p):
    p.validate()
    b = np.asarray(boundary, dtype=float)
    if (not np.all(np.isfinite(b)) or np.any(b <= p.lower)
            or np.any(b >= p.reset)):
        raise ValueError('Boundary must be strictly between lower and reset.')
    Z = p.upper-b
    kappa, k = p.reward_frequency, p.k
    A = (p.reward_amplitude*kappa*np.sinh(kappa*Z)
         /((p.discount-p.lambda1)*k*np.sinh(k*Z)))
    Ab = A*(k/np.tanh(k*Z)-kappa/np.tanh(kappa*Z))
    denominator = np.cosh(k*Z)-p.survival_discount*np.cosh(k*(p.upper-p.reset))
    return b, Z, A, Ab, denominator


@_checked
def reward(y, p):
    p.validate()
    return p.reward_level-p.reward_amplitude*np.cosh(p.reward_frequency*(p.upper-y))


@_checked
def channels(y, boundary, p):
    b, Z, A, Ab, denominator = geometry(boundary, p)
    y, b = np.broadcast_arrays(np.asarray(y, dtype=float), b)
    if not np.all(np.isfinite(y)) or np.any(y < b) or np.any(y > p.upper):
        raise ValueError('Evaluation points must lie in the active interval.')
    z, kappa, k = p.upper-y, p.reward_frequency, p.k
    coefficient = p.reward_amplitude/(p.discount-p.lambda1)
    value = p.reward_level/p.discount-coefficient*np.cosh(kappa*z)+A*np.cosh(k*z)
    value_y = coefficient*kappa*np.sinh(kappa*z)-A*k*np.sinh(k*z)
    value_yy = -coefficient*kappa**2*np.cosh(kappa*z)+A*k**2*np.cosh(k*z)
    vb = p.reward_level/p.discount-coefficient*np.cosh(kappa*Z)+A*np.cosh(k*Z)
    reset_z = p.upper-p.reset
    va = p.reward_level/p.discount-coefficient*np.cosh(kappa*reset_z)+A*np.cosh(k*reset_z)
    cost = p.survival_discount*va-vb
    return {'value': value, 'value_y': value_y, 'value_yy': value_yy,
            'call': value-vb, 'hitting': np.cosh(k*z)/np.cosh(k*Z),
            'renewal': np.cosh(k*z)/denominator, 'cost': cost,
            'cost_b': -Ab*denominator, 'value_b': Ab*np.cosh(k*z),
            'boundary_value': vb, 'reset_value': va, 'A': A, 'A_b': Ab}


@_checked
def stationary_moments(boundary, p):
    """Exact continuum stationary integrals for a fixed boundary.

    State order: active mass, active cosh(kappa*z), active cosh(k*z),
    refractory discounted age mass integral exp(-r*(d-age))*rho(age) d(age).
    """
    b, Z, _, _, _ = geometry(boundary, p)
    if b.ndim:
        raise ValueError('This initializer accepts one population at a time.')
    reset_z = p.upper-p.reset
    mean_active = (Z**2-reset_z**2)/(2*p.diffusion)
    rate = 1/(p.refractory+mean_active)
    values = [rate*mean_active]
    for frequency in (p.reward_frequency, p.k):
        difference = (2*np.sinh(frequency*(Z+reset_z)/2)
                      *np.sinh(frequency*(Z-reset_z)/2))
        values.append(rate*difference/(p.diffusion*frequency**2))
    values.append(rate*(-np.expm1(-p.discount*p.refractory))/p.discount)
    return np.asarray(values, dtype=float), float(rate)


@_checked
def moment_forcing(boundary, flux, delayed_flux, p):
    b, _, _, _, _ = geometry(boundary, p)
    b, J, released = np.broadcast_arrays(b, np.asarray(flux), np.asarray(delayed_flux))
    if (not np.all(np.isfinite(J)) or not np.all(np.isfinite(released))
            or np.any(J < 0) or np.any(released < 0)):
        raise ValueError('Physical flux and delayed source must be finite and nonnegative.')
    kappa, k = p.reward_frequency, p.k
    return np.stack([-J+released,
        -np.cosh(kappa*(p.upper-b))*J+np.cosh(kappa*(p.upper-p.reset))*released,
        -np.cosh(k*(p.upper-b))*J+np.cosh(k*(p.upper-p.reset))*released,
        p.survival_discount*J-released], axis=-1)


@_checked
def phi_functions(x):
    """Stable phi1=(exp(x)-1)/x and phi2=(exp(x)-1-x)/x^2."""
    x = np.asarray(x, dtype=float)
    small = np.abs(x) < 1e-3
    phi1, phi2 = np.empty_like(x), np.empty_like(x)
    v = x[small]
    phi1[small] = 1+v/2+v**2/6+v**3/24+v**4/120+v**5/720
    phi2[small] = .5+v/6+v**2/24+v**3/120+v**4/720+v**5/5040
    v = x[~small]
    phi1[~small] = np.expm1(v)/v
    phi2[~small] = (np.expm1(v)-v)/v**2
    return phi1, phi2


@_checked
def propagate_moments(times, boundaries, flux, delayed_flux, initial, p):
    """Exact exponential integration of linearly interpolated moment forcing.

    Forcing interpolation and supplied numerical flux are approximations to
    the continuum problem. No density or flux-generation closure is implied.
    """
    times = np.asarray(times, dtype=float)
    initial = np.asarray(initial, dtype=float)
    if (times.ndim != 1 or len(times) < 2 or not np.all(np.isfinite(times))
            or np.any(np.diff(times) <= 0) or initial.shape != (4,)
            or not np.all(np.isfinite(initial)) or np.any(initial < 0)):
        raise ValueError('Require increasing finite times and four nonnegative initial moments.')
    forcing = moment_forcing(boundaries, flux, delayed_flux, p)
    if forcing.shape != (len(times), 4):
        raise ValueError('One boundary/flux/source per time node is required.')
    eigenvalues = np.asarray([0., p.lambda1, p.discount, p.discount])
    values = np.empty((len(times), 4)); values[0] = initial
    for n, dt in enumerate(np.diff(times)):
        x = eigenvalues*dt
        phi1, phi2 = phi_functions(x)
        values[n+1] = (np.exp(x)*values[n]+dt*phi1*forcing[n]
                       +dt*phi2*(forcing[n+1]-forcing[n]))
    if not np.all(np.isfinite(values)):
        raise ArithmeticError('Conditional moment propagation exceeded its arithmetic domain.')
    return values


@_checked
def readouts(moments, boundary, p):
    b, Z, A, _, denominator = geometry(boundary, p)
    values = np.asarray(moments, dtype=float)
    if values.ndim < 1 or values.shape[-1] != 4 or not np.all(np.isfinite(values)):
        raise ValueError('The last dimension must contain four finite moments.')
    mass, f1, fk, age = np.moveaxis(values, -1, 0)
    data = channels(np.asarray(b), b, p)
    active_value = p.reward_level/p.discount*mass-p.reward_amplitude/(p.discount-p.lambda1)*f1+A*fk
    return {'active_mass': mass, 'active_value': active_value,
            'active_call': active_value-data['boundary_value']*mass,
            'active_hitting': fk/np.cosh(p.k*Z),
            'active_renewal': fk/denominator,
            'full_value': active_value+data['reset_value']*age,
            'full_renewal': (fk+np.cosh(p.k*(p.upper-p.reset))*age)/denominator}
