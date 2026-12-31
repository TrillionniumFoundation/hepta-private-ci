"""The frozen 64-byte upper field with a compact C1 drift correction."""
from dataclasses import dataclass
from fractions import Fraction as F
from math import isfinite
from struct import unpack

from route_shift import require
from route_robust_field import DUAL_EDIT, Window as RationalWindow

OPERATOR = 'd-compact-c1'


@dataclass(frozen=True)
class Window(RationalWindow):
    def prepare(self, x, d):
        require(self.field == DUAL_EDIT and self.compensate_x and self.compensate_d,
                'fixed compact field')
        require(type(x) is float and type(d) is float and .25 <= x <= 1.25 and isfinite(d), 'context')
        a, m, s, dr, xr, q, ba, bm = map(F, unpack('<8d', self.field))
        t = F(d)-dr
        if abs(t) >= q:
            return RationalWindow(self.field, True, False).prepare(x, d)
        z, u = (t/q)**2, F(x)-xr
        r = u/(1+(u/q)**2)
        a, mu = float(a+ba*r), float(m+bm*r+s*t*z*(2-z))
        require(.5 <= a <= 1.25 and abs(mu) < .6, 'outside')
        return a, mu

    def rollback(self):
        """Restore the original two-channel operator on the same frozen bytes."""
        return RationalWindow(self.field)
