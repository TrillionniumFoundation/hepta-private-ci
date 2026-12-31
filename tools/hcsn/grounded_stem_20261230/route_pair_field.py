"""Immutable upper-window fields driven by the two prepared inputs x and d."""
from dataclasses import dataclass
from math import isfinite
from struct import unpack

from route_shift import model, number, require
from route_feedback import law

PRIOR_EDIT = bytes.fromhex('0c678fe4e3ccf03fb2c710060273d53f00000000000020c0bac06b384ad2bc3f')
FEEDBACK_EDIT = bytes.fromhex('58beb81b862aea3f0357ec4b014bd93f00000000000020c0bac06b384ad2bc3f')


@dataclass(frozen=True)
class Window:
    field: bytes = FEEDBACK_EDIT
    kind: str = 'feedback'

    def __post_init__(self):
        require(self.kind in ('constant', 'feedback'), 'dynamics')
        require(type(self.field) is bytes and len(self.field) == 32, 'field size')
        a, d0, slope, ref = unpack('<4d', self.field)
        require(.5 <= a <= 1.25 and all(map(isfinite, (d0, slope, ref))), 'field values')

    def predict(self, x, d):
        """Return M, J enclosures in units of 2^-320. Only the prepared context is read."""
        require(type(x) is float and type(d) is float and .25 <= x <= 1.25 and
                -.6 <= d <= .6, 'context')
        a, d0, slope, ref = unpack('<4d', self.field)
        mu = d0+slope*(d-ref)
        require(abs(mu) < .6, 'initial drift')
        context = [x, a, mu, .8, .2, 1.2]
        if self.kind == 'feedback':
            result = law(context, a, matched=mu)
            return dict(value=result['value'], mu=mu, alpha=result['alpha'])
        require(mu >= 0, 'constant-drift numerical scope')
        return dict(value=model(*map(number, context)), mu=mu, alpha=None)
