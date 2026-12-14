"""Analytic first-order derivatives of the finite constant-generator reset flow.

Point-active starts only. Full density/age laws must remain explicit between
blocks. Derivatives of deterministic initial-age release atoms are not supplied.
"""
from dataclasses import dataclass

import numpy as np
from scipy.special import erfc, erfcx

if __package__:
    from .finite_renewal import first_passage, renewal_statistics
    from .reset_operator import ContinuousResetOperator, DomainError, INPUTS, _unbroadcast
else:
    from finite_renewal import first_passage, renewal_statistics
    from reset_operator import ContinuousResetOperator, DomainError, INPUTS, _unbroadcast


FLOW_INPUTS = ('time', 'margin', 'mu', 'sigma', 'reset_margin', 'delay')
FLOW_OUTPUTS = ('count', 'rate', 'refractory', 'active')
RESET_INPUTS = ('time',)+INPUTS
RESET_OUTPUTS = ('boundary', 'initial_call_excess')+FLOW_OUTPUTS


@dataclass(frozen=True)
class FlowChannels:
    count: np.ndarray
    rate: np.ndarray
    refractory: np.ndarray
    active: np.ndarray

    def as_dict(self):
        return {name: getattr(self, name) for name in FLOW_OUTPUTS}


@dataclass(frozen=True)
class ResetFlowChannels(FlowChannels):
    boundary: np.ndarray
    initial_call_excess: np.ndarray

    def as_dict(self):
        return {name: getattr(self, name) for name in RESET_OUTPUTS}


def _checked_arrays(names, values, dtype):
    if any(np.asarray(v).dtype.kind not in 'fiu' for v in values):
        raise TypeError('inputs must be real numeric arrays')
    with np.errstate(over='ignore', invalid='ignore'):
        p = {name: np.array(v, dtype=dtype, copy=True).astype(np.float64)
             for name, v in zip(names, values)}
    if any(v.size == 0 or not np.all(np.isfinite(v)) for v in p.values()):
        raise DomainError('nonempty finite inputs representable in requested dtype required')
    return p


def _public(channels, dtype, reset=False):
    with np.errstate(over='ignore', invalid='ignore'):
        values = {k: np.array(v, dtype=dtype, copy=True) for k, v in channels.items()}
    if any(not np.all(np.isfinite(v)) for v in values.values()):
        raise DomainError('flow output or derivative exceeds requested arithmetic range')
    return (ResetFlowChannels if reset else FlowChannels)(**values)


def first_passage_partials(time, margin, mu, sigma):
    """CDF/density partials for x,sigma>0; smooth zero extension at t<=0."""
    p = dict(zip(('time', 'margin', 'mu', 'sigma'),
                 np.broadcast_arrays(time, margin, mu, sigma)))
    hit = first_passage(**p)
    dc = {k: np.zeros_like(hit['cdf']) for k in p}
    df = {k: np.zeros_like(hit['cdf']) for k in p}
    mask = p['time'] > 0
    t, x, m, s = (np.asarray(p[k], dtype=np.float64)[mask] for k in p)
    with np.errstate(over='raise', invalid='raise', divide='raise', under='ignore'):
        scale = s*np.sqrt(2*t)
        a, b = (x+m*t)/scale, (x-m*t)/scale
        reflected = np.empty_like(a)
        positive = b >= 0
        reflected[positive] = .5*np.exp(-a[positive]**2)*erfcx(b[positive])
        reflected[~positive] = .5*np.exp(-2*m[~positive]*x[~positive]/s[~positive]**2)*erfc(b[~positive])
        normal = np.exp(-a*a)/np.sqrt(2*np.pi)
        density = hit['density'][mask]
        dc['time'][mask] = density
        dc['margin'][mask] = -2*normal/(s*np.sqrt(t))-2*m*reflected/s**2
        dc['mu'][mask] = -2*x*reflected/s**2
        dc['sigma'][mask] = 2*x*normal/(s*s*np.sqrt(t))+4*m*x*reflected/s**3
        # Underflowed densities are already below public absolute precision.
        nz = density > 0
        tt, xx, mm, ss, ff = (v[nz] for v in (t, x, m, s, density))
        log_derivative = dict(
            time=-1.5/tt+xx**2/(2*ss**2*tt**2)-mm**2/(2*ss**2),
            margin=1/xx-(xx+mm*tt)/(ss**2*tt),
            mu=-(xx+mm*tt)/ss**2,
            sigma=-1/ss+(xx+mm*tt)**2/(ss**3*tt))
        for name, derivative in log_derivative.items():
            values = np.zeros_like(t)
            values[nz] = ff*derivative
            df[name][mask] = values
    if any(not np.all(np.isfinite(v)) for v in list(dc.values())+list(df.values())):
        raise DomainError('first-passage derivative exceeds stable arithmetic range')
    return dc, df


def _sum_partials(p, max_terms):
    t, x, mu, sigma, g, delay = (p[k] for k in FLOW_INPUTS)
    ratio = float(np.max(np.maximum(t, 0)/delay))
    if not np.isfinite(ratio) or ratio > max_terms:
        raise DomainError('exact derivative sum exceeds max_terms')
    dc = {name: np.zeros_like(t) for name in FLOW_INPUTS}
    df = {name: np.zeros_like(t) for name in FLOW_INPUTS}
    for k in range(int(np.ceil(ratio))):
        c, f = first_passage_partials(t-k*delay, x+k*g, mu, sigma)
        for target, partial in ((dc, c), (df, f)):
            for name in ('time', 'margin', 'mu', 'sigma'):
                target[name] += partial[name]
            target['reset_margin'] += k*partial['margin']
            target['delay'] -= k*partial['time']
    return dc, df


class FlowTape:
    """Frozen forward outputs and analytic parameter partials; no step size."""

    def __init__(self, originals, p, values, partials, dtype):
        self._originals, self._p, self._partials = originals, p, partials
        self.shape, self.dtype = p['time'].shape, dtype
        self.channels = _public({k: values[k] for k in FLOW_OUTPUTS}, dtype)
        self.diagnostics = dict(maximum_term_count=int(np.ceil(np.max(p['time']/p['delay']))),
                                derivative_method='analytic finite sum',
                                initial_law='one active atom per broadcast tuple')

    def jvp(self, tangents):
        if set(tangents)-set(FLOW_INPUTS):
            raise ValueError('unknown flow tangent input')
        direction = {}
        for name, value in tangents.items():
            v = np.broadcast_to(np.asarray(value, dtype=np.float64), self._originals[name].shape)
            if not np.all(np.isfinite(v)):
                raise DomainError('nonfinite tangent')
            direction[name] = np.broadcast_to(v, self.shape)
        result = {out: sum((self._partials[out][k]*v for k, v in direction.items()),
                           np.zeros(self.shape)) for out in FLOW_OUTPUTS}
        return _public(result, self.dtype)

    def vjp(self, cotangents):
        if set(cotangents)-set(FLOW_OUTPUTS):
            raise ValueError('unknown flow cotangent output')
        weights = {k: np.broadcast_to(np.asarray(v, dtype=np.float64), self.shape)
                   for k, v in cotangents.items()}
        if any(not np.all(np.isfinite(v)) for v in weights.values()):
            raise DomainError('nonfinite cotangent')
        result = {}
        for name in FLOW_INPUTS:
            full = sum((self._partials[out][name]*w for out, w in weights.items()),
                       np.zeros(self.shape))
            result[name] = np.asarray(_unbroadcast(full, self._originals[name].shape),
                                      dtype=self.dtype)
        if any(not np.all(np.isfinite(v)) for v in result.values()):
            raise DomainError('flow VJP exceeds requested dtype range')
        return result


class FiniteRenewalOperator:
    """Exact finite-horizon point-start renewal summaries with JVP and VJP."""

    def __init__(self, dtype=np.float64, max_terms=10000):
        self.dtype = np.dtype(dtype)
        if self.dtype not in (np.dtype(np.float32), np.dtype(np.float64)):
            raise TypeError('dtype must be float32 or float64')
        if not isinstance(max_terms, (int, np.integer)) or max_terms < 1:
            raise ValueError('max_terms must be a positive integer')
        self.max_terms = int(max_terms)

    def evaluate(self, time, margin, mu, sigma, reset_margin, delay):
        originals = _checked_arrays(FLOW_INPUTS, (time, margin, mu, sigma, reset_margin, delay), self.dtype)
        p = dict(zip(FLOW_INPUTS, np.broadcast_arrays(*originals.values())))
        if np.any(p['time'] < 0):
            raise DomainError('physical observation time must be nonnegative')
        values = renewal_statistics(**p, max_terms=self.max_terms)
        try:
            with np.errstate(over='raise', invalid='raise', divide='raise', under='ignore'):
                dc, df = _sum_partials(p, self.max_terms)
                lag = dict(p, time=p['time']-p['delay'])
                dc_lag, _ = _sum_partials(lag, self.max_terms)
                dq = {name: dc[name]-dc_lag[name] for name in FLOW_INPUTS}
                dq['delay'] += dc_lag['time']
        except FloatingPointError as error:
            raise DomainError('derivative arithmetic outside admitted numeric range') from error
        partials = dict(count=dc, rate=df, refractory=dq,
                        active={name: -dq[name] for name in FLOW_INPUTS})
        return FlowTape(originals, p, values, partials, self.dtype)


class ResetFlowTape:
    """Finite flow composed with the free-boundary implicit-function derivative."""

    def __init__(self, originals, reset_tape, flow_tape, dtype):
        self._originals, self._reset, self._flow = originals, reset_tape, flow_tape
        self.shape, self.dtype = flow_tape.shape, dtype
        p, c = reset_tape._p, reset_tape._t
        call = p['kappa']/p['r']*c['value_shape']/c['beta']
        values = flow_tape.channels.as_dict()
        values.update(boundary=np.broadcast_to(c['boundary'], self.shape),
                      initial_call_excess=np.broadcast_to(call, self.shape))
        self.channels = _public(values, dtype, reset=True)
        self.diagnostics = dict(reset_tape.diagnostics, **flow_tape.diagnostics)
        self.diagnostics['derivative_method'] = 'boundary IFT plus analytic finite sum'

    def _linearize(self, tangents):
        direction = {k: np.broadcast_to(np.asarray(v, dtype=np.float64), self._originals[k].shape)
                     for k, v in tangents.items()}
        if any(not np.all(np.isfinite(v)) for v in direction.values()):
            raise DomainError('nonfinite tangent')
        reset_direction = {k: v for k, v in direction.items() if k != 'time'}
        db = self._reset.jvp(reset_direction).boundary
        dynamic = dict(time=direction.get('time', 0.), margin=direction.get('y', 0.)-db,
                       mu=direction.get('mu', 0.), sigma=direction.get('sigma', 0.),
                       reset_margin=direction.get('reset', 0.)-db, delay=direction.get('delay', 0.))
        result = self._flow.jvp(dynamic).as_dict()
        p, c = self._reset._p, self._reset._t
        beta, r, kappa = c['beta'], p['r'], p['kappa']
        dmu, dsigma, dr, dkappa = (direction.get(k, 0.) for k in ('mu', 'sigma', 'r', 'kappa'))
        dbeta = (beta*dmu-p['sigma']*beta*beta*dsigma+dr)/c['root']
        dx = direction.get('y', 0.)-db
        dw = c['margin']*dbeta+beta*dx
        core = c['value_shape']/beta
        dcore = -np.expm1(-c['w'])*dw/beta-c['value_shape']*dbeta/beta**2
        dcall = (dkappa/r-kappa*dr/r**2)*core+kappa/r*dcore
        result.update(boundary=np.broadcast_to(db, self.shape),
                      initial_call_excess=np.broadcast_to(dcall, self.shape))
        return result

    def jvp(self, tangents):
        if set(tangents)-set(RESET_INPUTS):
            raise ValueError('unknown composed-flow tangent input')
        return _public(self._linearize(tangents), self.dtype, reset=True)

    def vjp(self, cotangents):
        if set(cotangents)-set(RESET_OUTPUTS):
            raise ValueError('unknown composed-flow cotangent output')
        weights = {k: np.broadcast_to(np.asarray(v, dtype=np.float64), self.shape)
                   for k, v in cotangents.items()}
        if any(not np.all(np.isfinite(v)) for v in weights.values()):
            raise DomainError('nonfinite cotangent')
        result = {}
        for name in RESET_INPUTS:
            column = self._linearize({name: 1.})
            full = sum((column[k]*w for k, w in weights.items()), np.zeros(self.shape))
            result[name] = np.asarray(_unbroadcast(full, self._originals[name].shape),
                                      dtype=self.dtype)
        if any(not np.all(np.isfinite(v)) for v in result.values()):
            raise DomainError('composed-flow VJP exceeds requested dtype range')
        return result


class ContinuousResetFlow:
    """Usable finite-time flow layer for one active point start per tuple.

    Public inputs/outputs are FP32 or FP64, with FP64 internal arithmetic.
    Initial_call_excess is the initial-state C, not a future population moment.
    No classical derivative for a deterministic initial-age release is claimed.
    """

    def __init__(self, dtype=np.float64, max_terms=10000, **boundary_options):
        self.dtype = np.dtype(dtype)
        self.flow = FiniteRenewalOperator(dtype=np.float64, max_terms=max_terms)
        self.boundary = ContinuousResetOperator(dtype=np.float64, **boundary_options)
        if self.dtype not in (np.dtype(np.float32), np.dtype(np.float64)):
            raise TypeError('dtype must be float32 or float64')

    def evaluate(self, time, y, mu, sigma, r, kappa, c, cost, delay, reset):
        originals = _checked_arrays(RESET_INPUTS,
                                   (time, y, mu, sigma, r, kappa, c, cost, delay, reset), self.dtype)
        reset_tape = self.boundary.evaluate(**{k: v for k, v in originals.items() if k != 'time'})
        p, b = reset_tape._p, reset_tape._t['boundary']
        public_b = np.asarray(b, dtype=self.dtype)
        if np.any(public_b >= np.asarray(p['y'], dtype=self.dtype)) or np.any(public_b >= np.asarray(p['reset'], dtype=self.dtype)):
            raise DomainError('active or reset margin is not representable in requested dtype')
        flow_tape = self.flow.evaluate(originals['time'], p['y']-b, p['mu'], p['sigma'],
                                       p['reset']-b, p['delay'])
        return ResetFlowTape(originals, reset_tape, flow_tape, self.dtype)
