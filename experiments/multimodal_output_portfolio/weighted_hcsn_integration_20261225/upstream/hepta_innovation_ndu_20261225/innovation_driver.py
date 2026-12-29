"""Frozen external monotone neural driver, never a generator parameter block."""
from dataclasses import dataclass
import numpy as np
from innovation_dependencies import kernel, model, q

H = 1.0
WEIGHT = np.array([[.18, -.11, .09], [-.08, .14, .12], [.13, .06, -.10],
                   [.07, -.12, .16], [-.16, .09, .11], [.12, .15, -.07],
                   [.10, -.06, .13], [-.09, .08, .17]], dtype=np.float64)
BIAS = np.array([.10, -.15, .05], dtype=np.float64)
BASE = np.array([.05, .02, .10], dtype=np.float64)
SCALE = np.array([.075, .0425, .15], dtype=np.float64)
for constant in (WEIGHT, BIAS, BASE, SCALE):
    constant.flags.writeable = False
L_Z = .25*4/(3*np.sqrt(3.0))


@dataclass
class Step:
    value: np.ndarray
    child_derivatives: np.ndarray
    coefficient_derivatives: np.ndarray
    coefficients: np.ndarray
    preference_raw: np.ndarray
    m: np.ndarray
    z: np.ndarray
    denominator: np.ndarray
    residual: np.ndarray


def preferences(features):
    """Features are fixed normalized physical boundary coordinates, not an oracle."""
    features = np.asarray(features, dtype=np.float64)
    if features.ndim != 2 or features.shape[1] != 8 or not np.isfinite(features).all():
        raise ValueError("finite all8 physical features required")
    raw = features @ WEIGHT+BIAS
    return BASE+SCALE*q.sigmoid(raw), raw


def implicit_pair(children, features):
    """h=1, p(+)=p(-)=1/2; solve (1+rho)y+kappa*y^3=m-A*tanh(z)^2."""
    children = np.asarray(children, dtype=np.float64)
    if (children.ndim != 2 or children.shape[1] != 2 or not np.isfinite(children).all()
            or len(children) != len(features)):
        raise ValueError("a finite two-point conditional continuation law is required")
    coefficients, raw = preferences(features)
    rho, cubic, amplitude = coefficients.T
    m, z = .5*(children[:, 0]+children[:, 1]), .5*(children[:, 1]-children[:, 0])
    tanh_z = np.tanh(z)
    rhs = m-amplitude*tanh_z*tanh_z
    linear = 1+rho
    endpoint = rhs/linear
    low, high = np.minimum(0., endpoint), np.maximum(0., endpoint)
    for _ in range(64):
        mid = low+.5*(high-low)
        residual = linear*mid+cubic*mid**3-rhs
        high = np.where(residual >= 0, mid, high)
        low = np.where(residual < 0, mid, low)
    value = low+.5*(high-low)
    residual = linear*value+cubic*value**3-rhs
    denominator = linear+3*cubic*value**2
    gz = -2*amplitude*tanh_z*model.tanh_derivative(z)
    child_derivatives = np.stack(((1-gz)/(2*denominator), (1+gz)/(2*denominator)), axis=1)
    coefficient_derivatives = -np.stack((value, value**3, tanh_z*tanh_z), axis=1)/denominator[:, None]
    if (not all(np.isfinite(v).all() for v in (value, denominator, child_derivatives,
                                               coefficient_derivatives, residual))
            or np.any(child_derivatives <= 0)
            or np.any(np.abs(residual) > 32*np.finfo(float).eps*(1+np.abs(rhs)))
            or np.any(np.abs(gz) > L_Z+1e-15)):
        raise FloatingPointError("unrepresentable monotone implicit-driver solution")
    return Step(value, child_derivatives, coefficient_derivatives, coefficients, raw,
                m, z, denominator, residual)


def pullback(step, value_bar):
    value_bar = np.asarray(value_bar, dtype=np.float64)
    if value_bar.shape != step.value.shape or not np.isfinite(value_bar).all():
        raise ValueError("finite driver-value cotangent required")
    children = kernel.credit_product(value_bar[:, None], step.child_derivatives)
    coefficients = kernel.credit_product(value_bar[:, None], step.coefficient_derivatives)
    raw = kernel.credit_product(coefficients, SCALE*q.sigmoid_derivative(step.preference_raw))
    features = raw @ WEIGHT.T
    if not np.isfinite(features).all():
        raise FloatingPointError("nonfinite frozen-preference input pullback")
    return children, features
