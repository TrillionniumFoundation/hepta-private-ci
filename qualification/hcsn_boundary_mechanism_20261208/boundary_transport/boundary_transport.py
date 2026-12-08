"""Exact moving-boundary transport at one frozen-block interface.

The incoming active law is supplied as a density on old positive margins.
The reset point is fixed in absolute coordinates, so its margin changes when
the boundary moves. Refractory duration and existing ages are unchanged.
This reference deliberately integrates the full law; moments are not a state.
"""
from dataclasses import dataclass
import math

from scipy.integrate import quad
from scipy.special import erfcx, ndtr


MAX_RENEWAL_TERMS = 100_000


def _cdf_and_dx(t, x, mu, sigma):
    if t <= 0:
        return 0.0, 0.0
    scale = sigma * math.sqrt(t)
    if not math.isfinite(scale) or scale == 0 or not math.isfinite(mu*t):
        raise ArithmeticError('first-passage scaling is unrepresentable')
    u, v = (-x-mu*t)/scale, (-x+mu*t)/scale
    if not math.isfinite(u) or not math.isfinite(v):
        raise ArithmeticError('standardized first-passage arguments are unrepresentable')
    normal_pdf = math.exp(-u*u/2)/math.sqrt(2*math.pi)
    # E*phi(v)=phi(u). This avoids subtracting huge log terms when mu<0.
    if v <= 0:
        reflected = .5*math.exp(-u*u/2)*float(erfcx(-v/math.sqrt(2)))
    else:
        reflected = math.exp(-2*mu*x/sigma**2)*float(ndtr(v))
    result = float(ndtr(u)) + reflected
    derivative = -2*normal_pdf/scale-2*mu*reflected/sigma**2
    if not math.isfinite(result) or not math.isfinite(derivative):
        raise ArithmeticError('first-passage value or derivative is unrepresentable')
    return result, derivative


def count_and_margin_derivatives(t, x, mu, sigma, gap, delay):
    """Exact finite renewal count, d/d(start margin), d/d(reset margin)."""
    if not (all(math.isfinite(v) for v in (t,x,mu,sigma,gap,delay)) and x >= 0 and sigma > 0 and gap > 0 and delay > 0):
        raise ValueError('invalid constant-coefficient renewal parameters')
    variance = sigma*sigma
    if not math.isfinite(variance) or variance == 0:
        raise ValueError('diffusion variance must be representable and positive')
    if t <= 0:
        return 0.0, 0.0, 0.0
    ratio=t/delay
    if not math.isfinite(ratio) or ratio > MAX_RENEWAL_TERMS:
        raise ValueError('renewal series exceeds the reference evaluation budget')
    result = dx = dg = 0.0
    for k in range(math.ceil(ratio)):
        f, fx = _cdf_and_dx(t-k*delay, x+k*gap, mu, sigma)
        result += f
        dx += fx
        dg += k*fx
    if not all(math.isfinite(v) for v in (result,dx,dg)):
        raise ArithmeticError('renewal value or derivative is unrepresentable')
    return result, dx, dg


@dataclass(frozen=True)
class BoundaryInterface:
    mu: float
    sigma: float
    old_reset_margin: float
    delay: float

    def __post_init__(self):
        if not all(math.isfinite(v) for v in (self.mu,self.sigma,self.old_reset_margin,self.delay)):
            raise ValueError('parameters must be finite')
        if min(self.sigma,self.old_reset_margin,self.delay) <= 0:
            raise ValueError('sigma, reset margin, and delay must be positive')
        variance=self.sigma*self.sigma
        if not math.isfinite(variance) or variance == 0:
            raise ValueError('diffusion variance must be representable and positive')

    def transport(self, density, shift, active_atoms=()):
        """Return exact density/atom transport, newly hit mass, and derivative.

        The mass derivative is valid for shifts separated from active atoms.
        An atom exactly on the new boundary is absorbed, and its classical
        boundary derivative is explicitly refused.
        """
        if not math.isfinite(shift) or shift >= self.old_reset_margin:
            raise ValueError('new boundary must be below the fixed reset point')
        new_gap=self.old_reset_margin-shift
        if not math.isfinite(new_gap) or new_gap <= 0:
            raise ValueError('new reset margin must be representable and positive')
        if any(x <= 0 or w < 0 or not math.isfinite(x+w) for x,w in active_atoms):
            raise ValueError('invalid active atom')
        lo = max(0.0,shift)
        absorbed = quad(density,0,lo,epsabs=2e-12,epsrel=2e-12)[0] if lo else 0.0
        survivors=[]
        at_atom=False
        for x,w in active_atoms:
            if x <= shift:
                absorbed += w
            else:
                new_margin=x-shift
                if not math.isfinite(new_margin):
                    raise ArithmeticError('transported atom margin is unrepresentable')
                survivors.append((new_margin,w))
            at_atom = at_atom or (w > 0 and x == shift)
        def shifted_density(y):
            return density(y+shift) if y > 0 and y+shift > 0 else 0.0
        density_corner = shift == 0 and density(0.0) != 0
        derivative = None if at_atom or density_corner else (density(shift) if shift > 0 else 0.0)
        return dict(density=shifted_density,active_atoms=tuple(survivors),
                    absorbed_mass=absorbed,absorbed_mass_dshift=derivative,
                    new_refractory_age_atom=(0.0,absorbed),
                    new_reset_margin=new_gap,
                    active_atom_crossing=at_atom,
                    differentiable=not at_atom and not density_corner)

    def expected_count(self, density, refractory_density, shift, horizon, active_atoms=(), refractory_atoms=()):
        """Total new events through horizon, INCLUDING interface crossings.

        Existing refractory atoms use age, not time-to-release. The derivative
        is in the boundary shift only. Atoms at the interface are flagged.
        """
        if not math.isfinite(horizon) or horizon < 0:
            raise ValueError('horizon must be finite and nonnegative')
        state=self.transport(density,shift,active_atoms)
        if any(age < 0 or age >= self.delay or weight < 0 or not math.isfinite(age+weight) for age,weight in refractory_atoms):
            raise ValueError('invalid refractory atom')
        g=state['new_reset_margin']
        crossed=state['absorbed_mass']
        if horizon == 0:
            return dict(count=crossed,dshift=state['absorbed_mass_dshift'],state=state,boundary_term=None)
        def primitive(t,x):
            return count_and_margin_derivatives(t,x,self.mu,self.sigma,g,self.delay)
        after_reset,reset_x,reset_g=primitive(horizon-self.delay,g)
        cross_kernel=1+after_reset
        lower=max(0.0,shift)
        value=crossed*cross_kernel
        derivative=-crossed*(reset_x+reset_g)
        value += quad(lambda x:density(x)*primitive(horizon,x-shift)[0],lower,math.inf,epsabs=2e-11,epsrel=2e-11)[0]
        derivative += quad(lambda x:-density(x)*sum(primitive(horizon,x-shift)[1:]),lower,math.inf,epsabs=2e-11,epsrel=2e-11)[0]
        for x,w in active_atoms:
            if x > shift:
                k,kx,kg=primitive(horizon,x-shift)
                value += w*k
                derivative -= w*(kx+kg)
        value += quad(lambda age:refractory_density(age)*primitive(horizon-self.delay+age,g)[0],0,self.delay,epsabs=2e-11,epsrel=2e-11)[0]
        derivative += quad(lambda age:-refractory_density(age)*sum(primitive(horizon-self.delay+age,g)[1:]),0,self.delay,epsabs=2e-11,epsrel=2e-11)[0]
        for age,w in refractory_atoms:
            k,kx,kg=primitive(horizon-self.delay+age,g)
            value += w*k
            derivative -= w*(kx+kg)
        # Leibniz boundary contributions cancel for the event-count semigroup:
        # M_h(0;g) == 1 + M_(h-d)(g;g). Keep the residual observable.
        edge_kernel=primitive(horizon,0.0)[0]
        boundary_term=(density(shift) if shift > 0 else 0.0)*(cross_kernel-edge_kernel)
        derivative += boundary_term
        # Positive-time compatible counts smooth the density corner at shift=0,
        # even when instantaneous absorbed mass itself has no derivative there.
        return dict(count=value,dshift=derivative if not state['active_atom_crossing'] else None,
                    state=state,boundary_term=boundary_term,
                    count_boundary_compatibility_residual=cross_kernel-edge_kernel)
