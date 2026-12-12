"""Recurrent free-boundary channels with analytic first-order JVP and VJP.

The forward root uses safeguarded bisection. Derivatives use the implicit
equation, never differentiation through branch decisions or iteration counts.
This module requires only NumPy; it does not update population mass or queues.
"""
from dataclasses import dataclass

import numpy as np


INPUTS = ('y', 'mu', 'sigma', 'r', 'kappa', 'c', 'cost', 'delay', 'reset')
OUTPUTS = ('boundary', 'value', 'risk', 'repeat_count')


class DomainError(ValueError):
    """The proposed state or parameters do not belong to the admitted model."""


def _shape(z):
    """z + exp(-z) - 1, retaining its quadratic scale near zero."""
    z = np.asarray(z, dtype=np.float64)
    result = np.array(z + np.expm1(-z), copy=True)
    small = abs(z) < 1e-3
    t = z[small]
    result[small] = t*t*(.5-t/6+t*t/24-t**3/120+t**4/720)
    return result


def _beta(mu, sigma, discount):
    root = np.hypot(mu, sigma*np.sqrt(2*discount))
    answer = np.empty_like(root)
    positive = mu >= 0
    np.divide(mu+root, sigma*sigma, out=answer, where=positive)
    np.divide(2*discount, root-mu, out=answer, where=~positive)
    return answer, root


def _unbroadcast(value, shape):
    while value.ndim > len(shape):
        value = value.sum(axis=0)
    for axis, count in enumerate(shape):
        if count == 1 and value.shape[axis] != 1:
            value = value.sum(axis=axis, keepdims=True)
    return np.asarray(value).reshape(shape)


@dataclass(frozen=True)
class Channels:
    boundary: np.ndarray
    value: np.ndarray
    risk: np.ndarray
    repeat_count: np.ndarray

    def as_dict(self):
        return {name: getattr(self, name) for name in OUTPUTS}


class ResetTape:
    """One frozen forward evaluation and its exact implicit first derivatives."""

    def __init__(self, parameters, cache, shapes, dtype):
        self._p, self._t, self._shapes = parameters, cache, shapes
        self.dtype = dtype
        self.shape = parameters['y'].shape
        self.channels = Channels(**{name: np.array(cache[name], dtype=dtype, copy=True)
                                    for name in OUTPUTS})
        self.diagnostics = {
            'minimum_reset_gap': float(np.min(cache['z']/cache['beta'])),
            'minimum_renewal_denominator': float(np.min(cache['denominator'])),
            'maximum_normalized_root_residual': float(np.max(abs(cache['root_residual'])/(1+cache['target']))),
            'risk_underflow_count': int(np.count_nonzero(self.channels.risk == 0)),
        }

    def _linearize(self, tangent):
        p, t = self._p, self._t
        dy, dmu, dsigma, dr, dkappa, dc, dcost, ddelay, dreset = (
            tangent.get(name, 0.) for name in INPUTS)
        beta, r, kappa = t['beta'], p['r'], p['kappa']
        dbeta = (beta*dmu-p['sigma']*beta*beta*dsigma+dr)/t['root']
        db0 = dc/kappa-p['c']*dkappa/kappa**2-dmu/r+p['mu']*dr/r**2+dbeta/beta**2
        ds = -t['s']*(p['delay']*dr+r*ddelay)
        da = -ds*(p['reset']-t['b0'])+t['one_minus_s']*(dreset-db0)
        da += p['cost']/kappa*dr+r/kappa*dcost-r*p['cost']/kappa**2*dkappa
        dz = (t['a_effective']*dbeta+beta*da+(-np.expm1(-t['z']))*ds)/t['denominator']
        db = dreset-dz/beta+t['z']*dbeta/beta**2
        dx = dy-db
        dw = t['margin']*dbeta+beta*dx
        dh = -t['risk']*dw
        ddenominator = t['s']*np.exp(-t['z'])*(dz+p['delay']*dr+r*ddelay)
        dj = t['repeat_count']*(-dw-ddenominator/t['denominator'])
        dvcore = db-db0+(-np.expm1(-t['w']))*dw/beta-t['value_shape']*dbeta/beta**2
        du = (dkappa/r-kappa*dr/r**2)*t['value_core']+kappa/r*dvcore
        return dict(boundary=db, value=du, risk=dh, repeat_count=dj)

    def jvp(self, tangents):
        """Differentiate all channels in one direction of the original inputs."""
        unknown = set(tangents)-set(INPUTS)
        if unknown:
            raise ValueError('unknown tangent inputs: '+str(sorted(unknown)))
        expanded = {}
        for name, direction in tangents.items():
            original = np.broadcast_to(np.asarray(direction, dtype=np.float64), self._shapes[name])
            if not np.all(np.isfinite(original)):
                raise DomainError('nonfinite tangent')
            expanded[name] = np.broadcast_to(original, self.shape)
        with np.errstate(over='raise', invalid='raise', divide='raise'):
            result = self._linearize(expanded)
        return Channels(**{name: np.array(v, dtype=self.dtype, copy=True) for name, v in result.items()})

    def vjp(self, cotangents):
        """Return all nine input gradients, reduced to their original shapes."""
        unknown = set(cotangents)-set(OUTPUTS)
        if unknown:
            raise ValueError('unknown cotangent outputs: '+str(sorted(unknown)))
        weights = {name: np.broadcast_to(np.asarray(v, dtype=np.float64), self.shape)
                   for name, v in cotangents.items()}
        if any(not np.all(np.isfinite(v)) for v in weights.values()):
            raise DomainError('nonfinite cotangent')
        result = {}
        with np.errstate(over='raise', invalid='raise', divide='raise'):
            for input_name in INPUTS:
                jacobian_column = self._linearize({input_name: 1.})
                gradient = np.zeros(self.shape, dtype=np.float64)
                for output_name, weight in weights.items():
                    gradient += weight*jacobian_column[output_name]
                result[input_name] = np.array(_unbroadcast(gradient, self._shapes[input_name]),
                                             dtype=self.dtype, copy=True)
        return result


class ContinuousResetOperator:
    """Reusable active-region operator with explicitly admitted cost and gap.

    Public dtype is float32 or float64. Both use float64 internal arithmetic.
    Inputs broadcast; every output has the broadcast shape. The value can be
    negative because permanent abandonment is not an action in this model.
    """

    def __init__(self, dtype=np.float64, min_cost=1e-8, min_gap=1e-6,
                 min_denominator=1e-8, min_margin=0.):
        self.dtype = np.dtype(dtype)
        if self.dtype not in (np.dtype(np.float32), np.dtype(np.float64)):
            raise TypeError('dtype must be float32 or float64')
        limits = np.asarray([min_cost, min_gap, min_denominator, min_margin], dtype=float)
        if not np.all(np.isfinite(limits)) or np.any(limits[:3] <= 0) or min_margin < 0:
            raise ValueError('cost, gap and denominator floors must be positive; margin floor nonnegative')
        self.min_cost, self.min_gap = float(min_cost), float(min_gap)
        self.min_denominator, self.min_margin = float(min_denominator), float(min_margin)

    def evaluate(self, y, mu, sigma, r, kappa, c, cost, delay, reset):
        values = dict(zip(INPUTS, (y, mu, sigma, r, kappa, c, cost, delay, reset)))
        if any(np.asarray(v).dtype.kind not in 'fiu' for v in values.values()):
            raise TypeError('inputs must be real numeric arrays or scalars')
        arrays = [np.asarray(v, dtype=self.dtype) for v in values.values()]
        if any(v.size == 0 for v in arrays):
            raise DomainError('empty parameter or state array')
        shapes = dict(zip(INPUTS, (v.shape for v in arrays)))
        p = {name: np.array(v, dtype=np.float64, copy=True)
             for name, v in zip(INPUTS, np.broadcast_arrays(*arrays))}
        if any(not np.all(np.isfinite(v)) for v in p.values()):
            raise DomainError('all inputs must be finite in the requested dtype')
        if any(np.any(p[name] <= 0) for name in ('sigma', 'r', 'kappa')):
            raise DomainError('sigma, r and kappa must be positive')
        if np.any(p['cost'] < self.min_cost) or np.any(p['delay'] < 0):
            raise DomainError('cost below floor or negative refractory delay')
        try:
            with np.errstate(over='raise', invalid='raise', divide='raise', under='ignore'):
                rate, root = _beta(p['mu'], p['sigma'], p['r'])
                b0 = p['c']/p['kappa']-p['mu']/p['r']-1/rate
                s = np.exp(-p['r']*p['delay'])
                one_minus_s = -np.expm1(-p['r']*p['delay'])
                a_effective = one_minus_s*(p['reset']-b0)+p['r']*p['cost']/p['kappa']
                if np.any(a_effective <= 0):
                    raise DomainError('no admissible boundary below the reset target')
                target = rate*a_effective
                low, high = np.zeros_like(target), target+s
                for _ in range(80):
                    middle = (low+high)/2
                    below = one_minus_s*middle+s*_shape(middle) < target
                    low, high = np.where(below, middle, low), np.where(below, high, middle)
                z = (low+high)/2
                gap, b = z/rate, p['reset']-z/rate
                denominator = -np.expm1(-p['r']*p['delay']-z)
                if np.any(gap < self.min_gap) or np.any(denominator < self.min_denominator):
                    raise DomainError('reset gap or renewal denominator below the admitted floor')
                margin = p['y']-b
                if np.any(margin <= self.min_margin):
                    raise DomainError('state outside admitted active region; transport crossing mass explicitly')
                w, h = rate*margin, np.exp(-rate*margin)
                value_shape = _shape(w)
                value_core = b-b0+value_shape/rate
                cache = dict(beta=rate, root=root, b0=b0, s=s, one_minus_s=one_minus_s,
                             a_effective=a_effective, target=target, z=z, denominator=denominator,
                             margin=margin, w=w, value_shape=value_shape, value_core=value_core,
                             boundary=b, value=p['kappa']/p['r']*value_core, risk=h,
                             repeat_count=h/denominator,
                             root_residual=one_minus_s*z+s*_shape(z)-target)
        except FloatingPointError as error:
            raise DomainError('parameters exceed stable arithmetic range') from error
        if any(not np.all(np.isfinite(v)) for v in cache.values()):
            raise DomainError('nonfinite intermediate value')
        boundary_public = np.asarray(b, dtype=self.dtype)
        if np.any(boundary_public >= np.asarray(p['reset'], dtype=self.dtype)):
            raise DomainError('reset gap is not representable in the requested dtype')
        if np.any(np.asarray(p['y'], dtype=self.dtype) <= boundary_public):
            raise DomainError('active margin is not representable in the requested dtype')
        tape = ResetTape(p, cache, shapes, self.dtype)
        if any(not np.all(np.isfinite(v)) for v in tape.channels.as_dict().values()):
            raise DomainError('output exceeds requested dtype range')
        return tape


def discounted_first_hit(margin, mu, sigma, discount):
    """Fixed-known-margin risk; uses the same positive diffusion generator."""
    x, drift, noise, rate = np.broadcast_arrays(*[np.asarray(v, dtype=np.float64)
                                                for v in (margin, mu, sigma, discount)])
    if any(not np.all(np.isfinite(v)) for v in (x, drift, noise, rate)):
        raise DomainError('risk inputs must be finite')
    if np.any(x <= 0) or np.any(noise <= 0) or np.any(rate <= 0):
        raise DomainError('positive margin, sigma and discount required')
    exponent, _ = _beta(drift, noise, rate)
    return np.exp(-exponent*x)


def program_drift_diffusion(margin, lambda1, lambda2, risk1, risk2,
                           min_beta_gap=1e-7, min_diffusion=1e-10):
    """Direct inverse of two compatible risks with an anchored margin.

    Returns a new parameter proposal; never mutates a live model. Candidate
    risk targets must obey one shared-generator feasibility condition.
    """
    if not np.isfinite(min_beta_gap) or not np.isfinite(min_diffusion) or min_beta_gap <= 0 or min_diffusion <= 0:
        raise ValueError('inverse conditioning floors must be finite and positive')
    x, l1, l2, h1, h2 = np.broadcast_arrays(*[np.asarray(v, dtype=np.float64)
                                            for v in (margin, lambda1, lambda2, risk1, risk2)])
    if any(not np.all(np.isfinite(v)) for v in (x, l1, l2, h1, h2)):
        raise DomainError('programming inputs must be finite')
    if np.any(x <= 0) or np.any(l1 <= 0) or np.any(l2 <= l1):
        raise DomainError('known positive margin and ordered positive discounts required')
    if np.any(h1 <= 0) or np.any(h1 >= 1) or np.any(h2 <= 0) or np.any(h2 >= 1):
        raise DomainError('risk targets must lie strictly between zero and one')
    b1, b2 = -np.log(h1)/x, -np.log(h2)/x
    ratio = b2/b1
    if np.any(ratio <= 1) or np.any(ratio >= l2/l1) or np.any(b2-b1 < min_beta_gap):
        raise DomainError('incompatible or ill-conditioned shared-generator risk targets')
    diffusion = (l2/b2-l1/b1)/(b2-b1)
    mu = diffusion*b1-l1/b1
    if np.any(diffusion < min_diffusion):
        raise DomainError('programmed diffusion below floor')
    sigma = np.sqrt(2*diffusion)
    error = np.maximum(abs(discounted_first_hit(x, mu, sigma, l1)-h1),
                       abs(discounted_first_hit(x, mu, sigma, l2)-h2))
    if not np.all(np.isfinite(mu)) or not np.all(np.isfinite(sigma)) or np.any(error > 2e-10):
        raise DomainError('programmed parameters fail risk reconstruction')
    return dict(mu=mu, sigma=sigma, risk_reconstruction_error=error, beta_gap=b2-b1)
