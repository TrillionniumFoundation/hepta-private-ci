"""Exact regenerative stationary observations and finite-horizon tail bounds.

The stationary law belongs to the natural half-line model. The implemented
finite upper-escape corridor has a different infinite-time limit.
"""
from dataclasses import dataclass
import math

import numpy as np


@dataclass(frozen=True)
class Contract:
    drift: float = -.5
    sigma: float = .25
    discount: float = .5
    reward: float = 1.
    reset: float = .2
    delay: float = .1
    boundary_low: float = -.45
    boundary_high: float = -.05
    call_reference_length: float = 2.

    def validate(self):
        if not all(math.isfinite(x) for x in self.__dict__.values()):
            raise ValueError("All contract coefficients must be finite")
        if self.drift >= 0 or min(self.sigma, self.discount, self.reward, self.delay, self.call_reference_length) <= 0:
            raise ValueError("Stationary regenerative formula requires negative drift and positive scales")
        if not self.boundary_low < self.boundary_high < self.reset:
            raise ValueError("A strictly positive reset gap is required")

    @property
    def kappa(self):
        return 2*self.discount/(math.hypot(self.drift, math.sqrt(2*self.discount)*self.sigma)-self.drift)

    @property
    def call_scale(self):
        k = self.kappa
        return self.reward/(self.discount*k)*(k*self.call_reference_length+math.expm1(-k*self.call_reference_length))


def moments(boundary, contract=Contract()):
    """Normalized stationary C/R, including every refractory age."""
    contract.validate()
    b = np.asarray(boundary)
    c = contract
    v, diffusion, k = -c.drift, .5*c.sigma**2, c.kappa
    r, q, gap = c.discount, c.reward, c.reset-b
    if np.any(np.real(gap) <= 0):
        raise ValueError("Only positive active gaps are admitted")
    delta = math.exp(-r*c.delay)
    missing = -math.expm1(-r*c.delay)
    hit = np.exp(-k*gap)
    psi_reset = 2*hit-hit*hit
    amplitude = missing/(1-delta*psi_reset)
    duration = gap/v
    position_occupation = gap*gap/(2*v)+diffusion*gap/v**2

    def exponential_occupation(lam):
        return -np.expm1(-lam*gap)/(diffusion*lam*lam+v*lam)

    call_active = q/(r*k)*(k*position_occupation+exponential_occupation(k)-duration)
    intervention = q/r*(b+diffusion*k/r)
    call_reset = q/(r*k)*(k*gap+np.expm1(-k*gap))
    call_age = (intervention+call_reset)*missing/r-intervention*c.delay
    risk_active = amplitude*(2*exponential_occupation(k)-exponential_occupation(2*k))
    risk_age = amplitude*psi_reset*missing/r
    cycle = duration+c.delay
    return np.stack(((call_active+call_age)/(c.call_scale*cycle), (risk_active+risk_age)/cycle))


def occupation_density(relative_position, boundary, contract=Contract()):
    """Expected active occupation density of one reset-to-hit excursion."""
    c = contract
    c.validate()
    y = np.asarray(relative_position)
    if np.any(y < 0) or boundary >= c.reset:
        raise ValueError("Nonnegative relative positions and a positive gap are required")
    v, diffusion, gap = -c.drift, .5*c.sigma**2, c.reset-boundary
    # Both branches avoid an exponential with a positive unbounded argument.
    below = -np.expm1(-v*np.minimum(y, gap)/diffusion)/v
    return below*np.exp(-v*np.maximum(y-gap, 0)/diffusion)


def stationary_derivative(boundary, contract=Contract()):
    return np.imag(moments(np.asarray(boundary)+1e-20j, contract))/1e-20


def equilibrium_bias(boundary, call_gain, risk_gain, self_link=0., contract=Contract()):
    c = contract
    u = (np.asarray(boundary)-c.boundary_low)/(c.boundary_high-c.boundary_low)
    if np.any(u <= 0) or np.any(u >= 1):
        raise ValueError("Equilibrium boundary must be inside the controller interval")
    obs = moments(boundary, c)
    return np.log(u)-np.log1p(-u)+call_gain*obs[0]-risk_gain*obs[1]-self_link*(2*u-1)


def escape_probability_bound(horizon, length, contract=Contract()):
    """Continuous diffusion bound, with point start/reset a and bounded wall.

    This is not automatically a probability bound for the numerical FV/B3
    chain; B3 has nonzero reset variance and Euler has a different path law.
    """
    c = contract
    c.validate()
    if horizon < 0 or not math.isfinite(horizon) or length <= c.reset-c.boundary_low:
        raise ValueError("Finite nonnegative horizon and an interior reset are required")
    v, diffusion = -c.drift, .5*c.sigma**2
    gap = c.reset-c.boundary_low
    numerator_argument = v*gap/diffusion
    log_numerator = numerator_argument+np.log(-np.expm1(-numerator_argument))
    x = v*length/diffusion
    log_denominator = x+np.log(-np.expm1(-x))
    per_excursion = float(np.exp(log_numerator-log_denominator))
    excursions = 1+math.floor(horizon/c.delay)
    return dict(per_excursion=per_excursion, maximum_excursions=excursions,
                escape_probability_upper_bound=min(1., excursions*per_excursion))


def minimum_corridor_length(horizon, tolerance, contract=Contract()):
    c = contract
    c.validate()
    if not 0 < tolerance < 1 or horizon < 0 or not math.isfinite(horizon):
        raise ValueError("Positive probability tolerance and finite horizon required")
    v, diffusion = -c.drift, .5*c.sigma**2
    excursions = 1+math.floor(horizon/c.delay)
    gap_argument = v*(c.reset-c.boundary_low)/diffusion
    argument = math.log(excursions/tolerance)+gap_argument+float(np.log(-np.expm1(-gap_argument)))
    return diffusion/v*float(np.logaddexp(0., argument))
