"""Remove two proved equivalences of the HX Call/F/G observation family.

The second equivalence shifts debt prices. This chart is for the neural
features, not for preserving every financial contract or debt observation.
"""

import importlib.util
from numbers import Real
from pathlib import Path

import numpy as np


SOURCE = Path(__file__).resolve().parents[1] / "parameter_gauge_20261230/gauge.py"
_SPEC = importlib.util.spec_from_file_location("feature_gauge_time_chart", SOURCE)
TIME = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(TIME)
HX, PF = TIME.HX, TIME.PF
SELECTED = np.array([0, 1, 2, 3, 4, 5, 8])
NAMES = ("r_m", "delta_m", "sigma_sqrt_m", "alpha_canonical", "tax_canonical", "liquidity_m", "principal_canonical")


class FeatureChart:
    """Fix maturity and coupon; admit every endpoint and expose seven coordinates.

    Both fixed values are declared coordinate conventions. The raw, time
    normalized, and fully normalized tuples must each pass the old guards.
    No residual global-identifiability claim is made.
    """

    def __init__(self, m_ref=1., coupon_ref=6.39):
        self.time = TIME.FixedMaturity(m_ref)
        if (np.iscomplexobj(coupon_ref) or not isinstance(coupon_ref, Real)
                or isinstance(coupon_ref, (bool, np.bool_))):
            raise ValueError("Reference coupon must be a real numeric scalar")
        try:
            coupon_ref = float(coupon_ref)
        except (TypeError, ValueError, OverflowError) as error:
            raise ValueError("Reference coupon must be finite") from error
        if not np.isfinite(coupon_ref) or not HX.LOWER[7] <= coupon_ref <= HX.UPPER[7]:
            raise ValueError("Reference coupon must be inside the original parameter box")
        self.m_ref, self.coupon_ref = self.time.m_ref, coupon_ref
        self.scale = np.array([1 / m_ref, 1 / m_ref, 1 / np.sqrt(m_ref), 1., 1., 1 / m_ref, 1.])

    def from_theta(self, theta, *, with_jacobian=False):
        """Normalize raw tuples and, optionally, return their full 7-by-9 Jacobian.

        The old analytic Dual arithmetic differentiates the boundary in the
        normalization map. Holding that boundary constant is not valid here.
        """
        theta = TIME._finite_array(theta, 9)
        self.time.from_theta(theta)
        coordinates, jacobians = [], []
        basis = np.eye(9)
        for row in theta.reshape(-1, 9):
            raw = [HX.Dual(value, basis[index]) for index, value in enumerate(row)]
            ratio = raw[6] / self.m_ref
            canonical = raw.copy()
            for index in (0, 1, 5, 7):
                canonical[index] = raw[index] * ratio
            canonical[2] = raw[2] * HX.sqrt(ratio)
            canonical[6] = HX.Dual(self.m_ref, np.zeros(9))
            boundary = HX.FullHX(canonical).b
            rate = canonical[0] + canonical[5]
            shift = self.coupon_ref - canonical[7]
            canonical[3] += shift / (rate * boundary)
            canonical[4] = 1 - (1 - canonical[4]) * canonical[7] / self.coupon_ref
            canonical[8] += shift / rate
            canonical[7] = HX.Dual(self.coupon_ref, np.zeros(9))
            eta = [canonical[index] / scale for index, scale in zip(SELECTED, self.scale)]
            coordinates.append([value.v for value in eta])
            jacobians.append([value.g for value in eta])
        eta = np.asarray(coordinates).reshape(theta.shape[:-1] + (7,))
        self.to_theta(eta)
        if with_jacobian:
            jacobian = np.asarray(jacobians).reshape(theta.shape[:-1] + (7, 9))
            return eta, jacobian
        return eta

    def to_theta(self, eta):
        eta = TIME._finite_array(eta, 7)
        theta = np.empty(eta.shape[:-1] + (9,))
        theta[..., SELECTED] = eta * self.scale
        theta[..., 6], theta[..., 7] = self.m_ref, self.coupon_ref
        return TIME._admit(theta, "feature-canonical")

    def pullback(self, theta_gradient):
        return TIME._finite_array(theta_gradient, 9)[..., SELECTED] * self.scale


class FeatureFlow:
    """Full recurrent loss using the seven-coordinate feature chart."""

    def __init__(self, m_ref=1., coupon_ref=6.39, flow=None):
        self.chart = FeatureChart(m_ref, coupon_ref)
        self.flow = PF.ParameterFlow() if flow is None else flow

    def forward(self, eta, inputs):
        return self.flow.forward(self.chart.to_theta(eta), inputs)

    def loss(self, eta, inputs, target, *, gradient=False):
        result = self.flow.loss(self.chart.to_theta(eta), inputs, target, gradient=gradient)
        if gradient:
            result["canonical_theta_gradient"] = result["gradient"]
            result["gradient"] = self.chart.pullback(result["canonical_theta_gradient"])
        return result
