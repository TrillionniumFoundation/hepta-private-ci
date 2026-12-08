"""Stationary-response boundary feedback with identity rate feedback.

This is a declared additional neural controller, not the He--Xiong financial
free-boundary equation and not a transient population-law solver. All first
passage quantities refer to the same fixed-boundary reflected diffusion.
"""
from dataclasses import dataclass
import math

import numpy as np
from scipy.optimize import brentq
from scipy.special import exprel


@dataclass(frozen=True)
class Parameters:
    drift: float = 0.
    diffusion: float = 1.
    upper: float = 1.
    reset: float = .9
    delay: float = 1.755
    baseline: float = -2.5
    gain: float = 5.625
    controller_time: float = 1.

    def validate(self):
        values=np.asarray(list(self.__dict__.values()),dtype=float)
        if not np.all(np.isfinite(values)):
            raise ValueError('All parameters must be finite.')
        if min(self.diffusion,self.delay,self.controller_time)<=0:
            raise ValueError('Diffusion, delay and controller time must be positive.')
        if self.gain<0 or not self.reset<self.upper:
            raise ValueError('Require nonnegative gain and reset below reflecting upper endpoint.')


def mean_first_passage(boundary,p,start=None):
    """E_start[tau_boundary] with absorption below and reflection at upper.

    The small-drift Taylor branch evaluates the continuous zero-drift limit.
    Numerical overflow is rejected, not silently clipped.
    """
    p.validate()
    b=float(boundary);y=p.reset if start is None else float(start)
    if not np.isfinite(b) or not np.isfinite(y) or not b<y<=p.upper:
        raise ValueError('Require a finite active start in (boundary, upper].')
    D=p.diffusion;mu=p.drift;z=p.upper-b;A=p.upper-y;gap=y-b
    if mu==0:
        value=(z*z-A*A)/(2*D)
    elif abs(mu)*max(z,A)/D<1e-3:
        # Sum the expansion after the order-one cancellation analytically.
        value=sum(mu**(n-2)*(z**n-A**n)/(math.factorial(n)*D**(n-1)) for n in range(2,11))
    else:
        with np.errstate(over='raise',invalid='raise'):
            value=gap/mu*(np.exp(mu*A/D)*exprel(mu*gap/D)-1.)
    if not np.isfinite(value) or value<=0:
        raise ArithmeticError('Mean first-passage time exceeds the admitted arithmetic domain.')
    return float(value)


def mean_boundary_derivatives(boundary,p):
    p.validate()
    b=float(boundary)
    if not np.isfinite(b) or not b<p.reset:
        raise ValueError('Boundary must be finite and below reset.')
    z=p.upper-b;D=p.diffusion;mu=p.drift
    if mu==0:
        first=-z/D;second=1/D
    else:
        with np.errstate(over='raise',invalid='raise'):
            first=-np.expm1(mu*z/D)/mu
            second=np.exp(mu*z/D)/D
    if not np.isfinite(first) or not np.isfinite(second):
        raise ArithmeticError('Boundary derivatives exceed the arithmetic domain.')
    return float(first),float(second)


def rate_and_derivatives(boundary,p):
    total=p.delay+mean_first_passage(boundary,p)
    first,second=mean_boundary_derivatives(boundary,p)
    rate=1/total
    derivative=-first/total**2
    curvature=2*first*first/total**3-second/total**2
    return rate,derivative,curvature


def controller(boundary,p):
    rate,_,_=rate_and_derivatives(boundary,p)
    return (p.baseline+p.gain*rate-boundary)/p.controller_time


def zero_drift_peak(p):
    p.validate()
    if p.drift!=0:raise ValueError('Closed curvature classification is for zero drift.')
    A=p.upper-p.reset;q=2*p.diffusion*p.delay-A*A
    if q>3*A*A:
        z=math.sqrt(q/3)
        gain_critical=4*q**1.5/(3*math.sqrt(3)*p.diffusion)
        return {'q':q,'interior_peak':True,'peak_boundary':p.upper-z,
                'maximum_rate_derivative':1/gain_critical,'critical_gain':gain_critical,
                'cusp_baseline':p.upper-math.sqrt(3*q)}
    maximum=A/(p.diffusion*p.delay**2)
    return {'q':q,'interior_peak':False,'peak_boundary':p.reset,
            'maximum_rate_derivative':maximum,'critical_gain':1/maximum,
            'cusp_baseline':None}


def zero_drift_folds(p):
    info=zero_drift_peak(p)
    if not info['interior_peak'] or p.gain<=info['critical_gain']:
        return []
    D=p.diffusion;A=p.upper-p.reset;q=info['q'];zstar=math.sqrt(q/3)
    fold_gain=lambda z:(z*z+q)**2/(4*D*z)
    roots=[]
    # The small-z fold may be outside the admissible domain b<a.
    if p.gain<fold_gain(A):
        roots.append(brentq(lambda z:fold_gain(z)-p.gain,A,zstar,xtol=1e-14))
    hi=2*zstar
    while fold_gain(hi)<p.gain:hi*=2
    roots.append(brentq(lambda z:fold_gain(z)-p.gain,zstar,hi,xtol=1e-14))
    rows=[]
    for z in roots:
        b=p.upper-z;b0=p.upper-1.5*z-q/(2*z)
        rate,first,second=rate_and_derivatives(b,p)
        rows.append({'boundary':b,'baseline':b0,'z':z,
                     'matching_residual':b0+p.gain*rate-b,
                     'first_derivative_residual':p.gain*first-1,
                     'second_derivative':p.gain*second,
                     'transversality_in_baseline':1.})
    return rows


def unique_equilibrium(p,lower):
    """Solve only in the admitted globally weak-gain zero-drift regime."""
    peak=zero_drift_peak(p)
    if p.gain*peak['maximum_rate_derivative']>=1:
        raise ValueError('Global weak-gain condition is not satisfied.')
    if p.baseline+p.gain/p.delay>=p.reset:
        raise ValueError('The admissible b<a domain is not inward at its upper limit.')
    upper=np.nextafter(p.reset,-np.inf)
    if not np.isfinite(lower) or not lower<upper or controller(lower,p)<=0:
        raise ValueError('Supply a finite inward lower bracket.')
    b=brentq(lambda x:controller(x,p),lower,upper,xtol=1e-13)
    rate,first,_=rate_and_derivatives(b,p)
    denominator=1-p.gain*first
    return {'boundary':b,'rate':rate,'implicit_denominator':denominator,
            'boundary_baseline_gradient':1/denominator,
            'boundary_gain_gradient':rate/denominator,
            'local_eigenvalue':-denominator/p.controller_time,
            'global_decay_lower_bound':(1-p.gain*peak['maximum_rate_derivative'])/p.controller_time}
