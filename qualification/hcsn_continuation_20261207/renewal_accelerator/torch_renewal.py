"""Native PyTorch finite-renewal observables on CPU or CUDA.

One positive active point start per broadcast tuple, constant generator, fixed
positive reset margin and deterministic refractory delay. This is an observable
kernel, not a closed arbitrary-population state or a full recurrent network.
"""
from dataclasses import dataclass
import math

import torch
from torch import nn


INPUTS = ('time', 'margin', 'mu', 'sigma', 'reset_margin', 'delay')
OUTPUTS = ('count', 'rate', 'refractory', 'active')


@dataclass(frozen=True)
class AdmittedDomain:
    time_max: float = 3.2
    margin_min: float = .02
    margin_max: float = 2.
    drift_abs_max: float = 2.
    sigma_min: float = .1
    sigma_max: float = 2.
    reset_min: float = .02
    reset_max: float = 2.
    delay_min: float = .05
    delay_max: float = 2.


def _first_passage(time, margin, mu, sigma):
    """Stable CDF/density, with a smooth zero extension at nonpositive time.

    log_ndtr handles the ordinary reflected term. Its far negative tail uses
    an equivalent erfcx expression, avoiding cancellation of large log terms.
    If both normal arguments are below -40, the result and first derivatives
    are below FP64 range on the admitted domain; sanitize that inactive branch
    before evaluating any backward formula. This prevents zero-times-infinity
    derivatives arbitrarily close to an integer-delay transition.
    """
    positive = time > 0
    safe_time = torch.where(positive, time, torch.ones_like(time))
    sd = sigma * torch.sqrt(safe_time)
    a = (-margin-mu*safe_time)/sd
    b = (-margin+mu*safe_time)/sd
    evaluated = positive & ~((a < -40.) & (b < -40.))
    # torch.where evaluates both branches. Safe inactive arguments are required
    # for finite backward values, not merely a mask on the final result.
    t = torch.where(evaluated, time, torch.ones_like(time))
    x = torch.where(evaluated, margin, torch.ones_like(margin))
    m = torch.where(evaluated, mu, torch.zeros_like(mu))
    s = torch.where(evaluated, sigma, torch.ones_like(sigma))
    sd = s*torch.sqrt(t)
    a, b = (-x-m*t)/sd, (-x+m*t)/sd
    tail = b < -8.
    normal_b = torch.where(tail, torch.zeros_like(b), b)
    prefix = torch.where(tail, torch.zeros_like(b), -2*m*x/(s*s))
    regular_reflected = torch.exp(prefix+torch.special.log_ndtr(normal_b))
    erfcx_argument = torch.where(tail, -b/math.sqrt(2.), torch.ones_like(b))
    tail_reflected = .5*torch.exp(-.5*a*a)*torch.special.erfcx(erfcx_argument)
    reflected = torch.where(tail, tail_reflected, regular_reflected)
    cdf = torch.exp(torch.special.log_ndtr(a))+reflected
    log_density = torch.log(x)-torch.log(s)-.5*math.log(2*math.pi)-1.5*torch.log(t)-.5*a*a
    density = torch.exp(log_density)
    zero = torch.zeros_like(cdf)
    return torch.where(evaluated, cdf, zero), torch.where(evaluated, density, zero)


class TorchFiniteRenewal(nn.Module):
    """Fixed-shape exact finite sum with native device autodiff.

    max_terms is fixed before execution and covers the whole admitted domain;
    there is no data-dependent truncation or CPU NumPy call in forward.
    `validate=False` is for previously validated inputs within the same domain,
    and excludes scalar host synchronization from timed device arithmetic.
    """

    def __init__(self, max_terms=64, domain=None):
        super().__init__()
        self.domain = domain if domain is not None else AdmittedDomain()
        if not isinstance(max_terms, int) or max_terms < 1:
            raise ValueError('max_terms must be a positive fixed integer')
        d = self.domain
        if not (0 < d.delay_min <= d.delay_max and 0 < d.margin_min <= d.margin_max
                and 0 < d.reset_min <= d.reset_max and 0 < d.sigma_min <= d.sigma_max
                and d.time_max > 0 and d.drift_abs_max > 0):
            raise ValueError('positive finite admitted domain bounds required')
        if any(not math.isfinite(v) for v in vars(d).values()):
            raise ValueError('finite admitted domain bounds required')
        if max_terms*d.delay_min < d.time_max-1e-12:
            raise ValueError('fixed term cap does not cover the admitted domain')
        # The underflow branch is qualified only for this numerical box. A wider
        # box needs a new tail/derivative qualification, not silent extrapolation.
        if (d.margin_min < .02 or d.reset_min < .02 or d.sigma_min < .1
                or d.sigma_max > 2. or d.drift_abs_max > 2. or d.time_max > 3.2
                or d.margin_max > 2. or d.reset_max > 2.):
            raise ValueError('requested domain exceeds the qualified numeric box')
        self.max_terms = max_terms
        self.register_buffer('term_index', torch.arange(max_terms, dtype=torch.int64), persistent=False)

    def validate_inputs(self, time, margin, mu, sigma, reset_margin, delay):
        values = (time, margin, mu, sigma, reset_margin, delay)
        if any(not isinstance(v, torch.Tensor) for v in values):
            raise TypeError('all six inputs must be torch tensors')
        if values[0].dtype not in (torch.float32, torch.float64):
            raise TypeError('only native FP32 and FP64 are qualified')
        if any(v.dtype != values[0].dtype or v.device != values[0].device for v in values):
            raise TypeError('same dtype and device required for all inputs')
        if self.term_index.device != values[0].device:
            raise ValueError('move the module to the input device before calling it')
        if any(v.numel() == 0 or not bool(torch.isfinite(v).all()) for v in values):
            raise ValueError('nonempty finite inputs required')
        t, x, m, s, g, d = torch.broadcast_tensors(*values)
        a = self.domain
        checks = ((t >= 0) & (t <= a.time_max),
                  (x >= a.margin_min) & (x <= a.margin_max),
                  m.abs() <= a.drift_abs_max,
                  (s >= a.sigma_min) & (s <= a.sigma_max),
                  (g >= a.reset_min) & (g <= a.reset_max),
                  (d >= a.delay_min) & (d <= a.delay_max))
        if not all(bool(v.all()) for v in checks):
            raise ValueError('input outside the declared qualified domain')

    def forward(self, time, margin, mu, sigma, reset_margin, delay, *, validate=True):
        if validate:
            self.validate_inputs(time, margin, mu, sigma, reset_margin, delay)
        values = torch.broadcast_tensors(time, margin, mu, sigma, reset_margin, delay)
        t, x, m, s, g, d = (v.unsqueeze(-1) for v in values)
        k = self.term_index.to(dtype=t.dtype)
        shifted, distance = t-k*d, x+k*g
        cdf, density = _first_passage(shifted, distance, m, s)
        lagged_cdf, _ = _first_passage(shifted-d, distance, m, s)
        count = cdf.sum(dim=-1)
        rate = density.sum(dim=-1)
        # Summing interval probabilities avoids cancellation of two large counts.
        refractory = (cdf-lagged_cdf).sum(dim=-1)
        return {'count': count, 'rate': rate, 'refractory': refractory,
                'active': 1.-refractory}

    def packed(self, *values, validate=True):
        result = self(*values, validate=validate)
        return torch.stack([result[name] for name in OUTPUTS], dim=-1)
