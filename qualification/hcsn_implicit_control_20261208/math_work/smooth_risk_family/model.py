"""A concave-shape Brownian risk-plus-event family, not a hitting transform.

The scalar shape is f_p(h)=1-(1-h)**p, p>=2.  The running reward is
A*(r*(f-h*f_h)-D*kappa**2*h**2*f_hh), A=(1-delta*f(h_a))**-1.
Value and first state/boundary/shape derivatives are jointly continuous.
The source is NOT jointly continuous at p=2 in the stopping region.
"""
from dataclasses import dataclass
import math
import numpy as np


@dataclass(frozen=True)
class Contract:
    drift: float = -.5
    volatility: float = .25
    discount: float = .5
    boundary: float = -.25
    reset_level: float = .2
    delay: float = .1
    shape: float = 2.

    def __post_init__(self):
        numbers = [self.drift, self.volatility, self.discount, self.boundary,
                   self.reset_level, self.delay, self.shape]
        if not np.isfinite(numbers).all():
            raise ValueError('Finite contract parameters required')
        if self.volatility <= 0 or self.discount <= 0 or self.delay < 0 or self.shape < 2:
            raise ValueError('Require sigma>0, r>0, delay>=0 and shape>=2')
        if self.delay == 0 and self.reset_level <= self.boundary:
            raise ValueError('Zero delay requires a strictly positive reset gap')


def _shape_terms(s, p):
    """Stable elementary evaluation, including the O(h**2) source term.

    s=kappa*max(x-b,0), h=exp(-s), z=1-h.  The small-h branch is a
    convergent Taylor evaluation of f-h*f_h; it prevents catastrophic
    cancellation of the two O(h) terms in the positive running source.
    """
    s = np.asarray(s, dtype=float)
    h = np.exp(-s)
    z = -np.expm1(-s)
    logz = np.full_like(s, -np.inf)
    near = (s > 0) & (s < math.log(2.))
    far = s >= math.log(2.)
    logz[near] = np.log(z[near])
    logz[far] = np.log1p(-h[far])
    f = -np.expm1(p*logz)
    fh = p*np.exp((p-1)*logz)
    fhh = (-p*(p-1)*np.ones_like(s) if p == 2
           else -p*(p-1)*np.exp((p-2)*logz))
    fp = np.zeros_like(s)
    positive = s > 0
    fp[positive] = -np.exp(p*logz[positive])*logz[positive]

    # B=f-h*f_h=1-(1-h)**(p-1)*(1+(p-1)*h).
    bterm = np.ones_like(s)
    ordinary = positive & ((p-1)*h >= 1e-3)
    t = (p-1)*logz[ordinary]+np.log1p((p-1)*h[ordinary])
    bterm[ordinary] = -np.expm1(t)
    tiny = positive & ~ordinary
    ht = h[tiny]
    coefficient = np.ones_like(ht)
    series = .5*np.ones_like(ht)
    for n in range(1, 9):
        coefficient *= -(p-1-n)*ht/n
        series += coefficient/(n+2)
    bterm[tiny] = p*(p-1)*ht*ht*series
    return {'hit': h, 'missing': z, 'log_missing': logz, 'f': f,
            'f_h': fh, 'f_hh': fhh, 'f_p': fp, 'f_minus_h_fh': bterm}


class SmoothRiskFamily:
    def __init__(self, contract=Contract(), minimum_denominator=0.):
        if not np.isfinite(minimum_denominator) or minimum_denominator < 0:
            raise ValueError('Finite nonnegative denominator floor required')
        self.contract = contract
        c = contract
        self.root = math.hypot(c.drift, math.sqrt(2*c.discount)*c.volatility)
        self.kappa = ((c.drift+self.root)/c.volatility**2 if c.drift >= 0
                      else 2*c.discount/(self.root-c.drift))
        self.delta = math.exp(-c.discount*c.delay)
        self.one_minus_delta = -math.expm1(-c.discount*c.delay)
        self.gap = max(c.reset_level-c.boundary, 0.)
        if not np.isfinite([self.kappa, self.gap]).all():
            raise ArithmeticError('Unrepresentable kappa or reset gap')
        self._reset = _shape_terms(self.kappa*self.gap, c.shape)
        self.reset_hit = float(self._reset['hit'])
        self.reset_shape = float(self._reset['f'])
        # 1-delta*f_p(h_a)=(1-delta)+delta*(1-h_a)**p.
        self.denominator = self.one_minus_delta+self.delta*float(self._reset['missing'])**c.shape
        self.true_renewal_denominator = self.one_minus_delta+self.delta*float(self._reset['missing'])
        if (not np.isfinite([self.denominator, self.true_renewal_denominator]).all()
                or self.denominator <= max(0., minimum_denominator)):
            raise ArithmeticError('Unresolved or inadmissible risk normalization')
        self.amplitude = 1/self.denominator
        if not np.isfinite(self.amplitude):
            raise ArithmeticError('Unrepresentable risk amplitude')

    def evaluate(self, state):
        x = np.asarray(state, dtype=float)
        if not np.isfinite(x).all():
            raise ValueError('Finite states required')
        c, k, A = self.contract, self.kappa, self.amplitude
        D = .5*c.volatility**2
        y = np.maximum(x-c.boundary, 0.)
        active = x > c.boundary
        at_wall = x == c.boundary
        t = _shape_terms(k*y, c.shape)
        h, f, fh, fhh = (t[key] for key in ('hit', 'f', 'f_h', 'f_hh'))
        fx = np.where(active, -k*h*fh, 0.)
        fxx_active = k*k*(h*fh+h*h*fhh)
        # At p=2 the two-sided second derivative at x=b does not exist.
        fxx = np.where(active, fxx_active, 0.)
        if c.shape == 2:
            fxx = np.where(at_wall, np.nan, fxx)
        source_unscaled = c.discount*t['f_minus_h_fh']-D*k*k*h*h*fhh
        source = A*source_unscaled
        reset_fb = (k*self.reset_hit*float(self._reset['f_h'])
                    if c.reset_level > c.boundary else 0.)
        A_b = self.delta*A*A*reset_fb
        A_p = self.delta*A*A*float(self._reset['f_p'])
        value = A*f
        value_b = A*(-fx)+A_b*f
        value_p = A*t['f_p']+A_p*f

        # Source derivatives are supplied only where they actually exist.
        source_p = np.full_like(x, np.nan)
        source_b = np.array(A_b*source_unscaled, copy=True)
        source_x = np.zeros_like(x)
        hh, ell = h[active], t['log_missing'][active]
        zpm1 = np.exp((c.shape-1)*ell)
        zpm2 = np.exp((c.shape-2)*ell)
        fhh_active = fhh[active]
        fhhh_active = (np.zeros_like(hh) if c.shape == 2
                       else c.shape*(c.shape-1)*(c.shape-2)*np.exp((c.shape-3)*ell))
        source_h = (-c.discount*hh*fhh_active
                    -D*k*k*(2*hh*fhh_active+hh*hh*fhhh_active))
        source_p_unscaled = (
            c.discount*(t['f_p'][active]-hh*zpm1*(1+c.shape*ell))
            +D*k*k*hh*hh*zpm2*((2*c.shape-1)+c.shape*(c.shape-1)*ell))
        source_p[active] = A_p*source_unscaled[active]+A*source_p_unscaled
        source_b[active] += A*k*hh*source_h
        source_x[active] = -A*k*hh*source_h
        if c.shape > 2:
            source_p[~active] = c.discount*A_p
        if c.shape <= 3:
            source_b = np.where(at_wall, np.nan, source_b)
            source_x = np.where(at_wall, np.nan, source_x)
        pure_events = h/self.true_renewal_denominator
        unscaled_value = f+self.delta*h*self.reset_shape/self.true_renewal_denominator
        return {'risk_plus_events': value, 'normalized_shape': f,
                'discounted_first_hit': h, 'running_risk_source': source,
                'state_derivative': A*fx,
                'state_second_derivative_away_boundary': A*fxx,
                'active_second_derivative': A*fxx_active,
                'pure_discounted_events': pure_events,
                'unscaled_source_reset_value': unscaled_value,
                'derivatives': {'state': A*fx, 'boundary': value_b, 'shape': value_p},
                'source_derivatives': {'state': source_x, 'boundary': source_b, 'shape': source_p}}

    def refractory_value(self, remaining):
        remaining = np.asarray(remaining, dtype=float)
        if (not np.isfinite(remaining).all() or np.any(remaining < 0)
                or np.any(remaining > self.contract.delay)):
            raise ValueError('Remaining refractory time must lie in [0,delay]')
        return np.exp(-self.contract.discount*remaining)*self.evaluate(self.contract.reset_level)['risk_plus_events']

    def unscaled_source_boundary_derivative(self):
        return -self.kappa*self.delta*self.reset_shape/self.true_renewal_denominator

    def conservative_derivative_bounds(self):
        """For positive delay, bounds over every x,b and every p>=2.

        The p bound below uses this contract's p; using p_min makes it a
        uniform bound on a compact shape interval. These concern values,
        not the source, law evolution, or full-network optimization.
        """
        if self.contract.delay <= 0:
            raise ValueError('These global bounds require a positive refractory delay')
        omd = self.one_minus_delta
        return {'state': self.kappa/(2*omd),
                'boundary': self.kappa/(2*omd*omd),
                'shape': 1/(math.e*self.contract.shape*omd*omd)}
