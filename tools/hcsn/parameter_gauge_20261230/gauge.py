"""Eight coordinates for one proved financial time-unit equivalence class.

The fixed maturity is a coordinate convention for Call/F/G-based neural
features. It is not permission to change a physical contract's duration.
"""

import importlib.util
from numbers import Real
from pathlib import Path

import numpy as np


FLOW_SOURCE = Path(__file__).resolve().parents[1] / "parameter_flow_20261230/model.py"
_SPEC = importlib.util.spec_from_file_location("gauge_original_parameter_flow", FLOW_SOURCE)
PF = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(PF)
HX = PF.HX
NAMES = ("r_m", "delta_m", "sigma_sqrt_m", "alpha", "tax", "liquidity_m", "coupon_m", "principal")
SELECTED = np.array([0, 1, 2, 3, 4, 5, 7, 8])


def _finite_array(values, width):
    if np.iscomplexobj(values):
        raise ValueError("Expected real coordinates; complex input is not admitted")
    try:
        values = np.asarray(values, dtype=float)
    except (TypeError, ValueError, OverflowError) as error:
        raise ValueError("Expected real numeric coordinates") from error
    if not values.size or values.ndim < 1 or values.shape[-1] != width or not np.isfinite(values).all():
        raise ValueError(f"Expected finite nonempty coordinates with last dimension {width}")
    return values


def _admit(theta, endpoint):
    """Reuse the frozen implementation's box and sufficient stopping guards."""
    try:
        theta = _finite_array(theta, 9)
        for row in theta.reshape(-1, 9):
            values, _ = HX.evaluate(row, .3, coordinate="log_distance")
            PF.financial_channels(row, float(values[0] * np.exp(.3)))
    except ValueError as error:
        raise ValueError(f"{endpoint} endpoint: {error}") from error
    return theta


class FixedMaturity:
    """Fix m_ref; admit both endpoints when normalizing original parameters.

    from_theta returns eta=(r*m, delta*m, sigma*sqrt(m), alpha, tax,
    liquidity*m, coupon*m, principal). to_theta returns its canonical
    representative. No clipping or enlargement of the original domain occurs.
    """

    def __init__(self, m_ref):
        if np.iscomplexobj(m_ref) or not isinstance(m_ref, Real) or isinstance(m_ref, (bool, np.bool_)):
            raise ValueError("Fixed m_ref must be a real numeric scalar")
        try:
            m_ref = float(m_ref)
        except (TypeError, ValueError, OverflowError) as error:
            raise ValueError("Fixed m_ref must be a finite real numeric scalar") from error
        if not np.isfinite(m_ref) or not HX.LOWER[6] <= m_ref <= HX.UPPER[6]:
            raise ValueError("Fixed finite m_ref must be in the original maturity interval")
        self.m_ref = float(m_ref)
        self.scale = np.array([1 / m_ref, 1 / m_ref, 1 / np.sqrt(m_ref), 1., 1., 1 / m_ref, 1 / m_ref, 1.])

    def from_theta(self, theta):
        theta = _admit(theta, "raw")
        maturity = theta[..., 6]
        eta = theta[..., SELECTED].copy()
        eta[..., [0, 1, 5, 6]] *= maturity[..., None]
        eta[..., 2] *= np.sqrt(maturity)
        self.to_theta(eta)
        return eta

    def to_theta(self, eta):
        eta = _finite_array(eta, 8)
        theta = np.empty(eta.shape[:-1] + (9,))
        theta[..., SELECTED] = eta * self.scale
        theta[..., 6] = self.m_ref
        return _admit(theta, "canonical")

    def pullback(self, theta_gradient):
        """Complete dL/deta at fixed m_ref from canonical dL/dtheta."""
        return _finite_array(theta_gradient, 9)[..., SELECTED] * self.scale


class GaugeFlow:
    """Reuse the full two-layer/time loss; expose eight gradients per layer."""

    def __init__(self, m_ref, flow=None):
        self.chart = FixedMaturity(m_ref)
        self.flow = PF.ParameterFlow() if flow is None else flow

    def forward(self, eta, inputs):
        return self.flow.forward(self.chart.to_theta(eta), inputs)

    def loss(self, eta, inputs, target, *, gradient=False):
        theta = self.chart.to_theta(eta)
        result = self.flow.loss(theta, inputs, target, gradient=gradient)
        result["canonical_theta"] = theta
        if gradient:
            result["canonical_theta_gradient"] = result["gradient"]
            result["gradient"] = self.chart.pullback(result["canonical_theta_gradient"])
        return result
