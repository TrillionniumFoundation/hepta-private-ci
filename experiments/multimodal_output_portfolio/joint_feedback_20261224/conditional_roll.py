"""Read out a pressure change relative to zero drive at the same incoming state."""
from itertools import product
import torch

from joint_dates import SEEDS
from resource_opt import require
from roll_bank import Reissue, cell

MODES = ("difference", "local", "static", "tangent")


def tasks():
    for spec in product(MODES, ("fixed", "forward"), SEEDS):
        yield "_".join(map(str, spec)), spec


class Conditional(Reissue):
    def __init__(self, spec, scales):
        name, risk, seed = spec
        require(name in MODES, "conditional readout")
        super().__init__(("linearized" if name == "tangent" else "roll", risk, seed), scales)
        self.readout = name

    def signal(self, m, b, u, v):
        if self.readout == "static":
            _, b, u, v = self.blank(m)
        live = 1.-u-v
        x0 = .2-.015*b
        f, h = cell.evaluate(self.knots, x0-.085*m).unbind(-1)
        h0 = cell.evaluate(self.knots, x0)[..., 1]
        w0 = torch.tanh(live*h0-self.rest)
        w = torch.tanh(live*h-self.rest)
        if self.readout == "difference":
            divisor = self.slope
        else:
            slope = cell.evaluate(self.knots, x0, True)[..., 1]
            divisor = (-.085*.65)*live*(1.-w0.square())*slope
        inc = .65*(w-w0)/divisor
        if self.readout == "static":
            return inc, b, u, v
        return inc, .35*b+.65*w, v, live*f
