"""Count exponential risk for an exogenous two-state renewal process.

The two outputs are log MGF and tilted ready probability. Their Jacobian
uses explicit first-order chain rules; production calls no matrix exponential
or finite differences. The returned scalar risk has no additional Jacobian.
"""
import math
import numpy as np

RHO = .5
COLUMNS = ('h', 'a0', 'T', 'eta')
SERIES_LIMIT, SERIES_TERMS = 1/8, 18


class _Jet:
    def __init__(self, value, derivative=None):
        self.v = float(value)
        self.d = np.zeros(4) if derivative is None else np.asarray(derivative)

    def coerce(self, other):
        return other if isinstance(other, _Jet) else _Jet(other)

    def __add__(self, other):
        other = self.coerce(other)
        return _Jet(self.v+other.v, self.d+other.d)

    __radd__ = __add__

    def __neg__(self):
        return _Jet(-self.v, -self.d)

    def __sub__(self, other):
        return self + (-self.coerce(other))

    def __rsub__(self, other):
        return self.coerce(other) + (-self)

    def __mul__(self, other):
        other = self.coerce(other)
        return _Jet(self.v*other.v, self.d*other.v+self.v*other.d)

    __rmul__ = __mul__

    def __truediv__(self, other):
        other = self.coerce(other)
        value = self.v/other.v
        return _Jet(value, (self.d-value*other.d)/other.v)

    def __rtruediv__(self, other):
        return self.coerce(other)/self

    def exp(self):
        value = math.exp(self.v)
        return _Jet(value, value*self.d)

    def expm1(self):
        return _Jet(math.expm1(self.v), math.exp(self.v)*self.d)

    def log1p(self):
        return _Jet(math.log1p(self.v), self.d/(1+self.v))

    def sqrt(self):
        value = math.sqrt(self.v)
        return _Jet(value, self.d/(2*value))


def _physical(h, a, duration):
    s, x = h+RHO, (h+RHO)*duration
    w = -(-x).expm1()
    if x.v < 1e-3:
        term = x*x/2
        remainder = term
        for n in range(3, 11):
            term = term*(-x)/n
            remainder = remainder+term
    else:
        remainder = x-w
    ready = a*(-x).exp()+RHO*w/s
    mean = h*(a*w/s+RHO*remainder/(s*s))
    return ready, mean


def step(h, a0, duration, eta):
    """Return value[2], analytic Jacobian[2,4], and scalar entropic risk.

    Columns are h,a0,T,eta, including the continuous eta=0 MGF derivative.
    eta=0 risk is the physical mean. Differentiating that risk in eta at
    zero requires the count variance and is not supplied by this interface.
    """
    values = np.asarray([h, a0, duration, eta], dtype=float)
    if values.shape != (4,) or not np.isfinite(values).all():
        raise ValueError('four finite real scalars required')
    if np.any(values < 0) or np.any(values > [1., 1., 1000., 8.]):
        raise ValueError('outside declared h,a0,T,eta domain')
    h, a, t, eta = [_Jet(v, d) for v, d in zip(values, np.eye(4))]
    s, delta = h+RHO, eta.expm1()
    physical, mean = _physical(h, a, t)
    if t.v*(RHO+h.v*math.exp(eta.v)) <= SERIES_LIMIT:
        # B_eta=A_eta+sI is nonnegative. d_n is the positive difference
        # between tilted and physical uniformization terms, already /n!.
        br, bi, dr, di = a, 1-a, _Jet(0), _Jet(0)
        ready_increment, total_increment = _Jet(0), _Jet(0)
        for n in range(1, SERIES_TERMS+1):
            nr = t*RHO*(dr+di)/n
            ni = t*h*((1+delta)*dr+di+delta*br)/n
            base_sum = br+bi
            br, bi = t*RHO*base_sum/n, t*h*base_sum/n
            dr, di = nr, ni
            ready_increment = ready_increment+dr
            total_increment = total_increment+dr+di
        decay = (-s*t).exp()
        increment = decay*total_increment
        log_mgf = increment.log1p()
        tilted = (physical+decay*ready_increment)/(1+increment)
        method = 'positive_uniformization_18_terms'
    else:
        d = (s*s+4*h*RHO*delta).sqrt()
        lam = 2*h*RHO*delta/(d+s)
        q = (h*delta*a-lam)/d
        w = -(-d*t).expm1()
        log_mgf = lam*t+(q*w).log1p()
        tilted = (a*(-d*t).exp()+(RHO+a*lam)*w/d)/(1+q*w)
        method = 'scaled_closed_form'
    if eta.v == 0:
        log_mgf = _Jet(0, np.array([0., 0., 0., mean.v]))
    value = np.array([log_mgf.v, tilted.v])
    jacobian = np.stack([log_mgf.d, tilted.d])
    if not np.isfinite(value).all() or not np.isfinite(jacobian).all():
        raise ArithmeticError('nonfinite risk value or Jacobian')
    return dict(value=value, jacobian=jacobian, columns=COLUMNS,
                risk=mean.v if eta.v == 0 else log_mgf.v/eta.v,
                mean_count=mean.v, physical_ready=physical.v, method=method)


def sequence(hazards, durations, a0, eta):
    """Compose tilted messages and total derivatives for one common eta.

    Columns: initial_ready,eta,h[0],T[0],h[1],T[1],... . Physical ready
    is propagated only as a separate mean-count diagnostic, never as the
    starting distribution for the next tilted MGF segment.
    """
    hs, ts = np.asarray(hazards, dtype=float), np.asarray(durations, dtype=float)
    if hs.ndim != 1 or len(hs) == 0 or hs.shape != ts.shape:
        raise ValueError('nonempty one-dimensional hazards and durations required')
    width = 2+2*len(hs)
    columns = ['initial_ready', 'eta']
    for i in range(len(hs)):
        columns += [f'h[{i}]', f'T[{i}]']
    ready = physical = a0
    total = physical_mean = 0.
    ready_gradient, total_gradient = np.zeros(width), np.zeros(width)
    ready_gradient[0] = 1.
    for i, (h, t) in enumerate(zip(hs, ts)):
        local = step(h, ready, t, eta)
        propagated = local['jacobian'][:, 1, None]*ready_gradient
        propagated[:, 1] += local['jacobian'][:, 3]
        propagated[:, 2+2*i] += local['jacobian'][:, 0]
        propagated[:, 3+2*i] += local['jacobian'][:, 2]
        total_gradient += propagated[0]
        ready_gradient = propagated[1]
        total += local['value'][0]
        ready = local['value'][1]
        p, m = _physical(_Jet(h), _Jet(physical), _Jet(t))
        physical, physical_mean = p.v, physical_mean+m.v
    return dict(value=np.array([total, ready]),
                jacobian=np.stack([total_gradient, ready_gradient]), columns=columns,
                risk=physical_mean if eta == 0 else total/eta,
                mean_count=physical_mean, physical_ready=physical)
