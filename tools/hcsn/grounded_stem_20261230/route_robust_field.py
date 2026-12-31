"""Compensation field. Inputs are prepared upper distances x and drifts d."""
from dataclasses import dataclass
from fractions import Fraction as F
from math import isfinite
from struct import unpack

from route_feedback import law
from route_shift import require

DUAL_EDIT = bytes.fromhex(
    '58beb81b862aea3f0357ec4b014bd93f00000000000020c0bac06b384ad2bc3f'
    '268c2e83007de03f2d431cebe2361a3f550e5bbf4cdb12405c120c5ba52207c0')


@dataclass(frozen=True)
class Window:
    field: bytes = DUAL_EDIT
    compensate_x: bool = True
    compensate_d: bool = True

    def __post_init__(self):
        require(type(self.field) is bytes and len(self.field) == 64, 'field size')
        w = unpack('<8d', self.field)
        require(all(map(isfinite, w)) and w[5] > 0, 'field values')
        require(type(self.compensate_x) is bool and type(self.compensate_d) is bool, 'switches')

    def prepare(self, x, d):
        """One nearest-even binary64 rounding per output, no intermediate rounding."""
        require(type(x) is float and type(d) is float and .25 <= x <= 1.25 and
                isfinite(d), 'context')
        a, m, s, dr, xr, q, ba, bm = map(F, unpack('<8d', self.field))
        u, v = F(x)-xr, F(d)-dr
        r = q*q*u/(q*q+u*u) if self.compensate_x else 0
        t = v**3/(q*q+v*v) if self.compensate_d else v
        a, mu = float(a+ba*r), float(m+bm*r+s*t)
        require(.5 <= a <= 1.25 and abs(mu) < .6, 'outside')
        return a, mu

    def predict(self, x, d):
        """Return M, J intervals in 2^-320 units using segment-sign enumeration."""
        a, mu = self.prepare(x, d)
        z = law([x, a, mu, .8, .2, 1.2], a, matched=mu)
        return dict(a=a, mu=mu, alpha=z['alpha'], value=z['value'])
