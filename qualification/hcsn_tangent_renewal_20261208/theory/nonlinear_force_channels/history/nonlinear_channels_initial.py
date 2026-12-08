"""An engineered same-generator nonlinear value/risk family.

The generator, running reward and force coefficients are fixed together.
They cannot be independently trained while retaining these identities.
"""

from dataclasses import dataclass
import numpy as np
from scipy.optimize import brentq


@dataclass(frozen=True)
class Model:
    diffusion: float = 1.0
    kappa: float = 1.0
    discount: float = 2.0
    anchor: float = 0.0
    reset: float = 1.0
    refractory: float = 0.2
    lower_reflection: float = -0.5

    def __post_init__(self):
        if min(self.diffusion, self.kappa, self.discount, self.refractory) <= 0:
            raise ValueError("Positive diffusion, scale, discount and refractory time are required.")
        if not self.lower_reflection < self.anchor < self.reset:
            raise ValueError("The anchor must lie between the lower reflector and reset.")
        if self.discount <= self.diffusion*self.kappa**2:
            raise ValueError("This implementation requires a strictly negative far-field drift.")

    @property
    def renewal_discount(self):
        return np.exp(-self.discount*self.refractory)


def primitives(y, model):
    y = np.asarray(y, dtype=float)
    x = model.kappa*(y-model.anchor)
    u = np.tanh(x/2)
    h = 2*np.exp(-np.logaddexp(0., x))
    f = 2/model.kappa*(np.logaddexp(x/2, -x/2)-np.log(2.))
    fp = u
    fpp = model.kappa/2*(1-u*u)
    hp = -model.kappa/2*h*(2-h)
    hpp = model.kappa**2/2*h*(2-h)*(1-h)
    return f, fp, fpp, h, hp, hpp


def drift(y, model):
    x = model.kappa*(np.asarray(y)-model.anchor)
    return (model.diffusion*model.kappa*np.tanh(x/2)
            -model.discount/model.kappa*(1+np.exp(-x)))


def reward(y, model):
    f, u, _, _, _, _ = primitives(y, model)
    return (model.discount*f-model.diffusion*model.kappa/2*(1+u*u)
            +2*model.discount/model.kappa*u/(1+u))


def reward_derivative(y, model):
    u = np.tanh(model.kappa*(np.asarray(y)-model.anchor)/2)
    return (model.discount*(1+u*u)/(1+u)
            -model.diffusion*model.kappa**2/2*u*(1-u*u))


def coefficient(boundary, model):
    return np.sinh(model.kappa*(np.asarray(boundary)-model.anchor))/model.kappa


def value(y, boundary, model):
    f, _, _, h, _, _ = primitives(y, model)
    return f+coefficient(boundary, model)*h


def value_derivatives(y, boundary, model):
    _, fp, fpp, _, hp, hpp = primitives(y, model)
    a = coefficient(boundary, model)
    return fp+a*hp, fpp+a*hpp


def channels(y, boundary, model):
    if np.any(np.asarray(boundary) >= model.reset):
        raise ValueError("Boundary must remain strictly below the fixed reset.")
    h = primitives(y, model)[3]
    hb = primitives(boundary, model)[3]
    ha = primitives(model.reset, model)[3]
    denominator = hb-model.renewal_discount*ha
    call = value(y, boundary, model)-value(boundary, boundary, model)
    first_passage = h/hb
    discounted_reset_count = h/denominator
    return call, first_passage, discounted_reset_count


def matched_cost(boundary, model):
    return (model.renewal_discount*value(model.reset, boundary, model)
            -value(boundary, boundary, model))


def cost_derivative(boundary, model):
    hb = primitives(boundary, model)[3]
    ha = primitives(model.reset, model)[3]
    ap = np.cosh(model.kappa*(np.asarray(boundary)-model.anchor))
    return -ap*(hb-model.renewal_discount*ha)


def boundary_from_cost(cost, model, bracket):
    lo, hi = bracket
    if not model.lower_reflection < lo < hi < model.reset:
        raise ValueError("Compiler bracket must stay inside the admissible interval.")
    return brentq(lambda b: matched_cost(b, model)-cost, lo, hi,
                  xtol=5e-15, rtol=1e-14)


def force_decomposition(y, boundary, model):
    """Return actual restoring, risk and background drift contributions.

    Risk is monotone and nonnegative only in the explicitly certified boundary
    range. The two b-dependent terms exactly cancel in their sum; this is not
    evidence that varying b changes the physical drift.
    """
    h = primitives(y, model)[3]
    restoring = model.diffusion*model.kappa*value_derivatives(y, boundary, model)[0]
    risk = (model.discount/model.kappa*h/(2-h)
            -model.diffusion*model.kappa**2/2*coefficient(boundary, model)*h*(2-h))
    background = -model.discount/model.kappa
    return restoring, risk, np.zeros_like(h)+background


def risk_force_derivative_in_h(h, boundary, model):
    return (2*model.discount/(model.kappa*(2-h)**2)
            -model.diffusion*model.kappa**2*coefficient(boundary, model)*(1-h))
